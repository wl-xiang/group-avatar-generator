/* --------------------------------------------------------------------------
   生成嵌套图片：上传自定义头像 → 比例检测 / 居中裁切 → 缩放 → 可选纯白底嵌套 → PNG
   -------------------------------------------------------------------------- */
const NEST_IMAGE_MIME = /^image\/(png|jpe?g|webp|gif|bmp)$/i;
const NEST_IMAGE_EXT = /\.(png|jpe?g|webp|gif|bmp)$/i;
const NEST_PREVIEW_SIDE = 1024;
const NEST_STEP_LIMIT = 2048;

function clampNumber(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function greatestCommonDivisor(a, b) {
  let x = Math.abs(a);
  let y = Math.abs(b);
  while (y) {
    const t = x % y;
    x = y;
    y = t;
  }
  return x || 1;
}

function ratioText(width, height) {
  if (width === height) return '1:1';
  const g = greatestCommonDivisor(width, height);
  const rw = width / g;
  const rh = height / g;
  if (rw <= 64 && rh <= 64) return `${rw}:${rh}`;
  return '';
}

function downloadBlob(blob, filename) {
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = objectUrl;
  link.download = filename;
  link.rel = 'noopener';
  link.style.display = 'none';
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 2500);
}

export function initNestedImageTool({ showToast, onOpen } = {}) {
  const configNode = document.getElementById('nest-config');
  const parsedConfig = configNode ? JSON.parse(configNode.textContent) : {};
  const limits = {
    sizeOptions: Array.isArray(parsedConfig.sizeOptions) ? parsedConfig.sizeOptions : [48, 128, 256, 512, 1024],
    sizeMin: parsedConfig.sizeMin ?? 16,
    sizeMax: parsedConfig.sizeMax ?? 1024,
    sizeDefault: parsedConfig.sizeDefault ?? 512,
    nestSizeFactor: parsedConfig.nestSizeFactor ?? 2,
    nestSizeMax: parsedConfig.nestSizeMax ?? 4096,
    nestWhiteDefault: parsedConfig.nestWhiteDefault !== false,
    maxUploadBytes: parsedConfig.maxUploadBytes ?? 25 * 1024 * 1024,
  };

  const $ = (id) => document.getElementById(id);
  const nodes = {
    trigger: $('nestImageBtn'),
    modal: $('nestModal'),
    backdrop: $('nestModalBackdrop'),
    dialog: $('nestModalDialog'),
    closeBtn: $('nestModalClose'),
    fileInput: $('nestFileInput'),
    stage: $('nestStage'),
    stageEmpty: $('nestStageEmpty'),
    previewCanvas: $('nestPreviewCanvas'),
    sourceBar: $('nestSourceBar'),
    sourceName: $('nestSourceName'),
    ratioBadge: $('nestRatioBadge'),
    replaceBtn: $('nestReplaceBtn'),
    hint: $('nestHint'),
    summary: $('nestSummary'),
    sizeOptions: $('nestSizeOptions'),
    sizeCustomRow: $('nestSizeCustomRow'),
    sizeCustomInput: $('nestSizeCustomInput'),
    sizeCustomHint: $('nestSizeCustomHint'),
    avatarNote: $('nestAvatarNote'),
    bgCard: $('nestBgCard'),
    bgToggle: $('nestBgToggle'),
    bgSizeRow: $('nestBgSizeRow'),
    bgSizeInput: $('nestBgSizeInput'),
    bgAutoBtn: $('nestBgAutoBtn'),
    bgNote: $('nestBgNote'),
    outputSize: $('nestOutputSize'),
    exportBtn: $('nestExportBtn'),
    exportLabel: $('nestExportLabel'),
  };
  if (!nodes.trigger || !nodes.modal || !nodes.dialog || !nodes.previewCanvas) {
    return { open() {}, close() {} };
  }

  const state = {
    size: limits.sizeDefault,
    nestWhite: limits.nestWhiteDefault,
    nestSize: null, // null 表示自动跟随头像尺寸的 2 倍
  };

  const sizeNodes = new Map();
  const maxUploadMb = Math.round(limits.maxUploadBytes / (1024 * 1024));

  let sourceFile = null;
  let sourceImage = null;
  let sourceInfo = null;
  let objectUrl = null;
  let loadToken = 0;
  let isOpen = false;
  let lastFocused = null;
  let exporting = false;
  let dragDepth = 0;
  let previewRaf = 0;

  const stepCanvasA = document.createElement('canvas');
  const stepCanvasB = document.createElement('canvas');

  function isValidAvatarSize(value) {
    return Number.isInteger(value) && value >= limits.sizeMin && value <= limits.sizeMax;
  }

  function resolvedNestSize() {
    const fallback = state.size * limits.nestSizeFactor;
    if (state.nestSize === null) return fallback;
    return Math.round(clampNumber(state.nestSize, state.size, limits.nestSizeMax));
  }

  function outputSize() {
    return state.nestWhite ? resolvedNestSize() : state.size;
  }

  function revokeObjectUrl() {
    if (objectUrl) {
      URL.revokeObjectURL(objectUrl);
      objectUrl = null;
    }
  }

  function exportReady() {
    return Boolean(sourceImage && sourceFile)
      && !nodes.sizeCustomRow.classList.contains('is-invalid')
      && !nodes.bgSizeRow.classList.contains('is-invalid');
  }

  function updateReadiness() {
    const ready = exportReady();
    nodes.replaceBtn.disabled = !sourceImage;
    nodes.exportBtn.disabled = !ready || exporting;
    nodes.exportBtn.classList.toggle('is-loading', exporting);
    nodes.exportBtn.setAttribute('aria-busy', String(exporting));
    nodes.exportLabel.textContent = exporting ? '正在生成…' : '导出 PNG';
  }

  /* ---------- 尺寸选项与状态同步 ---------- */
  function renderSizeOptions() {
    nodes.sizeOptions.innerHTML = '';
    limits.sizeOptions.forEach((size) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'size-option';
      button.dataset.size = String(size);
      button.textContent = String(size);
      nodes.sizeOptions.appendChild(button);
      sizeNodes.set(size, button);
    });
  }

  function clearCustomInvalid() {
    nodes.sizeCustomRow.classList.remove('is-invalid');
    nodes.sizeCustomInput.removeAttribute('aria-invalid');
    nodes.sizeCustomHint.textContent = `${limits.sizeMin}–${limits.sizeMax} 整数`;
  }

  function clearBgInvalid() {
    nodes.bgSizeRow.classList.remove('is-invalid');
    nodes.bgSizeInput.removeAttribute('aria-invalid');
  }

  function applyState({ syncSizeInput = true, syncBgInput = true } = {}) {
    if (!isValidAvatarSize(state.size)) state.size = limits.sizeDefault;
    if (state.nestSize !== null) {
      state.nestSize = Math.round(clampNumber(state.nestSize, state.size, limits.nestSizeMax));
    }

    sizeNodes.forEach((button, size) => {
      const active = size === state.size;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', String(active));
    });

    nodes.avatarNote.textContent = `${state.size} × ${state.size}`;
    if (syncSizeInput) {
      nodes.sizeCustomInput.value = String(state.size);
      clearCustomInvalid();
    }

    const nestSize = resolvedNestSize();
    const auto = state.nestSize === null;
    nodes.bgToggle.setAttribute('aria-checked', String(state.nestWhite));
    nodes.bgCard.classList.toggle('is-off', !state.nestWhite);
    nodes.bgSizeRow.classList.toggle('is-disabled', !state.nestWhite);
    nodes.bgSizeInput.disabled = !state.nestWhite;
    nodes.bgSizeInput.min = String(state.size);
    nodes.bgSizeInput.max = String(limits.nestSizeMax);
    nodes.bgSizeInput.placeholder = String(state.size * limits.nestSizeFactor);
    if (syncBgInput) {
      nodes.bgSizeInput.value = String(nestSize);
      clearBgInvalid();
    }
    nodes.bgAutoBtn.disabled = !state.nestWhite || auto;
    nodes.bgAutoBtn.setAttribute('aria-pressed', String(auto));
    nodes.bgAutoBtn.title = auto
      ? '当前为自动：跟随头像尺寸的两倍'
      : '恢复为头像尺寸的两倍（自动跟随）';
    nodes.bgNote.textContent = state.nestWhite
      ? `${auto ? '自动 2× 头像尺寸' : '自定义尺寸'} · 白底 ${nestSize} × ${nestSize}，头像居中 ${state.size} × ${state.size}。`
      : `不嵌套白底，直接导出 ${state.size} × ${state.size} 的头像 PNG；开启后默认取头像尺寸的 2 倍。`;

    const out = outputSize();
    nodes.outputSize.textContent = `${out} × ${out}`;
    updateSummary();
    updateReadiness();
    schedulePreview();
  }

  function appendSummaryStep(label, value) {
    const item = document.createElement('span');
    item.className = 'nest-step';
    const title = document.createElement('small');
    title.textContent = label;
    const strong = document.createElement('strong');
    strong.textContent = value;
    item.append(title, strong);
    nodes.summary.appendChild(item);
  }

  function updateSummary() {
    nodes.summary.innerHTML = '';
    if (!sourceInfo) {
      nodes.summary.dataset.empty = 'true';
      const placeholder = document.createElement('span');
      placeholder.className = 'nest-summary__placeholder';
      placeholder.textContent = '上传图片后，这里会显示比例检测、裁切与最终输出尺寸。';
      nodes.summary.appendChild(placeholder);
      return;
    }
    nodes.summary.dataset.empty = 'false';
    appendSummaryStep('原图', `${sourceInfo.width} × ${sourceInfo.height}`);
    if (sourceInfo.isSquare) {
      appendSummaryStep('比例检测', '1:1 · 无需裁切');
    } else {
      appendSummaryStep(
        '比例检测',
        `${sourceInfo.ratioLabel ? `${sourceInfo.ratioLabel} · ` : ''}居中裁切 ${sourceInfo.cropSide} × ${sourceInfo.cropSide}`,
      );
    }
    appendSummaryStep('Resize', `${state.size} × ${state.size}`);
    if (state.nestWhite) {
      const nestSize = resolvedNestSize();
      appendSummaryStep('最终输出', `纯白底 ${nestSize} × ${nestSize}`);
    } else {
      appendSummaryStep('最终输出', `${state.size} × ${state.size} · PNG`);
    }
  }

  /* ---------- 预览绘制 ---------- */
  function schedulePreview() {
    if (previewRaf) return;
    previewRaf = window.requestAnimationFrame(() => {
      previewRaf = 0;
      renderPreview();
    });
  }

  /**
   * 从原图裁切区域取正方形，逐级二分之一缩小到目标边长，避免大图一步缩小产生锯齿。
   */
  function drawSquareScaled(ctx, image, sx, sy, side, dx, dy, dest) {
    if (side <= 0 || dest <= 0) return;
    ctx.imageSmoothingEnabled = true;
    if ('imageSmoothingQuality' in ctx) ctx.imageSmoothingQuality = 'high';

    let current = image;
    let cx = sx;
    let cy = sy;
    let cs = side;
    let toggle = 0;

    const stepToward = (nextSide) => {
      const target = toggle === 0 ? stepCanvasA : stepCanvasB;
      toggle ^= 1;
      target.width = nextSide;
      target.height = nextSide;
      const tctx = target.getContext('2d');
      tctx.imageSmoothingEnabled = true;
      if ('imageSmoothingQuality' in tctx) tctx.imageSmoothingQuality = 'high';
      tctx.clearRect(0, 0, nextSide, nextSide);
      tctx.drawImage(current, cx, cy, cs, cs, 0, 0, nextSide, nextSide);
      current = target;
      cx = 0;
      cy = 0;
      cs = nextSide;
    };

    if (cs > NEST_STEP_LIMIT) stepToward(NEST_STEP_LIMIT);
    while (cs > dest * 2) {
      stepToward(Math.max(dest, Math.ceil(cs / 2)));
    }
    ctx.drawImage(current, cx, cy, cs, cs, dx, dy, dest, dest);
  }

  function renderPreview() {
    if (!sourceImage || !sourceInfo) return;
    const out = outputSize();
    const previewSide = NEST_PREVIEW_SIDE;
    const scale = previewSide / out;
    const avatarSide = Math.max(1, Math.round(state.size * scale));
    const offset = Math.floor((previewSide - avatarSide) / 2);

    const canvas = nodes.previewCanvas;
    if (canvas.width !== previewSide) canvas.width = previewSide;
    if (canvas.height !== previewSide) canvas.height = previewSide;
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, previewSide, previewSide);
    if (state.nestWhite) {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, previewSide, previewSide);
    }
    drawSquareScaled(
      ctx,
      sourceImage,
      sourceInfo.cropX,
      sourceInfo.cropY,
      sourceInfo.cropSide,
      offset,
      offset,
      avatarSide,
    );
  }

  /* ---------- 上传与比例检测 ---------- */
  function resetLoadedState() {
    nodes.stage.dataset.empty = 'true';
    nodes.stageEmpty.hidden = false;
    nodes.previewCanvas.hidden = true;
    nodes.sourceBar.hidden = true;
    nodes.replaceBtn.disabled = true;
    nodes.hint.textContent = '先上传一张自定义头像，再调整右侧参数并导出。';
    sourceFile = null;
    sourceImage = null;
    sourceInfo = null;
    updateSummary();
    updateReadiness();
  }

  function showLoadedState(file, image, width, height) {
    const isSquare = width === height;
    const cropSide = Math.min(width, height);
    const label = ratioText(width, height);
    sourceInfo = {
      name: file.name || '自定义头像',
      width,
      height,
      isSquare,
      cropSide,
      cropX: Math.floor((width - cropSide) / 2),
      cropY: Math.floor((height - cropSide) / 2),
      ratioLabel: label,
    };

    nodes.stage.dataset.empty = 'false';
    nodes.stageEmpty.hidden = true;
    nodes.previewCanvas.hidden = false;
    nodes.sourceBar.hidden = false;
    nodes.sourceName.textContent = `${sourceInfo.name} · ${width} × ${height}`;
    nodes.sourceName.title = `${sourceInfo.name}（${width} × ${height}）`;
    nodes.ratioBadge.classList.toggle('is-crop', !isSquare);
    nodes.ratioBadge.classList.toggle('is-square', isSquare);
    nodes.ratioBadge.textContent = isSquare
      ? '1:1 · 无需裁切'
      : `${label ? `${label} · ` : ''}非 1:1 · 居中裁切`;
    nodes.hint.textContent = isSquare
      ? `原图 ${width} × ${height} 已是 1:1，无需裁切，可直接缩放。`
      : `原图 ${width} × ${height} 不是 1:1，将居中裁切为 ${cropSide} × ${cropSide}。`;
    nodes.replaceBtn.title = `更换头像（当前：${sourceInfo.name} · ${width} × ${height}）`;
  }

  function handleFile(file) {
    if (!file) return;
    const name = file.name || '';
    const typeOk = NEST_IMAGE_MIME.test(file.type || '') || NEST_IMAGE_EXT.test(name);
    if (!typeOk) {
      showToast('请选择 PNG / JPG / WebP / GIF / BMP 图片', 'error');
      return;
    }
    if (file.size > limits.maxUploadBytes) {
      showToast(`图片超过 ${maxUploadMb} MB，请压缩后再试`, 'error');
      return;
    }

    const token = ++loadToken;
    const url = URL.createObjectURL(file);
    const loader = new Image();
    loader.decoding = 'async';
    loader.onload = () => {
      if (token !== loadToken || !isOpen) {
        URL.revokeObjectURL(url);
        return;
      }
      const width = loader.naturalWidth || loader.width;
      const height = loader.naturalHeight || loader.height;
      if (!width || !height) {
        URL.revokeObjectURL(url);
        showToast('无法读取这张图片的尺寸，请更换文件重试', 'error');
        return;
      }
      revokeObjectUrl();
      objectUrl = url;
      sourceFile = file;
      sourceImage = loader;
      showLoadedState(file, loader, width, height);
      applyState();
    };
    loader.onerror = () => {
      URL.revokeObjectURL(url);
      if (token !== loadToken) return;
      showToast('无法读取这张图片，请更换文件重试', 'error');
    };
    loader.src = url;
  }

  /* ---------- 导出 ---------- */
  async function exportNested() {
    if (exporting || !exportReady()) return;
    exporting = true;
    updateReadiness();

    const snapshot = {
      size: state.size,
      nestWhite: state.nestWhite,
      nestSize: state.nestSize,
      outputSize: outputSize(),
    };

    try {
      const form = new FormData();
      form.append('image', sourceFile, sourceFile.name || 'avatar.png');
      form.append('size', String(snapshot.size));
      form.append('nestWhite', snapshot.nestWhite ? 'true' : 'false');
      form.append('nestSize', snapshot.nestSize === null ? 'auto' : String(snapshot.nestSize));

      const response = await fetch('/api/nest-image', {
        method: 'POST',
        headers: { Accept: 'image/png' },
        body: form,
      });
      if (!response.ok) {
        let message = `服务返回 ${response.status}`;
        try {
          const data = await response.json();
          if (data && data.error) message = data.error;
        } catch (error) {
          /* 非 JSON 错误体，沿用状态码提示。 */
        }
        throw new Error(message);
      }

      const blob = await response.blob();
      const filename = `环刻_嵌套图片_${snapshot.outputSize}${snapshot.nestWhite ? '_纯白底' : ''}.png`;
      downloadBlob(blob, filename);
      showToast(`已导出 ${filename}`);
    } catch (error) {
      console.error('生成嵌套图片失败：', error);
      const message = error instanceof TypeError
        ? '无法连接渲染服务，请确认 Flask 服务正在运行'
        : (error && error.message ? error.message : '未知错误');
      showToast(`导出失败：${message}`, 'error');
    } finally {
      exporting = false;
      updateReadiness();
    }
  }

  /* ---------- 弹窗开关与焦点管理 ---------- */
  function dialogFocusables() {
    const selector = 'button:not([disabled]), a[href], input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
    return Array.from(nodes.dialog.querySelectorAll(selector)).filter((node) => (
      !(node instanceof SVGElement)
      && node.tabIndex >= 0
      && !node.hidden
      && !node.closest('[hidden]')
      && node.offsetParent !== null
    ));
  }

  function openModal() {
    if (isOpen) return;
    if (typeof onOpen === 'function') onOpen();
    lastFocused = document.activeElement instanceof HTMLElement ? document.activeElement : nodes.trigger;
    isOpen = true;
    dragDepth = 0;
    nodes.modal.hidden = false;
    document.body.classList.add('color-modal-open', 'nest-modal-open');
    nodes.trigger.setAttribute('aria-expanded', 'true');
    applyState();
    window.requestAnimationFrame(() => {
      if (isOpen) renderPreview();
    });
    nodes.dialog.focus({ preventScroll: true });
  }

  function closeModal() {
    if (!isOpen) return;
    isOpen = false;
    dragDepth = 0;
    previewRaf = 0;
    nodes.modal.hidden = true;
    document.body.classList.remove('color-modal-open', 'nest-modal-open');
    nodes.trigger.setAttribute('aria-expanded', 'false');
    nodes.stage.classList.remove('is-dragging');
    if (lastFocused && typeof lastFocused.focus === 'function') {
      lastFocused.focus({ preventScroll: true });
    } else {
      nodes.trigger.focus({ preventScroll: true });
    }
  }

  /* ---------- 事件绑定 ---------- */
  nodes.trigger.setAttribute('aria-expanded', 'false');
  nodes.trigger.addEventListener('click', openModal);
  nodes.closeBtn.addEventListener('click', closeModal);
  nodes.backdrop.addEventListener('click', closeModal);

  nodes.stageEmpty.addEventListener('click', () => nodes.fileInput.click());
  nodes.stageEmpty.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    nodes.fileInput.click();
  });
  nodes.replaceBtn.addEventListener('click', () => nodes.fileInput.click());
  nodes.fileInput.addEventListener('change', () => {
    const file = nodes.fileInput.files && nodes.fileInput.files[0];
    nodes.fileInput.value = '';
    if (file) handleFile(file);
  });

  nodes.sizeOptions.addEventListener('click', (event) => {
    const button = event.target.closest('.size-option');
    if (!button) return;
    const size = Number(button.dataset.size);
    if (!limits.sizeOptions.includes(size)) return;
    state.size = size;
    applyState();
  });

  nodes.sizeCustomInput.addEventListener('input', () => {
    const text = nodes.sizeCustomInput.value.trim();
    const value = Number(text);
    const valid = /^\d+$/.test(text) && isValidAvatarSize(value);
    if (!valid) {
      const showInvalid = text !== '';
      nodes.sizeCustomRow.classList.toggle('is-invalid', showInvalid);
      if (showInvalid) nodes.sizeCustomInput.setAttribute('aria-invalid', 'true');
      else nodes.sizeCustomInput.removeAttribute('aria-invalid');
      nodes.sizeCustomHint.textContent = showInvalid
        ? `需为 ${limits.sizeMin}–${limits.sizeMax} 整数`
        : `${limits.sizeMin}–${limits.sizeMax} 整数`;
      updateReadiness();
      return;
    }
    clearCustomInvalid();
    if (value !== state.size) {
      state.size = value;
      applyState({ syncSizeInput: false });
    } else {
      updateReadiness();
    }
  });

  nodes.sizeCustomInput.addEventListener('blur', () => {
    clearCustomInvalid();
    nodes.sizeCustomInput.value = String(state.size);
    updateReadiness();
  });

  nodes.sizeCustomInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      nodes.sizeCustomInput.blur();
    }
  });

  nodes.bgToggle.addEventListener('click', () => {
    state.nestWhite = !state.nestWhite;
    applyState();
  });

  nodes.bgSizeInput.addEventListener('input', () => {
    const text = nodes.bgSizeInput.value.trim();
    const value = Number(text);
    const valid = /^\d+$/.test(text)
      && Number.isInteger(value)
      && value >= state.size
      && value <= limits.nestSizeMax;
    if (!valid) {
      const showInvalid = text !== '';
      nodes.bgSizeRow.classList.toggle('is-invalid', showInvalid);
      if (showInvalid) nodes.bgSizeInput.setAttribute('aria-invalid', 'true');
      else nodes.bgSizeInput.removeAttribute('aria-invalid');
      updateReadiness();
      return;
    }
    clearBgInvalid();
    if (state.nestSize !== value) {
      state.nestSize = value;
      applyState({ syncBgInput: false });
    } else {
      updateReadiness();
    }
  });

  nodes.bgSizeInput.addEventListener('blur', () => {
    clearBgInvalid();
    nodes.bgSizeInput.value = String(resolvedNestSize());
    updateReadiness();
  });

  nodes.bgSizeInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      nodes.bgSizeInput.blur();
    }
  });

  nodes.bgAutoBtn.addEventListener('click', () => {
    if (!state.nestWhite) return;
    state.nestSize = null;
    applyState();
  });

  nodes.exportBtn.addEventListener('click', exportNested);

  function isFileDrag(event) {
    const types = event.dataTransfer && event.dataTransfer.types;
    if (!types) return false;
    return Array.from(types).includes('Files');
  }

  nodes.stage.addEventListener('dragenter', (event) => {
    if (!isOpen || !isFileDrag(event)) return;
    event.preventDefault();
    dragDepth += 1;
    nodes.stage.classList.add('is-dragging');
  });
  nodes.stage.addEventListener('dragover', (event) => {
    if (!isOpen || !isFileDrag(event)) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
  });
  nodes.stage.addEventListener('dragleave', (event) => {
    if (!isOpen || !isFileDrag(event)) return;
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) nodes.stage.classList.remove('is-dragging');
  });
  nodes.stage.addEventListener('drop', (event) => {
    if (!isOpen) return;
    event.preventDefault();
    dragDepth = 0;
    nodes.stage.classList.remove('is-dragging');
    const files = event.dataTransfer && event.dataTransfer.files;
    if (files && files.length) handleFile(files[0]);
  });

  document.addEventListener('dragover', (event) => {
    if (!isOpen || !isFileDrag(event)) return;
    event.preventDefault();
  });
  document.addEventListener('drop', (event) => {
    if (!isOpen || !isFileDrag(event)) return;
    event.preventDefault();
    dragDepth = 0;
    nodes.stage.classList.remove('is-dragging');
    if (nodes.stage.contains(event.target)) return;
    const files = event.dataTransfer && event.dataTransfer.files;
    if (files && files.length) handleFile(files[0]);
  });

  document.addEventListener('paste', (event) => {
    if (!isOpen) return;
    const items = event.clipboardData && event.clipboardData.items;
    if (!items) return;
    for (const item of items) {
      if (item.kind !== 'file') continue;
      const file = item.getAsFile();
      if (!file) continue;
      const typeOk = NEST_IMAGE_MIME.test(file.type || '') || NEST_IMAGE_EXT.test(file.name || '');
      if (!typeOk) continue;
      event.preventDefault();
      handleFile(file);
      break;
    }
  });

  document.addEventListener('keydown', (event) => {
    if (!isOpen) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      closeModal();
      return;
    }
    if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      event.stopPropagation();
      exportNested();
      return;
    }
    if (event.key !== 'Tab') return;
    const items = dialogFocusables();
    if (!items.length) {
      event.preventDefault();
      nodes.dialog.focus({ preventScroll: true });
      return;
    }
    const first = items[0];
    const last = items[items.length - 1];
    const active = document.activeElement;
    const inside = nodes.dialog.contains(active);
    if (event.shiftKey) {
      if (!inside || active === first || active === nodes.dialog) {
        event.preventDefault();
        last.focus();
      }
    } else if (!inside || active === last) {
      event.preventDefault();
      first.focus();
    }
  }, true);

  nodes.sizeCustomInput.min = String(limits.sizeMin);
  nodes.sizeCustomInput.max = String(limits.sizeMax);
  nodes.sizeCustomInput.placeholder = `${limits.sizeMin}–${limits.sizeMax}`;
  nodes.bgSizeInput.max = String(limits.nestSizeMax);
  nodes.exportBtn.title = '导出 PNG（Ctrl / ⌘ + Enter）';

  renderSizeOptions();
  resetLoadedState();
  applyState();

  return { open: openModal, close: closeModal };
}
