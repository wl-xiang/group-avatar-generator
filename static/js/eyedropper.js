/* 图片取色弹窗：上传 / 拖拽 / 粘贴图片，预览缩放/平移，取色器点击取色，复制色值并共享取色历史。 */
import { clamp, normalizeHex, hexToRgb, rgbToHex } from './color.js';
import {
  addImageColor,
  clearImageColorHistory,
  getImageColorHistory,
  refreshImageColorHistory,
  subscribeImageColorHistory,
} from './image-color-history.js';

const MAX_FILE_BYTES = 25 * 1024 * 1024;
const SAMPLE_MAX_EDGE = 4096;
const IMAGE_MIME = /^image\//;
const STAGE_MIN_ZOOM = 1;
const STAGE_MAX_ZOOM = 6;
const STAGE_ZOOM_STEPS = [1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6];
const PAN_THRESHOLD = 4;

export function initImageEyedropper({ copyText, showToast, onOpen, historyMenu } = {}) {
  const $ = (id) => document.getElementById(id);
  const nodes = {
    trigger: $('colorExtractBtn'),
    modal: $('colorModal'),
    backdrop: $('colorModalBackdrop'),
    dialog: $('colorModalDialog'),
    closeBtn: $('colorModalClose'),
    fileInput: $('colorFileInput'),
    stage: $('colorStage'),
    stageEmpty: $('colorStageEmpty'),
    stageImage: $('colorStageImage'),
    loupe: $('colorLoupe'),
    loupeSwatch: $('colorLoupeSwatch'),
    loupeHex: $('colorLoupeHex'),
    loupeCoord: $('colorLoupeCoord'),
    zoomControls: $('colorStageZoom'),
    zoomOutBtn: $('colorZoomOut'),
    zoomInBtn: $('colorZoomIn'),
    zoomFitBtn: $('colorZoomFit'),
    zoomValue: $('colorZoomValue'),
    pickBtn: $('colorPickBtn'),
    pickBtnLabel: $('colorPickBtnLabel'),
    historySelectBtn: $('colorHistorySelectBtn'),
    replaceBtn: $('colorReplaceBtn'),
    hint: $('colorPickHint'),
    result: $('colorResult'),
    resultSwatch: $('colorResultSwatch'),
    resultHex: $('colorResultHex'),
    resultRgb: $('colorResultRgb'),
    copyBtn: $('colorCopyBtn'),
    historyCount: $('colorHistoryCount'),
    historyClear: $('colorHistoryClear'),
    historyEmpty: $('colorHistoryEmpty'),
    historyList: $('colorHistoryList'),
  };

  if (!nodes.trigger || !nodes.modal || !nodes.dialog || !nodes.stage || !nodes.stageImage) {
    return null;
  }

  const sampleCanvas = document.createElement('canvas');
  const sampleCtx = sampleCanvas.getContext('2d', { willReadFrequently: true });

  let isOpen = false;
  let picking = false;
  let hasImage = false;
  let imageInfo = null;
  let objectUrl = '';
  let loadToken = 0;
  let dragDepth = 0;
  let currentHex = null;
  let lastFocused = null;
  let history = getImageColorHistory();
  // 预览视口缩放/平移仅影响查看，不改变采样画布；取色坐标仍由图片渲染矩形实时映射。
  const stageView = { zoom: 1, panX: 0, panY: 0 };
  let panDrag = null;
  let suppressStageClick = false;

  /* ---------- 持久化与界面渲染 ---------- */
  function syncHistoryActive() {
    nodes.historyList.querySelectorAll('.history-item').forEach((item) => {
      const active = item.dataset.hex === currentHex;
      item.classList.toggle('is-active', active);
      const main = item.querySelector('.history-item__main');
      if (main) main.setAttribute('aria-pressed', String(active));
    });
  }

  function renderHistory() {
    nodes.historyCount.textContent = `${history.length} 色`;
    nodes.historyClear.disabled = history.length === 0;
    nodes.historyEmpty.hidden = history.length > 0;
    nodes.historyList.hidden = history.length === 0;
    nodes.historyList.replaceChildren();

    for (const hex of history) {
      const item = document.createElement('li');
      item.className = 'history-item';
      item.dataset.hex = hex;

      const main = document.createElement('button');
      main.type = 'button';
      main.className = 'history-item__main';
      main.dataset.selectHex = hex;
      main.title = `选用 ${hex}`;
      main.setAttribute('aria-label', `选用颜色 ${hex}`);
      main.setAttribute('aria-pressed', 'false');

      const swatch = document.createElement('span');
      swatch.className = 'history-item__swatch';
      swatch.style.setProperty('--swatch', hex);
      swatch.setAttribute('aria-hidden', 'true');

      const code = document.createElement('span');
      code.className = 'history-item__hex';
      code.textContent = hex;

      main.append(swatch, code);

      const copyBtn = document.createElement('button');
      copyBtn.type = 'button';
      copyBtn.className = 'history-item__copy';
      copyBtn.dataset.copyHex = hex;
      copyBtn.title = `复制 ${hex}`;
      copyBtn.setAttribute('aria-label', `复制颜色 ${hex}`);
      copyBtn.innerHTML = '<svg aria-hidden="true"><use href="#icon-copy"></use></svg>';

      item.append(main, copyBtn);
      nodes.historyList.append(item);
    }

    syncHistoryActive();
  }

  function renderResult() {
    const hasColor = Boolean(currentHex);
    nodes.result.dataset.empty = hasColor ? 'false' : 'true';
    if (hasColor) {
      const { r, g, b } = hexToRgb(currentHex);
      nodes.resultSwatch.style.setProperty('--swatch', currentHex);
      nodes.resultHex.textContent = currentHex;
      nodes.resultRgb.textContent = `RGB ${r}, ${g}, ${b}`;
    } else {
      nodes.resultSwatch.style.removeProperty('--swatch');
      nodes.resultHex.textContent = '—';
      nodes.resultRgb.textContent = '取色后显示 HEX 与 RGB';
    }
    nodes.copyBtn.disabled = !hasColor;
    syncHistoryActive();
  }

  function commitColor(hex) {
    const normalized = normalizeHex(hex);
    if (!normalized) return;
    currentHex = normalized;
    addImageColor(normalized);
    renderResult();
  }

  async function copyHex(hex) {
    const value = normalizeHex(hex);
    if (!value) return;
    const copied = await copyText(value);
    showToast(
      copied ? `已复制 ${value}` : `复制失败，请手动选择 ${value}`,
      copied ? 'success' : 'error',
    );
  }

  /* ---------- 取色器状态 ---------- */
  function hideLoupe() {
    nodes.loupe.classList.remove('is-visible');
  }

  /* ---------- 预览缩放与拖动 ---------- */
  function stagePanLimits() {
    if (!hasImage) return { x: 0, y: 0 };
    const style = window.getComputedStyle(nodes.stage);
    const padX = (parseFloat(style.paddingLeft) || 0) + (parseFloat(style.paddingRight) || 0);
    const padY = (parseFloat(style.paddingTop) || 0) + (parseFloat(style.paddingBottom) || 0);
    const availW = Math.max(0, nodes.stage.clientWidth - padX);
    const availH = Math.max(0, nodes.stage.clientHeight - padY);
    const baseW = nodes.stageImage.clientWidth || 0;
    const baseH = nodes.stageImage.clientHeight || 0;
    return {
      x: Math.max(0, (baseW * stageView.zoom - availW) / 2),
      y: Math.max(0, (baseH * stageView.zoom - availH) / 2),
    };
  }

  function applyStageView() {
    if (!hasImage) {
      stageView.zoom = STAGE_MIN_ZOOM;
      stageView.panX = 0;
      stageView.panY = 0;
    }
    stageView.zoom = clamp(stageView.zoom, STAGE_MIN_ZOOM, STAGE_MAX_ZOOM);
    const limits = stagePanLimits();
    stageView.panX = clamp(stageView.panX, -limits.x, limits.x);
    stageView.panY = clamp(stageView.panY, -limits.y, limits.y);
    const zoomed = stageView.zoom > STAGE_MIN_ZOOM + 0.0005;
    if (!zoomed) {
      stageView.panX = 0;
      stageView.panY = 0;
    }
    const transformed = zoomed || Math.abs(stageView.panX) > 0.01 || Math.abs(stageView.panY) > 0.01;
    nodes.stageImage.style.transform = transformed
      ? `translate3d(${stageView.panX.toFixed(2)}px, ${stageView.panY.toFixed(2)}px, 0) scale(${stageView.zoom.toFixed(4)})`
      : '';
    const pannable = limits.x > 0.5 || limits.y > 0.5;
    nodes.stage.classList.toggle('is-zoomed', zoomed);
    nodes.stage.classList.toggle('is-pannable', pannable);
    nodes.stage.classList.toggle('is-panning', Boolean(panDrag && panDrag.moved));
    if (nodes.zoomControls) nodes.zoomControls.hidden = !hasImage;
    const percent = Math.round(stageView.zoom * 100);
    if (nodes.zoomValue) nodes.zoomValue.textContent = `${percent}%`;
    if (nodes.zoomOutBtn) nodes.zoomOutBtn.disabled = !hasImage || stageView.zoom <= STAGE_MIN_ZOOM + 0.0005;
    if (nodes.zoomInBtn) nodes.zoomInBtn.disabled = !hasImage || stageView.zoom >= STAGE_MAX_ZOOM - 0.0005;
    if (nodes.zoomFitBtn) {
      nodes.zoomFitBtn.disabled = !hasImage
        || (Math.abs(stageView.zoom - STAGE_MIN_ZOOM) < 0.0005 && Math.abs(stageView.panX) < 0.5 && Math.abs(stageView.panY) < 0.5);
    }
  }

  function setStageZoom(nextZoom, anchorEvent = null) {
    const oldZoom = stageView.zoom;
    const target = clamp(nextZoom, STAGE_MIN_ZOOM, STAGE_MAX_ZOOM);
    if (Math.abs(target - oldZoom) < 0.0005) {
      applyStageView();
      return;
    }
    if (anchorEvent && oldZoom > 0) {
      const rect = nodes.stage.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        const dx = anchorEvent.clientX - (rect.left + rect.width / 2) - stageView.panX;
        const dy = anchorEvent.clientY - (rect.top + rect.height / 2) - stageView.panY;
        const ratio = target / oldZoom;
        stageView.panX += dx * (1 - ratio);
        stageView.panY += dy * (1 - ratio);
      }
    }
    stageView.zoom = target;
    applyStageView();
  }

  function stepStageZoom(direction) {
    const epsilon = 0.001;
    let target;
    if (direction > 0) {
      target = STAGE_ZOOM_STEPS.find((step) => step > stageView.zoom + epsilon) ?? STAGE_MAX_ZOOM;
    } else {
      target = [...STAGE_ZOOM_STEPS].reverse().find((step) => step < stageView.zoom - epsilon) ?? STAGE_MIN_ZOOM;
    }
    setStageZoom(target);
  }

  function resetStageView() {
    panDrag = null;
    suppressStageClick = false;
    stageView.zoom = STAGE_MIN_ZOOM;
    stageView.panX = 0;
    stageView.panY = 0;
    applyStageView();
  }

  function updateHint() {
    if (!hasImage) {
      nodes.hint.textContent = '先上传一张图片，再点击「取色器」。';
      return;
    }
    if (picking) {
      nodes.hint.textContent = '取色器已开启：点击图片取色，可连续取色；Esc 或再次点击按钮退出。';
      return;
    }
    const size = imageInfo ? `${imageInfo.width} × ${imageInfo.height}` : '';
    nodes.hint.textContent = `已载入 ${size} 图片 · 点击「取色器」开始取色。`;
  }

  function setPicking(next) {
    const value = Boolean(next) && hasImage;
    if (picking === value) return;
    picking = value;
    nodes.modal.classList.toggle('is-picking', picking);
    nodes.pickBtn.classList.toggle('is-active', picking);
    nodes.pickBtn.setAttribute('aria-pressed', String(picking));
    nodes.pickBtnLabel.textContent = picking ? '取色中…' : '取色器';
    hideLoupe();
    updateHint();
  }

  function sampleAt(event) {
    if (!hasImage || !sampleCanvas.width || !sampleCanvas.height) return null;
    const rect = nodes.stageImage.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;
    const nx = (event.clientX - rect.left) / rect.width;
    const ny = (event.clientY - rect.top) / rect.height;
    if (nx < 0 || nx >= 1 || ny < 0 || ny >= 1) return null;

    const sx = clamp(Math.floor(nx * sampleCanvas.width), 0, sampleCanvas.width - 1);
    const sy = clamp(Math.floor(ny * sampleCanvas.height), 0, sampleCanvas.height - 1);
    let data;
    try {
      data = sampleCtx.getImageData(sx, sy, 1, 1).data;
    } catch (error) {
      return null;
    }
    return {
      hex: rgbToHex(data[0], data[1], data[2]),
      nx,
      ny,
    };
  }

  function showLoupe(sample, event) {
    const stageRect = nodes.stage.getBoundingClientRect();
    const cursorX = event.clientX - stageRect.left;
    const cursorY = event.clientY - stageRect.top;
    const loupeW = nodes.loupe.offsetWidth || 96;
    const loupeH = nodes.loupe.offsetHeight || 62;

    let x = cursorX + 18;
    let y = cursorY + 18;
    if (x + loupeW > stageRect.width - 6) x = cursorX - 18 - loupeW;
    if (y + loupeH > stageRect.height - 6) y = cursorY - 18 - loupeH;
    x = clamp(x, 6, Math.max(6, stageRect.width - loupeW - 6));
    y = clamp(y, 6, Math.max(6, stageRect.height - loupeH - 6));

    nodes.loupe.style.transform = `translate3d(${Math.round(x)}px, ${Math.round(y)}px, 0)`;
    nodes.loupeSwatch.style.background = sample.hex;
    nodes.loupeHex.textContent = sample.hex;
    nodes.loupeCoord.textContent = `X ${Math.round(sample.nx * 100)}% · Y ${Math.round(sample.ny * 100)}%`;
    nodes.loupe.classList.add('is-visible');
  }

  /* ---------- 图片载入 ---------- */
  function revokeObjectUrl() {
    if (!objectUrl) return;
    URL.revokeObjectURL(objectUrl);
    objectUrl = '';
  }

  function handleFile(file) {
    if (!file) return;
    if (!IMAGE_MIME.test(file.type || '')) {
      showToast('请选择图片文件（PNG / JPG / WebP / GIF / SVG 等）', 'error');
      return;
    }
    if (file.size > MAX_FILE_BYTES) {
      showToast('图片超过 25 MB，请压缩后再试', 'error');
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

      const scale = Math.min(1, SAMPLE_MAX_EDGE / Math.max(width, height));
      sampleCanvas.width = Math.max(1, Math.round(width * scale));
      sampleCanvas.height = Math.max(1, Math.round(height * scale));
      try {
        sampleCtx.clearRect(0, 0, sampleCanvas.width, sampleCanvas.height);
        sampleCtx.drawImage(loader, 0, 0, sampleCanvas.width, sampleCanvas.height);
        // 主动读一次像素，尽早暴露无法采样（画布被污染）的情况。
        sampleCtx.getImageData(0, 0, 1, 1);
      } catch (error) {
        URL.revokeObjectURL(url);
        showToast('无法读取这张图片的像素数据，请更换文件重试', 'error');
        return;
      }

      revokeObjectUrl();
      objectUrl = url;
      hasImage = true;
      imageInfo = { name: file.name || '图片', width, height };

      nodes.stageImage.src = url;
      nodes.stageImage.alt = `待取色的图片：${imageInfo.name}`;
      nodes.stageImage.hidden = false;
      nodes.stageEmpty.hidden = true;
      nodes.stage.dataset.empty = 'false';
      nodes.stage.title = `${imageInfo.name} · ${width} × ${height}`;
      nodes.replaceBtn.disabled = false;
      nodes.pickBtn.disabled = false;
      nodes.replaceBtn.title = `更换图片（当前：${imageInfo.name} · ${width} × ${height}）`;
      hideLoupe();
      resetStageView();
      window.requestAnimationFrame(() => {
        if (isOpen && hasImage) applyStageView();
      });
      updateHint();
    };
    loader.onerror = () => {
      URL.revokeObjectURL(url);
      if (token !== loadToken) return;
      showToast('无法读取这张图片，请更换文件重试', 'error');
    };
    loader.src = url;
  }

  /* ---------- 弹窗开关 ---------- */
  function openModal() {
    if (isOpen) return;
    if (typeof onOpen === 'function') onOpen();
    lastFocused = document.activeElement instanceof HTMLElement ? document.activeElement : nodes.trigger;
    isOpen = true;
    dragDepth = 0;
    nodes.modal.hidden = false;
    document.body.classList.add('color-modal-open');
    nodes.trigger.setAttribute('aria-expanded', 'true');
    refreshImageColorHistory();
    renderResult();
    updateHint();
    applyStageView();
    window.requestAnimationFrame(() => {
      if (isOpen && hasImage) applyStageView();
    });
    nodes.dialog.focus({ preventScroll: true });
  }

  function closeModal() {
    if (!isOpen) return;
    if (historyMenu && historyMenu.isOpen()) historyMenu.close({ restoreFocus: false });
    setPicking(false);
    panDrag = null;
    suppressStageClick = false;
    isOpen = false;
    nodes.modal.hidden = true;
    document.body.classList.remove('color-modal-open');
    nodes.trigger.setAttribute('aria-expanded', 'false');
    nodes.stage.classList.remove('is-dragging');
    nodes.stage.classList.remove('is-panning');
    dragDepth = 0;
    hideLoupe();
    if (lastFocused && typeof lastFocused.focus === 'function') {
      lastFocused.focus({ preventScroll: true });
    } else {
      nodes.trigger.focus({ preventScroll: true });
    }
  }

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

  /* ---------- 事件绑定 ---------- */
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

  nodes.pickBtn.addEventListener('click', () => {
    if (!hasImage) return;
    setPicking(!picking);
  });

  if (nodes.historySelectBtn && historyMenu) {
    nodes.historySelectBtn.addEventListener('click', () => {
      historyMenu.openFor(nodes.historySelectBtn, {
        align: 'start',
        onSelect: (hex) => commitColor(hex),
      });
    });
  }

  if (nodes.zoomOutBtn) nodes.zoomOutBtn.addEventListener('click', () => stepStageZoom(-1));
  if (nodes.zoomInBtn) nodes.zoomInBtn.addEventListener('click', () => stepStageZoom(1));
  if (nodes.zoomFitBtn) nodes.zoomFitBtn.addEventListener('click', resetStageView);

  function isZoomControlEvent(event) {
    return Boolean(nodes.zoomControls && event.target instanceof Node && nodes.zoomControls.contains(event.target));
  }

  nodes.stage.addEventListener('wheel', (event) => {
    if (!isOpen || !hasImage || !event.deltaY) return;
    if (isZoomControlEvent(event)) return;
    event.preventDefault();
    let delta = event.deltaY;
    if (event.deltaMode === 1) delta *= 16;
    else if (event.deltaMode === 2) delta *= 320;
    delta = clamp(delta, -240, 240);
    const factor = Math.exp(-delta * 0.0018);
    setStageZoom(stageView.zoom * factor, event);
  }, { passive: false });

  nodes.stage.addEventListener('pointerdown', (event) => {
    if (!isOpen || !hasImage) return;
    if (isZoomControlEvent(event)) return;
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    // 仅在放大后支持拖动平移；100% 时保持点击 / 悬停取色的原始行为。
    if (stageView.zoom <= STAGE_MIN_ZOOM + 0.0005) return;
    panDrag = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      originX: stageView.panX,
      originY: stageView.panY,
      moved: false,
    };
    try {
      nodes.stage.setPointerCapture(event.pointerId);
    } catch (error) {
      /* 合成事件或旧浏览器不支持捕获时仍可依靠普通 pointermove。 */
    }
  });

  const endStagePan = (event) => {
    if (!panDrag || (event && event.pointerId !== panDrag.pointerId)) return;
    const moved = panDrag.moved;
    const pointerId = panDrag.pointerId;
    panDrag = null;
    try {
      nodes.stage.releasePointerCapture(pointerId);
    } catch (error) {
      /* 已释放时忽略。 */
    }
    if (moved) {
      suppressStageClick = true;
      window.setTimeout(() => { suppressStageClick = false; }, 0);
    }
    applyStageView();
  };

  nodes.stage.addEventListener('pointerup', endStagePan);
  nodes.stage.addEventListener('pointercancel', endStagePan);
  window.addEventListener('pointerup', endStagePan);
  window.addEventListener('pointercancel', endStagePan);
  nodes.stage.addEventListener('lostpointercapture', () => {
    if (!panDrag) return;
    const moved = panDrag.moved;
    panDrag = null;
    if (moved) {
      suppressStageClick = true;
      window.setTimeout(() => { suppressStageClick = false; }, 0);
    }
    applyStageView();
  });

  nodes.stage.addEventListener('pointermove', (event) => {
    if (panDrag && event.pointerId === panDrag.pointerId) {
      const dx = event.clientX - panDrag.startX;
      const dy = event.clientY - panDrag.startY;
      if (!panDrag.moved && Math.hypot(dx, dy) > PAN_THRESHOLD) {
        panDrag.moved = true;
        nodes.stage.classList.add('is-panning');
        hideLoupe();
      }
      if (panDrag.moved) {
        stageView.panX = panDrag.originX + dx;
        stageView.panY = panDrag.originY + dy;
        applyStageView();
        event.preventDefault();
        return;
      }
    }
    if (!picking) return;
    const sample = sampleAt(event);
    if (!sample) {
      hideLoupe();
      return;
    }
    showLoupe(sample, event);
  });
  nodes.stage.addEventListener('pointerleave', hideLoupe);
  nodes.stage.addEventListener('pointercancel', hideLoupe);
  nodes.stage.addEventListener('click', (event) => {
    if (isZoomControlEvent(event)) return;
    if (suppressStageClick) {
      suppressStageClick = false;
      return;
    }
    if (!picking) return;
    const sample = sampleAt(event);
    if (sample) commitColor(sample.hex);
  });

  window.addEventListener('resize', () => {
    if (isOpen && hasImage) applyStageView();
  });

  nodes.copyBtn.addEventListener('click', () => {
    if (currentHex) copyHex(currentHex);
  });

  nodes.historyList.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    const copyBtn = target.closest('.history-item__copy');
    if (copyBtn) {
      const hex = normalizeHex(copyBtn.dataset.copyHex || '');
      if (hex) copyHex(hex);
      return;
    }
    const main = target.closest('.history-item__main');
    if (main) {
      const hex = normalizeHex(main.dataset.selectHex || '');
      if (!hex) return;
      currentHex = hex;
      renderResult();
    }
  });

  nodes.historyClear.addEventListener('click', () => {
    if (!history.length) return;
    clearImageColorHistory();
    showToast('已清空取色历史');
  });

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

  // 拖拽误落在舞台外时阻止浏览器直接打开图片，并同样载入第一张。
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
      if (item.kind !== 'file' || !IMAGE_MIME.test(item.type || '')) continue;
      const file = item.getAsFile();
      if (!file) continue;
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
      if (picking) setPicking(false);
      else closeModal();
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

  subscribeImageColorHistory((next) => {
    history = next;
    renderHistory();
  });
  renderResult();
  updateHint();
  applyStageView();

  return { open: openModal, close: closeModal };
}
