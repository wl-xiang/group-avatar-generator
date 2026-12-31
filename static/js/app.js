import {
  clamp,
  normalizeHex,
  hexToRgb,
  hexToHsl,
  hslToHex,
  rgbStringToHsv,
  hsvToHex,
  rotateHue,
  channelSpread,
  toUiAccent,
  ambientTone,
} from './color.js';
import { drawAvatar } from './avatar.js';
import { initImageEyedropper } from './eyedropper.js';
import { initNestedImageTool } from './nest-image.js';
import { initColorHistoryMenu } from './color-history-menu.js';

/* --------------------------------------------------------------------------
   启动配置：由 Flask 模板注入，前后端共用同一份预设与几何
   -------------------------------------------------------------------------- */
const APP = JSON.parse(document.getElementById('app-config').textContent);
const { presets, default: defaults, layers: LAYER_META, geometry, limits } = APP;
const GRADIENT_PATTERNS = APP.gradientPatterns || [];
const GRADIENT_PATTERN_BY_ID = Object.fromEntries(GRADIENT_PATTERNS.map((pattern) => [pattern.id, pattern]));
const GRADIENT_PATTERN_IDS = GRADIENT_PATTERNS.map((pattern) => pattern.id);
const EXPORT_SIZES = limits.sizeOptions;
const STORAGE_KEY = 'ring-atelier:state:v2';
const VIEW_MIN_ZOOM = 1;
const VIEW_MAX_ZOOM = 4;
const VIEW_STEPS = [1, 1.25, 1.5, 2, 2.5, 3, 4];
const QUICK_SWATCHES = [
  '#FFFFFF', '#0B0D12', '#F0C84A', '#EE6C16', '#703AB8', '#0B63F6',
  '#05132E', '#0F2E63', '#10B981', '#EF4444', '#EC4899', '#94A3B8',
];
const LAYER_KEYS = LAYER_META.map((layer) => layer.key);
const LAYER_BY_KEY = Object.fromEntries(LAYER_META.map((layer) => [layer.key, layer]));

const $ = (id) => document.getElementById(id);

const el = {
  brandMark: $('brandMark'),
  avatarCanvas: $('avatarCanvas'),
  previewFrame: $('previewFrame'),
  zoomOutBtn: $('zoomOutBtn'),
  zoomInBtn: $('zoomInBtn'),
  zoomFitBtn: $('zoomFitBtn'),
  zoomValue: $('zoomValue'),
  layerList: $('layerList'),
  transparentToggle: $('transparentToggle'),
  ringCard: $('ringCard'),
  ringToggle: $('ringToggle'),
  ringGapRange: $('ringGapRange'),
  ringGapValue: $('ringGapValue'),
  ringGapMaxLabel: $('ringGapMaxLabel'),
  ringWidthRange: $('ringWidthRange'),
  ringWidthValue: $('ringWidthValue'),
  ringWidthMaxLabel: $('ringWidthMaxLabel'),
  ringGeometryNote: $('ringGeometryNote'),
  lineToggle: $('lineToggle'),
  dotToggle: $('dotToggle'),
  dotDensityRow: $('dotDensityRow'),
  dotDensityRange: $('dotDensityRange'),
  dotDensityValue: $('dotDensityValue'),
  ornamentGapRow: $('ornamentGapRow'),
  ornamentGapRange: $('ornamentGapRange'),
  ornamentGapValue: $('ornamentGapValue'),
  ornamentGapMaxLabel: $('ornamentGapMaxLabel'),
  swapOrnamentsBtn: $('swapOrnamentsBtn'),
  ornamentOrder: $('ornamentOrder'),
  avatarBlurRange: $('avatarBlurRange'),
  avatarBlurValue: $('avatarBlurValue'),
  blurStartRange: $('blurStartRange'),
  blurStartValue: $('blurStartValue'),
  glassBlurRange: $('glassBlurRange'),
  glassBlurValue: $('glassBlurValue'),
  centerGlassRange: $('centerGlassRange'),
  centerGlassValue: $('centerGlassValue'),
  presetGrid: $('presetGrid'),
  shuffleBtn: $('shuffleBtn'),
  presetLabel: $('presetLabel'),
  stageSpecLabel: $('stageSpecLabel'),
  tokenStrip: $('tokenStrip'),
  sizeOptions: $('sizeOptions'),
  sizeNote: $('sizeNote'),
  formatLabel: $('formatLabel'),
  customSizeRow: $('sizeCustomRow'),
  customSizeInput: $('customSizeInput'),
  customSizeHint: $('customSizeHint'),
  nestCard: $('nestCard'),
  nestWhiteToggle: $('nestWhiteToggle'),
  nestSizeRow: $('nestSizeRow'),
  nestSizeInput: $('nestSizeInput'),
  nestSizeAutoBtn: $('nestSizeAutoBtn'),
  nestSizeNote: $('nestSizeNote'),
  exportConfigBtn: $('exportConfigBtn'),
  importConfigBtn: $('importConfigBtn'),
  importConfigInput: $('importConfigInput'),
  resetBtn: $('resetBtn'),
  exportBtns: Array.from(document.querySelectorAll('.js-export')),
  exportLabels: Array.from(document.querySelectorAll('.js-export-label')),
  saveState: $('saveState'),
  saveStateText: $('saveStateText'),
  picker: $('colorPicker'),
  pickerTitle: $('pickerTitle'),
  pickerClose: $('pickerClose'),
  pickerModeRow: $('pickerModeRow'),
  pickerModeSolid: $('pickerModeSolid'),
  pickerModeGradient: $('pickerModeGradient'),
  pickerModeTransparent: $('pickerModeTransparent'),
  pickerGradientPanel: $('pickerGradientPanel'),
  pickerGradientSummary: $('pickerGradientSummary'),
  pickerPatternHint: $('pickerPatternHint'),
  pickerPatterns: $('pickerPatterns'),
  pickerAngleRow: $('pickerAngleRow'),
  pickerAngleRange: $('pickerAngleRange'),
  pickerAngleValue: $('pickerAngleValue'),
  pickerGradientNote: $('pickerGradientNote'),
  focusPad: $('focusPad'),
  focusPadPointer: $('focusPadPointer'),
  focusPointValue: $('focusPointValue'),
  focusPadMode: $('focusPadMode'),
  focusCenterBtn: $('focusCenterBtn'),
  pickerSlots: $('pickerSlots'),
  pickerSlotPrimary: $('pickerSlotPrimary'),
  pickerSlotSecondary: $('pickerSlotSecondary'),
  pickerSlotPrimarySwatch: $('pickerSlotPrimarySwatch'),
  pickerSlotSecondarySwatch: $('pickerSlotSecondarySwatch'),
  pickerSlotPrimaryHex: $('pickerSlotPrimaryHex'),
  pickerSlotSecondaryHex: $('pickerSlotSecondaryHex'),
  pickerBody: $('pickerBody'),
  pickerTransparentNote: $('pickerTransparentNote'),
  pickerToSolid: $('pickerToSolid'),
  svPlane: $('svPlane'),
  svPointer: $('svPointer'),
  hueRange: $('hueRange'),
  hexInput: $('hexInput'),
  rgbReadout: $('rgbReadout'),
  eyedropperBtn: $('eyedropperBtn'),
  pickerHistoryBtn: $('pickerHistoryBtn'),
  copyHexBtn: $('copyHexBtn'),
  quickSwatches: $('quickSwatches'),
  colorModal: $('colorModal'),
  nestModal: $('nestModal'),
  colorHistoryMenu: $('colorHistoryMenu'),
  toastRegion: $('toastRegion'),
};

const mobileQuery = window.matchMedia('(max-width: 860px)');

const layerNodes = {};
const presetNodes = new Map();
const sizeNodes = new Map();
const patternNodes = new Map();

let state = loadState();

let previewRaf = 0;
let saveTimer = 0;

let pickerOpen = false;
let pickerLayer = null;
let pickerSlot = 'primary';
let pickerHsv = { h: 0, s: 0, v: 0 };
let svDragging = false;
let focusDragging = false;
let viewportRaf = 0;
let exporting = false;
let historyMenu = null;

// 预览视口缩放/平移仅影响查看，不写入头像配置与导出图。
const view = { zoom: 1, panX: 0, panY: 0 };
let panDrag = null;
const scrollPanels = [];
let scrollRaf = 0;

/* --------------------------------------------------------------------------
   状态：默认值、校验与本地持久化
   -------------------------------------------------------------------------- */
function sanitizeGradientEntry(source, fallbackHex) {
  const clean = {
    enabled: false,
    color2: fallbackHex,
    pattern: 'linear',
    angle: 135,
    focusX: 0.5,
    focusY: 0.5,
  };
  if (!source || typeof source !== 'object') return clean;

  if (typeof source.enabled === 'boolean') clean.enabled = source.enabled;
  const secondary = normalizeHex(source.color2);
  if (secondary) clean.color2 = secondary;
  // 旧版状态里的「斜纹」已由「放射纹」取代，读取时自动迁移。
  const pattern = source.pattern === 'stripes' ? 'rays' : source.pattern;
  if (GRADIENT_PATTERN_IDS.includes(pattern)) clean.pattern = pattern;
  if (typeof source.angle === 'number' && Number.isFinite(source.angle)) {
    clean.angle = Math.round(clamp(source.angle, limits.gradientAngleMin, limits.gradientAngleMax));
  }
  if (typeof source.focusX === 'number' && Number.isFinite(source.focusX)) {
    clean.focusX = clamp(source.focusX, limits.gradientFocusMin, limits.gradientFocusMax);
  }
  if (typeof source.focusY === 'number' && Number.isFinite(source.focusY)) {
    clean.focusY = clamp(source.focusY, limits.gradientFocusMin, limits.gradientFocusMax);
  }
  return clean;
}

function cloneGradients(source, fallbackColors = defaults) {
  const result = {};
  for (const key of LAYER_KEYS) {
    const entry = source && source[key] ? source[key] : null;
    result[key] = sanitizeGradientEntry(entry, fallbackColors[key]);
  }
  return result;
}

function isGradientActive(key) {
  const grad = state.gradients[key];
  return Boolean(grad && grad.enabled);
}

function activeGradient() {
  return pickerLayer ? state.gradients[pickerLayer] : null;
}

function suggestGradientPair(hex, layerKey = '') {
  const { h, s, l } = hexToHsl(hex);
  if (layerKey === 'background' && s < 12) {
    // 纯黑/灰背景改用圆底色相推导深色渐变，避免随机出脏棕色。
    const baseHsl = hexToHsl(state.base);
    return hslToHex(
      baseHsl.h + 12,
      clamp(baseHsl.s + 18, 35, 85),
      clamp(Math.max(baseHsl.l, 12) + 10, 12, 48),
    );
  }
  const lightMode = l >= 55;
  const nextL = clamp(l + (lightMode ? -30 : 26), 8, 92);
  const nextS = clamp(s < 12 ? 42 : s + 8, 24, 98);
  return hslToHex(h + 30, nextS, nextL);
}

function cssGradientForKey(key) {
  const grad = state.gradients[key];
  const a = state[key];
  const b = grad.color2;
  const fx = Math.round(grad.focusX * 100);
  const fy = Math.round(grad.focusY * 100);
  const angle = Number(grad.angle) || 0;
  switch (grad.pattern) {
    case 'radial':
      return `radial-gradient(circle farthest-corner at ${fx}% ${fy}%, ${a} 0%, ${b} 100%)`;
    case 'conic':
      return `conic-gradient(from ${angle - 180}deg at ${fx}% ${fy}%, ${b} 0deg, ${a} 180deg, ${b} 360deg)`;
    case 'rays':
      return `repeating-conic-gradient(from ${angle}deg at ${fx}% ${fy}%, ${a} 0deg 15deg, ${b} 15deg 30deg)`;
    case 'ripple':
      return `repeating-radial-gradient(circle at ${fx}% ${fy}%, ${a} 0%, ${b} 10%, ${a} 20%)`;
    case 'river':
      return `radial-gradient(ellipse 72% 26% at 30% 45%, ${a} 0%, transparent 72%), radial-gradient(ellipse 66% 28% at 68% 62%, ${a} 0%, transparent 70%), ${b}`;
    case 'tornado':
      return `radial-gradient(circle at ${fx}% ${fy}%, transparent 0 12%, rgba(5, 8, 14, 0.32) 90%), repeating-conic-gradient(from ${angle}deg at ${fx}% ${fy}%, ${a} 0deg 38deg, ${b} 38deg 76deg)`;
    case 'clouds':
      return `radial-gradient(ellipse 58% 62% at 28% 38%, ${a} 0%, transparent 72%), radial-gradient(ellipse 60% 60% at 72% 55%, ${a} 0%, transparent 74%), radial-gradient(ellipse 55% 55% at 45% 80%, ${b} 0%, transparent 72%), ${b}`;
    default:
      return `linear-gradient(${angle}deg, ${b} 0%, ${a} 50%, ${b} 100%)`;
  }
}

function swatchBackground(key) {
  return isGradientActive(key) ? cssGradientForKey(key) : state[key];
}

function directionArrow(angle) {
  const normalized = ((Number(angle) % 360) + 360) % 360;
  const arrows = ['↑', '↗', '→', '↘', '↓', '↙', '←', '↖'];
  return arrows[Math.round(normalized / 45) % 8];
}

function createDefaultState() {
  const firstPreset = presets[0];
  return {
    background: defaults.background,
    transparent: defaults.transparent,
    showRing: defaults.showRing,
    showLine: defaults.showLine,
    showDot: defaults.showDot,
    swapOrnaments: defaults.swapOrnaments,
    dotCount: defaults.dotCount,
    ringWidth: defaults.ringWidth,
    ringGap: defaults.ringGap,
    ornamentGap: typeof defaults.ornamentGap === 'number' ? defaults.ornamentGap : null,
    gradients: cloneGradients(defaults.gradients, defaults),
    base: defaults.base,
    ring: defaults.ring,
    line: defaults.line,
    dot: defaults.dot,
    center: defaults.center,
    blur: defaults.blur,
    blurStart: defaults.blurStart,
    centerGlass: typeof defaults.centerGlass === 'number' ? defaults.centerGlass : 0,
    uiBlur: limits.glassBlurDefault,
    size: defaults.size,
    // 嵌套纯白背景：默认关闭；nestSize 为 null 表示自动跟随头像尺寸的 2 倍。
    nestWhite: Boolean(defaults.nestWhite),
    nestSize: typeof defaults.nestSize === 'number' ? defaults.nestSize : null,
    preset: firstPreset ? firstPreset.id : 'custom',
  };
}

function isValidAvatarSize(value) {
  return Number.isInteger(value) && value >= limits.sizeMin && value <= limits.sizeMax;
}

/** 当前生效的纯白背景边长：自定义值优先，否则跟随头像尺寸的 nestSizeFactor 倍。 */
function resolvedNestSize() {
  const factor = limits.nestSizeFactor ?? 2;
  const fallback = state.size * factor;
  if (state.nestSize === null) return fallback;
  const max = limits.nestSizeMax ?? 4096;
  return Math.round(clamp(state.nestSize, state.size, max));
}

function detectPreset(candidate) {
  const gradientsOff = LAYER_KEYS.every((key) => {
    if (key === 'background' && candidate.transparent) return true;
    const grad = candidate.gradients && candidate.gradients[key];
    return !grad || grad.enabled !== true;
  });
  if (!gradientsOff) return 'custom';
  const matched = presets.find((preset) => Object.entries(preset.colors).every(
    ([key, value]) => value.toUpperCase() === String(candidate[key]).toUpperCase(),
  ));
  return matched ? matched.id : 'custom';
}

function sanitizeState(raw) {
  const clean = createDefaultState();
  if (!raw || typeof raw !== 'object') return clean;

  const rawHasDot = Boolean(normalizeHex(raw.dot));
  for (const key of LAYER_KEYS) {
    const hex = normalizeHex(raw[key]);
    if (hex) clean[key] = hex;
  }
  // 旧版状态没有独立 dot 字段：圆点沿用细衬线颜色，保持原有外观。
  if (!rawHasDot) clean.dot = clean.line;
  for (const key of ['transparent', 'showRing', 'showLine', 'showDot', 'swapOrnaments']) {
    if (typeof raw[key] === 'boolean') clean[key] = raw[key];
  }
  if (raw.gradients && typeof raw.gradients === 'object') {
    for (const key of LAYER_KEYS) {
      clean.gradients[key] = sanitizeGradientEntry(raw.gradients[key], clean[key]);
    }
    // 旧版只保存了细衬线渐变时，圆点原本跟随细衬线渐变，一并迁移。
    if (!raw.gradients.dot && raw.gradients.line) {
      clean.gradients.dot = sanitizeGradientEntry(raw.gradients.line, clean.dot);
    }
  }

  if (typeof raw.dotCount === 'number' && Number.isFinite(raw.dotCount)) {
    clean.dotCount = Math.round(clamp(raw.dotCount, limits.dotCountMin, limits.dotCountMax));
  }
  if (typeof raw.ringGap === 'number' && Number.isFinite(raw.ringGap)) {
    clean.ringGap = Math.round(clamp(raw.ringGap, limits.ringGapMin, limits.ringGapMax));
  }
  if (typeof raw.ringWidth === 'number' && Number.isFinite(raw.ringWidth)) {
    clean.ringWidth = Math.round(clamp(raw.ringWidth, limits.ringWidthMin, limits.ringWidthMax));
  }
  // 环距 + 环宽不能超过可用径向带宽；旧状态或异常值优先收窄环宽，保证不低于细衬线宽度。
  if (clean.ringGap + clean.ringWidth > limits.ringBand) {
    clean.ringWidth = Math.max(limits.ringWidthMin, limits.ringBand - clean.ringGap);
  }
  // ornamentGap 为 null 表示沿用自动规则（粗环显示时距 Logo 2 px；隐藏时随粗环外沿外延）。
  if (raw.ornamentGap === null) {
    clean.ornamentGap = null;
  } else if (typeof raw.ornamentGap === 'number' && Number.isFinite(raw.ornamentGap)) {
    const minGap = limits.ornamentGapMin ?? 0;
    const maxGap = limits.ornamentGapMax ?? 39.5;
    clean.ornamentGap = Math.round(clamp(raw.ornamentGap, minGap, maxGap) * 2) / 2;
  }
  if (typeof raw.blur === 'number' && Number.isFinite(raw.blur)) {
    clean.blur = Math.round(clamp(raw.blur, limits.blurMin, limits.avatarBlurUiMax));
  }
  if (typeof raw.blurStart === 'number' && Number.isFinite(raw.blurStart)) {
    clean.blurStart = Math.round(clamp(raw.blurStart, limits.blurStartMin, limits.blurStartMax));
  }
  if (typeof raw.centerGlass === 'number' && Number.isFinite(raw.centerGlass)) {
    const minGlass = limits.centerGlassMin ?? 0;
    const maxGlass = limits.centerGlassMax ?? 32;
    clean.centerGlass = Math.round(clamp(raw.centerGlass, minGlass, maxGlass));
  }
  if (typeof raw.uiBlur === 'number' && Number.isFinite(raw.uiBlur)) {
    clean.uiBlur = Math.round(clamp(raw.uiBlur, 0, limits.glassBlurMax));
  }
  if (typeof raw.size === 'number' && Number.isFinite(raw.size)) {
    const size = Math.round(raw.size);
    if (isValidAvatarSize(size)) clean.size = size;
  }
  if (typeof raw.nestWhite === 'boolean') clean.nestWhite = raw.nestWhite;
  if (raw.nestSize === null || raw.nestSize === undefined) {
    clean.nestSize = null;
  } else if (typeof raw.nestSize === 'number' && Number.isFinite(raw.nestSize)) {
    const maxNest = limits.nestSizeMax ?? 4096;
    clean.nestSize = Math.round(clamp(raw.nestSize, clean.size, maxNest));
  }

  clean.preset = detectPreset(clean);
  return clean;
}

function loadState() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    return sanitizeState(raw ? JSON.parse(raw) : null);
  } catch (error) {
    console.warn('读取本机设置失败，使用默认值。', error);
    return createDefaultState();
  }
}

function setSaveIndicator(mode) {
  el.saveState.classList.toggle('is-saving', mode === 'saving');
  el.saveState.classList.toggle('is-error', mode === 'error');
  el.saveStateText.textContent = mode === 'saving'
    ? '保存中…'
    : mode === 'error' ? '本机存储不可用' : '已自动保存';
}

function scheduleSave() {
  setSaveIndicator('saving');
  window.clearTimeout(saveTimer);
  saveTimer = window.setTimeout(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
      setSaveIndicator('saved');
    } catch (error) {
      console.warn('保存本机设置失败。', error);
      setSaveIndicator('error');
    }
  }, 180);
}

function avatarConfig() {
  return {
    background: state.background,
    transparent: state.transparent,
    showRing: state.showRing,
    showLine: state.showLine,
    showDot: state.showDot,
    swapOrnaments: state.swapOrnaments,
    dotCount: state.dotCount,
    ringWidth: state.ringWidth,
    ringGap: state.ringGap,
    ornamentGap: state.ornamentGap,
    gradients: cloneGradients(state.gradients, state),
    base: state.base,
    ring: state.ring,
    line: state.line,
    dot: state.dot,
    center: state.center,
    blur: state.blur,
    blurStart: state.blurStart,
    centerGlass: state.centerGlass,
    nestWhite: state.nestWhite,
    nestSize: resolvedNestSize(),
  };
}

function getOrnamentOrderText() {
  const { showRing, showLine, showDot, swapOrnaments } = state;
  if (!showLine && !showDot) return showRing ? '两项均已隐藏' : '粗环与两项装饰均已隐藏';
  const prefix = showRing ? '' : '粗环已隐藏 · ';
  let text;
  if (!showLine) text = `${prefix}仅圆点虚线${showRing ? '外撑至原细衬线位' : '位于外圈'}`;
  else if (!showDot) text = `${prefix}仅细衬线${showRing ? '位于外圈原位' : '位于外圈'}`;
  else text = `${prefix}${swapOrnaments ? '外圈 圆点虚线 · 内圈 细衬线' : '外圈 细衬线 · 内圈 圆点虚线'}`;
  return `${text} · 外圈距 Logo ${formatRadius(currentOrnamentGap())} px`;
}

function formatRadius(value) {
  const n = Number(value);
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

function currentRingGeometry() {
  const inner = geometry.R_GOLD_IN + state.ringGap;
  return { inner, outer: inner + state.ringWidth };
}

/** 自动规则下的装饰外圈中心线到 Logo 边缘（R462）的距离，与 avatar_core.ornament_slots 一致。 */
function ornamentAutoGap() {
  const base = geometry.ORNAMENT_LOGO_GAP_DEFAULT ?? (geometry.ORNAMENT_OUTER_MID - geometry.R_GOLD_IN);
  if (state.showRing) return base;
  const half = Math.max(geometry.ORNAMENT_THICKNESS, geometry.DOT_DIAMETER) / 2;
  const ring = currentRingGeometry();
  return Math.max(base, ring.outer - half - geometry.R_GOLD_IN);
}

function currentOrnamentGap() {
  if (typeof state.ornamentGap === 'number' && Number.isFinite(state.ornamentGap)) return state.ornamentGap;
  return ornamentAutoGap();
}

function ornamentGapMax() {
  if (!state.showRing) return limits.ornamentGapMax ?? 39.5;
  const auto = geometry.ORNAMENT_LOGO_GAP_DEFAULT ?? 2;
  const half = Math.max(geometry.ORNAMENT_THICKNESS, geometry.DOT_DIAMETER) / 2;
  return Math.max(auto, Math.floor((state.ringGap - half) * 2) / 2);
}

/* --------------------------------------------------------------------------
   构建静态节点
   -------------------------------------------------------------------------- */
function renderLayerList() {
  el.layerList.innerHTML = LAYER_META.map((layer) => `
    <div class="layer-item" data-layer-item="${layer.key}">
      <button type="button" class="layer-row" data-layer="${layer.key}" aria-haspopup="dialog" aria-expanded="false" aria-controls="colorPicker">
        <span class="layer-swatch" aria-hidden="true"></span>
        <span class="layer-info">
          <span class="layer-name">${layer.name}<em>${layer.en}</em></span>
          <span class="layer-desc">${layer.desc}</span>
        </span>
        <span class="layer-hex" aria-hidden="true"></span>
        <svg class="layer-arrow" viewBox="0 0 24 24" aria-hidden="true"><use href="#icon-chevron"></use></svg>
      </button>
    </div>
  `).join('');

  el.layerList.querySelectorAll('.layer-row').forEach((row) => {
    const key = row.dataset.layer;
    layerNodes[key] = {
      row,
      swatch: row.querySelector('.layer-swatch'),
      hex: row.querySelector('.layer-hex'),
    };
  });
}

function renderPresetGrid() {
  el.presetGrid.innerHTML = presets.map((preset, index) => {
    const meta = preset.tag || `NO.${String(index + 1).padStart(2, '0')}`;
    return `
      <button type="button" class="preset-card" data-preset="${preset.id}" aria-pressed="false" title="${preset.name}${preset.tag ? ` · ${preset.tag}` : ''}">
        <canvas class="preset-card__mini" width="96" height="96" data-mini="${preset.id}" aria-hidden="true"></canvas>
        <span class="preset-card__body">
          <span class="preset-card__name">${preset.name}</span>
          <span class="preset-card__meta">${meta}</span>
        </span>
        <span class="preset-card__check" aria-hidden="true"><svg viewBox="0 0 24 24"><use href="#icon-check"></use></svg></span>
      </button>
    `;
  }).join('');

  el.presetGrid.querySelectorAll('.preset-card').forEach((card) => {
    const id = card.dataset.preset;
    const mini = card.querySelector('canvas');
    const preset = presets.find((item) => item.id === id);
    if (preset && mini) {
      drawAvatar(mini, {
        ...preset.colors,
        transparent: false,
        showRing: true,
        showLine: true,
        showDot: false,
        swapOrnaments: false,
        dotCount: defaults.dotCount,
        ringWidth: defaults.ringWidth,
        ringGap: defaults.ringGap,
        blur: 0,
        blurStart: 0,
      }, geometry);
    }
    presetNodes.set(id, card);
  });
}

function renderSizeOptions() {
  el.sizeOptions.innerHTML = EXPORT_SIZES.map((size) => (
    `<button type="button" class="size-option" data-size="${size}" aria-pressed="false" title="导出 ${size} × ${size} PNG">${size}</button>`
  )).join('');

  el.sizeOptions.querySelectorAll('.size-option').forEach((button) => {
    sizeNodes.set(Number(button.dataset.size), button);
  });
}

function renderQuickSwatches() {
  el.quickSwatches.innerHTML = QUICK_SWATCHES.map((hex) => (
    `<button type="button" class="quick-swatch" style="--swatch:${hex}" data-hex="${hex}" aria-label="使用色值 ${hex}" aria-pressed="false" title="${hex}"></button>`
  )).join('');
}

function renderPatternOptions() {
  el.pickerPatterns.innerHTML = GRADIENT_PATTERNS.map((pattern) => `
    <button type="button" class="pattern-option" data-pattern="${pattern.id}" aria-pressed="false" title="${pattern.desc}">
      <span class="pattern-option__glyph pattern-option__glyph--${pattern.id}" aria-hidden="true"></span>
      <span>${pattern.name}</span>
    </button>
  `).join('');
  el.pickerPatterns.querySelectorAll('.pattern-option').forEach((button) => {
    patternNodes.set(button.dataset.pattern, button);
  });
}

/* --------------------------------------------------------------------------
   预览绘制
   -------------------------------------------------------------------------- */
function schedulePreview() {
  if (previewRaf) return;
  previewRaf = window.requestAnimationFrame(() => {
    previewRaf = 0;
    drawPreviewNow();
  });
}

function drawPreviewNow() {
  const config = avatarConfig();
  drawAvatar(el.avatarCanvas, config, geometry);
  // 品牌标记只显示圆头像本体，不叠加嵌套纯白背景。
  drawAvatar(el.brandMark, { ...config, blur: 0, nestWhite: false }, geometry);
}

/* --------------------------------------------------------------------------
   预览缩放与拖动（仅视口，不影响导出画布数据）
   -------------------------------------------------------------------------- */
function applyView() {
  view.zoom = clamp(view.zoom, VIEW_MIN_ZOOM, VIEW_MAX_ZOOM);

  const rect = el.previewFrame.getBoundingClientRect();
  const limit = Math.max(0, (Math.min(rect.width, rect.height) * (view.zoom - 1)) / 2);
  view.panX = clamp(view.panX, -limit, limit);
  view.panY = clamp(view.panY, -limit, limit);

  const zoomed = view.zoom > VIEW_MIN_ZOOM + 0.0005;
  if (!zoomed) {
    view.panX = 0;
    view.panY = 0;
  }

  el.avatarCanvas.style.transform = zoomed
    ? `translate3d(${view.panX.toFixed(2)}px, ${view.panY.toFixed(2)}px, 0) scale(${view.zoom.toFixed(4)})`
    : '';
  el.previewFrame.classList.toggle('is-zoomed', zoomed);
  el.previewFrame.classList.toggle('is-panning', Boolean(panDrag));

  const percent = Math.round(view.zoom * 100);
  el.zoomValue.textContent = `${percent}%`;
  el.zoomOutBtn.disabled = view.zoom <= VIEW_MIN_ZOOM + 0.0005;
  el.zoomInBtn.disabled = view.zoom >= VIEW_MAX_ZOOM - 0.0005;
  el.previewFrame.setAttribute(
    'aria-label',
    `头像实时预览，当前缩放 ${percent}%，滚轮缩放${zoomed ? '，按住拖动平移' : '，放大后可拖动平移'}`,
  );
}

function setZoom(nextZoom, anchorEvent = null) {
  const oldZoom = view.zoom;
  const target = clamp(nextZoom, VIEW_MIN_ZOOM, VIEW_MAX_ZOOM);
  if (Math.abs(target - oldZoom) < 0.0005) return;

  // 滚轮缩放时以指针为锚点，保持指针下的内容不动。
  if (anchorEvent && oldZoom > 0) {
    const rect = el.previewFrame.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0) {
      const centerX = rect.left + rect.width / 2;
      const centerY = rect.top + rect.height / 2;
      const dx = anchorEvent.clientX - centerX - view.panX;
      const dy = anchorEvent.clientY - centerY - view.panY;
      const ratio = target / oldZoom;
      view.panX += dx * (1 - ratio);
      view.panY += dy * (1 - ratio);
    }
  }

  view.zoom = target;
  applyView();
}

function stepZoom(direction) {
  const epsilon = 0.001;
  let target;
  if (direction > 0) {
    target = VIEW_STEPS.find((step) => step > view.zoom + epsilon) ?? VIEW_MAX_ZOOM;
  } else {
    target = [...VIEW_STEPS].reverse().find((step) => step < view.zoom - epsilon) ?? VIEW_MIN_ZOOM;
  }
  setZoom(target);
}

function resetView() {
  panDrag = null;
  view.zoom = VIEW_MIN_ZOOM;
  view.panX = 0;
  view.panY = 0;
  applyView();
}

function bindPreviewEvents() {
  el.zoomOutBtn.addEventListener('click', () => stepZoom(-1));
  el.zoomInBtn.addEventListener('click', () => stepZoom(1));
  el.zoomFitBtn.addEventListener('click', resetView);

  el.previewFrame.addEventListener('wheel', (event) => {
    if (!event.deltaY) return;
    event.preventDefault();
    let delta = event.deltaY;
    if (event.deltaMode === 1) delta *= 16;
    else if (event.deltaMode === 2) delta *= 320;
    delta = clamp(delta, -240, 240);
    const factor = Math.exp(-delta * 0.0018);
    setZoom(view.zoom * factor, event);
  }, { passive: false });

  el.previewFrame.addEventListener('pointerdown', (event) => {
    if (view.zoom <= VIEW_MIN_ZOOM + 0.0005) return;
    if (event.pointerType === 'mouse' && event.button !== 0) return;

    panDrag = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      originX: view.panX,
      originY: view.panY,
    };
    el.previewFrame.focus({ preventScroll: true });
    try {
      el.previewFrame.setPointerCapture(event.pointerId);
    } catch (error) {
      /* 合成事件或旧浏览器不支持捕获时，仍可依靠普通 pointermove。 */
    }
    applyView();
    event.preventDefault();
  });

  el.previewFrame.addEventListener('pointermove', (event) => {
    if (!panDrag || event.pointerId !== panDrag.pointerId) return;
    view.panX = panDrag.originX + (event.clientX - panDrag.startX);
    view.panY = panDrag.originY + (event.clientY - panDrag.startY);
    applyView();
  });

  const endPan = (event) => {
    if (!panDrag || (event && event.pointerId !== panDrag.pointerId)) return;
    const pointerId = panDrag.pointerId;
    panDrag = null;
    try {
      el.previewFrame.releasePointerCapture(pointerId);
    } catch (error) {
      /* 已释放时忽略。 */
    }
    applyView();
  };

  el.previewFrame.addEventListener('pointerup', endPan);
  el.previewFrame.addEventListener('pointercancel', endPan);
  window.addEventListener('pointerup', endPan);
  window.addEventListener('pointercancel', endPan);
  el.previewFrame.addEventListener('lostpointercapture', () => {
    if (!panDrag) return;
    panDrag = null;
    applyView();
  });

  el.previewFrame.addEventListener('keydown', (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    let handled = true;
    switch (event.key) {
      case '+':
      case '=':
        stepZoom(1);
        break;
      case '-':
      case '_':
        stepZoom(-1);
        break;
      case '0':
      case 'Home':
        resetView();
        break;
      case 'ArrowLeft':
        view.panX -= 28;
        applyView();
        break;
      case 'ArrowRight':
        view.panX += 28;
        applyView();
        break;
      case 'ArrowUp':
        view.panY -= 28;
        applyView();
        break;
      case 'ArrowDown':
        view.panY += 28;
        applyView();
        break;
      default:
        handled = false;
    }
    if (handled) event.preventDefault();
  });

  window.addEventListener('resize', () => {
    applyView();
    scheduleScrollbars();
  });
}

/* --------------------------------------------------------------------------
   侧栏自绘滚动指示器：避开面板圆角，不占内容宽度
   -------------------------------------------------------------------------- */
function computeScrollbar(entry) {
  const { panel, scroller, rail, thumb } = entry;
  const overflowY = window.getComputedStyle(scroller).overflowY;
  const scrollable = overflowY === 'auto' && scroller.scrollHeight > scroller.clientHeight + 1;
  panel.classList.toggle('is-scrollable', scrollable);

  if (!scrollable) {
    panel.classList.remove('is-scrolling');
    return;
  }

  const track = rail.clientHeight;
  if (track <= 0) return;

  const viewport = scroller.clientHeight;
  const content = scroller.scrollHeight;
  const thumbHeight = Math.max(30, Math.min(track, (track * viewport) / content));
  const travel = Math.max(0, track - thumbHeight);
  const maxScroll = Math.max(1, content - viewport);
  const offset = clamp(scroller.scrollTop / maxScroll, 0, 1) * travel;

  thumb.style.height = `${thumbHeight.toFixed(1)}px`;
  thumb.style.transform = `translate3d(0, ${offset.toFixed(1)}px, 0)`;
}

function updateScrollbars() {
  scrollRaf = 0;
  scrollPanels.forEach(computeScrollbar);
}

function scheduleScrollbars() {
  if (scrollRaf) return;
  scrollRaf = window.requestAnimationFrame(updateScrollbars);
}

function initScrollbars() {
  document.querySelectorAll('.panel').forEach((panel) => {
    const scroller = panel.querySelector('.panel__scroll');
    const rail = panel.querySelector('.panel__scrollbar');
    const thumb = rail ? rail.querySelector('.panel__scrollbar__thumb') : null;
    if (!scroller || !rail || !thumb) return;

    const entry = { panel, scroller, rail, thumb, scrollTimer: 0 };
    scrollPanels.push(entry);

    scroller.addEventListener('scroll', () => {
      computeScrollbar(entry);
      panel.classList.add('is-scrolling');
      window.clearTimeout(entry.scrollTimer);
      entry.scrollTimer = window.setTimeout(() => panel.classList.remove('is-scrolling'), 900);
    }, { passive: true });

    if ('ResizeObserver' in window) {
      const observer = new ResizeObserver(scheduleScrollbars);
      observer.observe(scroller);
      observer.observe(panel);
    }
  });

  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(scheduleScrollbars).catch(() => {});
  }
  updateScrollbars();
}

/* --------------------------------------------------------------------------
   状态 → 界面
   -------------------------------------------------------------------------- */
function rgbCsv(value) {
  const { r, g, b } = hexToRgb(value);
  return `${r}, ${g}, ${b}`;
}

function buildAmbientTones(current) {
  const accentTone = ambientTone(current.line);
  const candidates = [
    ['base', current.base],
    ['ring', current.ring],
    ['center', current.center],
  ].sort((a, b) => channelSpread(b[1]) - channelSpread(a[1]));

  const secondaryTone = ambientTone(candidates[0][1]);
  const tertiaryTone = ambientTone(rotateHue(current.center, 44));
  return {
    a: rgbCsv(accentTone),
    b: rgbCsv(secondaryTone),
    c: rgbCsv(tertiaryTone),
  };
}

function setRangeFill(input, percent) {
  input.style.setProperty('--fill', `${clamp(percent, 0, 100).toFixed(2)}%`);
}

function formatPx(value) {
  return `${Number.isInteger(value) ? value : Number(value).toFixed(1)} px`;
}

function updateLayerRows() {
  for (const key of LAYER_KEYS) {
    const node = layerNodes[key];
    const isAlpha = key === 'background' && state.transparent;
    const active = pickerOpen && pickerLayer === key;
    const gradient = !isAlpha && isGradientActive(key);

    node.swatch.style.setProperty('--swatch', state[key]);
    node.swatch.style.setProperty('--swatch-bg', gradient ? swatchBackground(key) : `var(--swatch)`);
    node.swatch.dataset.transparent = isAlpha ? 'true' : 'false';
    node.swatch.dataset.gradient = gradient ? 'true' : 'false';
    node.hex.textContent = isAlpha ? '透明' : gradient ? '渐变' : state[key];
    node.row.classList.toggle('is-active', active);
    node.row.classList.toggle('is-gradient', gradient);
    node.row.setAttribute('aria-expanded', String(active));
    node.row.title = isAlpha
      ? `${LAYER_BY_KEY[key].name}：透明画布`
      : gradient
        ? `${LAYER_BY_KEY[key].name}：${state[key]} → ${state.gradients[key].color2}`
        : `${LAYER_BY_KEY[key].name}：${state[key]}`;
  }
}

function renderTokens() {
  el.tokenStrip.innerHTML = LAYER_META.map((layer) => {
    const key = layer.key;
    const isAlpha = key === 'background' && state.transparent;
    const gradient = !isAlpha && isGradientActive(key);
    const display = isAlpha ? '透明' : gradient ? `${state[key]}→${state.gradients[key].color2}` : state[key];
    const bg = gradient ? cssGradientForKey(key) : state[key];
    const dot = isAlpha
      ? '<span class="token-chip__dot token-chip__dot--alpha" aria-hidden="true"></span>'
      : `<span class="token-chip__dot" style="background:${bg}" aria-hidden="true"></span>`;
    return `
      <div class="token-chip" title="${layer.name}：${display}">
        ${dot}
        <span class="token-chip__label">${layer.name}</span>
        <span class="token-chip__hex">${display}</span>
      </div>
    `;
  }).join('');
}

function applyState(options = {}) {
  const {
    persist = true,
    pickerSync = 'derive',
    syncHexInput = true,
    skipPickerReposition = false,
    syncSizeInput = true,
    syncNestInput = true,
  } = options;

  if (!isValidAvatarSize(state.size)) state.size = defaults.size;
  if (state.nestSize !== null) {
    const maxNest = limits.nestSizeMax ?? 4096;
    state.nestSize = Math.round(clamp(state.nestSize, state.size, maxNest));
  }
  state.preset = detectPreset(state);

  const root = document.documentElement;
  const accent = toUiAccent(state.line);
  const tones = buildAmbientTones(state);
  const glassAlpha = 0.88 - (state.uiBlur / limits.glassBlurMax) * 0.24;

  root.style.setProperty('--accent', accent.accent);
  root.style.setProperty('--accent-rgb', accent.rgb);
  root.style.setProperty('--accent-ink', accent.ink);
  root.style.setProperty('--ui-blur', `${state.uiBlur}px`);
  root.style.setProperty('--glass-alpha', glassAlpha.toFixed(3));
  root.style.setProperty('--ambient-a', tones.a);
  root.style.setProperty('--ambient-b', tones.b);
  root.style.setProperty('--ambient-c', tones.c);
  root.style.setProperty('--base-rgb', rgbCsv(state.base));
  root.style.setProperty('--ring-rgb', rgbCsv(state.ring));
  root.style.setProperty('--line-rgb', rgbCsv(state.line));
  root.style.setProperty('--center-rgb', rgbCsv(state.center));
  root.style.setProperty('--ornament-color', state.line);
  root.style.setProperty('--ornament-dot-color', state.dot);

  el.previewFrame.classList.toggle('is-transparent', state.transparent);
  el.transparentToggle.setAttribute('aria-checked', String(state.transparent));

  el.ringToggle.setAttribute('aria-checked', String(state.showRing));
  el.ringCard.classList.toggle('is-hidden-ring', !state.showRing);
  const ringMaxGap = Math.max(limits.ringGapMin, limits.ringBand - state.ringWidth);
  const ringMaxWidth = Math.max(limits.ringWidthMin, limits.ringBand - state.ringGap);
  el.ringGapRange.min = String(limits.ringGapMin);
  el.ringGapRange.max = String(ringMaxGap);
  el.ringGapRange.value = String(state.ringGap);
  el.ringGapValue.textContent = `${state.ringGap} px`;
  if (el.ringGapMaxLabel) el.ringGapMaxLabel.textContent = `${ringMaxGap} px`;
  setRangeFill(el.ringGapRange, ringMaxGap > limits.ringGapMin
    ? ((state.ringGap - limits.ringGapMin) / (ringMaxGap - limits.ringGapMin)) * 100
    : 100);
  el.ringWidthRange.min = String(limits.ringWidthMin);
  el.ringWidthRange.max = String(ringMaxWidth);
  el.ringWidthRange.value = String(state.ringWidth);
  el.ringWidthValue.textContent = `${state.ringWidth} px`;
  if (el.ringWidthMaxLabel) el.ringWidthMaxLabel.textContent = `${ringMaxWidth} px`;
  setRangeFill(el.ringWidthRange, ringMaxWidth > limits.ringWidthMin
    ? ((state.ringWidth - limits.ringWidthMin) / (ringMaxWidth - limits.ringWidthMin)) * 100
    : 100);
  const ringRadii = currentRingGeometry();
  const ornamentMaxGap = ornamentGapMax();
  if (typeof state.ornamentGap === 'number' && Number.isFinite(state.ornamentGap)) {
    state.ornamentGap = Math.round(
      clamp(state.ornamentGap, limits.ornamentGapMin, ornamentMaxGap) * 2,
    ) / 2;
  }
  const activeOrnamentGap = currentOrnamentGap();
  const ornamentsVisible = state.showLine || state.showDot;
  const ornamentsHidden = !ornamentsVisible;
  el.ringGeometryNote.textContent = state.showRing
    ? `外沿 R${formatRadius(ringRadii.outer)} · 内沿 R${formatRadius(ringRadii.inner)} · 环宽 ${state.ringWidth} px`
    : ornamentsHidden
      ? '粗环已隐藏 · 内圈装饰均已隐藏'
      : `粗环已隐藏 · 装饰外圈距 Logo ${formatRadius(activeOrnamentGap)} px`;
  el.ringCard.title = state.showRing ? '关闭后内圈装饰会自动向外延展' : '开启粗环后内圈装饰回到原位';

  el.lineToggle.setAttribute('aria-checked', String(state.showLine));
  el.dotToggle.setAttribute('aria-checked', String(state.showDot));
  const bothOrnaments = state.showLine && state.showDot;
  el.swapOrnamentsBtn.disabled = !bothOrnaments;
  el.swapOrnamentsBtn.setAttribute('aria-pressed', String(bothOrnaments && state.swapOrnaments));
  el.swapOrnamentsBtn.title = bothOrnaments
    ? '对调细衬线与圆点虚线的内外位置'
    : '两项装饰均显示时可对调内外位置';

  if (el.ornamentGapRange) {
    el.ornamentGapRange.min = String(limits.ornamentGapMin);
    el.ornamentGapRange.max = String(ornamentMaxGap);
    el.ornamentGapRange.step = '0.5';
    el.ornamentGapRange.value = String(activeOrnamentGap);
    el.ornamentGapRange.disabled = !ornamentsVisible;
    el.ornamentGapRange.setAttribute('aria-valuetext', `外圈距 Logo ${formatRadius(activeOrnamentGap)} px`);
    setRangeFill(el.ornamentGapRange, ornamentMaxGap > limits.ornamentGapMin
      ? ((activeOrnamentGap - limits.ornamentGapMin) / (ornamentMaxGap - limits.ornamentGapMin)) * 100
      : 100);
  }
  if (el.ornamentGapValue) el.ornamentGapValue.textContent = `${formatRadius(activeOrnamentGap)} px`;
  if (el.ornamentGapMaxLabel) el.ornamentGapMaxLabel.textContent = `${formatRadius(ornamentMaxGap)} px`;
  if (el.ornamentGapRow) {
    el.ornamentGapRow.classList.toggle('is-disabled', !ornamentsVisible);
    el.ornamentGapRow.title = ornamentsVisible
      ? '同时调节细衬线与圆点虚线（最外侧装饰中心线）到 Logo 边缘的距离'
      : '开启细衬线或圆点虚线后可调节距 Logo 边缘的距离';
  }
  el.ornamentOrder.textContent = getOrnamentOrderText();

  el.dotDensityRange.min = String(limits.dotCountMin);
  el.dotDensityRange.max = String(limits.dotCountMax);
  el.dotDensityRange.value = String(state.dotCount);
  el.dotDensityValue.textContent = `${state.dotCount} 点`;
  setRangeFill(el.dotDensityRange, ((state.dotCount - limits.dotCountMin) / (limits.dotCountMax - limits.dotCountMin)) * 100);
  el.dotDensityRange.disabled = !state.showDot;
  el.dotDensityRow.classList.toggle('is-disabled', !state.showDot);
  el.dotDensityRow.title = state.showDot ? '调节圆点虚线的圆点数量' : '开启圆点虚线后可调节密度';

  updateLayerRows();

  // 滑块
  el.avatarBlurRange.value = String(state.blur);
  el.avatarBlurValue.textContent = formatPx(state.blur);
  setRangeFill(el.avatarBlurRange, (state.blur / limits.avatarBlurUiMax) * 100);

  el.blurStartRange.min = String(limits.blurStartMin);
  el.blurStartRange.max = String(limits.blurStartMax);
  el.blurStartRange.value = String(state.blurStart);
  el.blurStartValue.textContent = state.blurStart === 0 ? '圆周' : `内移 ${state.blurStart} px`;
  setRangeFill(el.blurStartRange, ((state.blurStart - limits.blurStartMin) / (limits.blurStartMax - limits.blurStartMin)) * 100);

  el.glassBlurRange.value = String(state.uiBlur);
  el.glassBlurValue.textContent = formatPx(state.uiBlur);
  setRangeFill(el.glassBlurRange, (state.uiBlur / limits.glassBlurMax) * 100);

  el.centerGlassRange.value = String(state.centerGlass);
  el.centerGlassValue.textContent = formatPx(state.centerGlass);
  setRangeFill(el.centerGlassRange, (state.centerGlass / limits.centerGlassMax) * 100);

  // 预设
  presetNodes.forEach((card, id) => {
    const active = id === state.preset;
    card.classList.toggle('is-active', active);
    card.setAttribute('aria-pressed', String(active));
  });

  const activePreset = presets.find((preset) => preset.id === state.preset);
  el.presetLabel.textContent = activePreset ? activePreset.name : '自定义配色';

  const nestSize = resolvedNestSize();
  const nestAuto = state.nestSize === null;
  el.stageSpecLabel.textContent = state.nestWhite
    ? `白底 ${nestSize} px · 头像 ${state.size} px`
    : `导出 ${state.size} px`;

  // 导出尺寸与格式
  sizeNodes.forEach((button, size) => {
    const active = size === state.size;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-pressed', String(active));
  });
  if (syncSizeInput) {
    el.customSizeInput.value = String(state.size);
    el.customSizeInput.removeAttribute('aria-invalid');
    el.customSizeRow.classList.remove('is-invalid');
    el.customSizeHint.textContent = `${limits.sizeMin}–${limits.sizeMax} 整数`;
  }
  el.sizeNote.textContent = state.nestWhite
    ? `头像 ${state.size} × ${state.size}`
    : `${state.size} × ${state.size}`;

  // 嵌套纯白背景
  el.nestWhiteToggle.setAttribute('aria-checked', String(state.nestWhite));
  el.nestCard.classList.toggle('is-off', !state.nestWhite);
  el.nestSizeRow.classList.toggle('is-disabled', !state.nestWhite);
  el.nestSizeInput.disabled = !state.nestWhite;
  el.nestSizeInput.min = String(state.size);
  el.nestSizeInput.max = String(limits.nestSizeMax ?? 4096);
  el.nestSizeInput.placeholder = String(state.size * (limits.nestSizeFactor ?? 2));
  if (syncNestInput) {
    el.nestSizeInput.value = String(nestSize);
    el.nestSizeInput.removeAttribute('aria-invalid');
    el.nestSizeRow.classList.remove('is-invalid');
  }
  el.nestSizeAutoBtn.disabled = !state.nestWhite || nestAuto;
  el.nestSizeAutoBtn.setAttribute('aria-pressed', String(nestAuto));
  el.nestSizeAutoBtn.title = nestAuto
    ? '当前为自动：跟随头像尺寸的两倍'
    : '恢复为头像尺寸的两倍（自动跟随）';
  el.nestSizeNote.textContent = state.nestWhite
    ? `${nestAuto ? '自动 2× 头像尺寸' : '自定义尺寸'} · 白底 ${nestSize} × ${nestSize}，头像居中 ${state.size} × ${state.size}。`
    : `开启后默认取头像尺寸的 2 倍（${state.size * (limits.nestSizeFactor ?? 2)} × ${state.size * (limits.nestSizeFactor ?? 2)}），白底 1:1，头像居中。`;
  el.formatLabel.textContent = state.nestWhite || !state.transparent ? 'PNG · RGB' : 'PNG · RGBA';

  renderTokens();
  schedulePreview();

  if (pickerOpen) {
    if (pickerSync === 'preserve') {
      syncPickerStructure();
      updatePickerChrome({ syncHexInput });
    } else {
      syncPickerFromLayer();
    }
    if (!skipPickerReposition) positionPicker();
  }

  if (persist) scheduleSave();
}

/* --------------------------------------------------------------------------
   调色盘浮层
   -------------------------------------------------------------------------- */
const PATTERN_HINTS = {
  linear: '线性光带',
  radial: '径向光晕',
  conic: '锥形旋光',
  rays: '放射光束',
  ripple: '同心涟漪',
  river: '蜿蜒河道',
  tornado: '螺旋风带',
  clouds: '柔和云海',
};
const FOCUS_PAD_LABELS = {
  radial: '光晕中心',
  conic: '旋光中心',
  ripple: '涟漪中心',
  tornado: '风眼中心',
  river: '河道起点',
  clouds: '云海亮部',
};
const CENTER_PATTERN_LABELS = {
  radial: '中心扩散',
  ripple: '同心涟漪',
  clouds: '自然晕染',
};

function pickerColorValue() {
  if (!pickerLayer) return defaults.line;
  const grad = state.gradients[pickerLayer];
  if (pickerSlot === 'secondary' && grad && grad.enabled) return grad.color2;
  return state[pickerLayer];
}

function setPickerColorValue(hex) {
  if (!pickerLayer) return;
  const grad = state.gradients[pickerLayer];
  if (pickerSlot === 'secondary' && grad && grad.enabled) {
    grad.color2 = hex;
  } else {
    state[pickerLayer] = hex;
  }
}

function setPickerModeButton(button, active) {
  button.classList.toggle('is-active', active);
  button.setAttribute('aria-pressed', String(active));
}

function updatePickerSlotChrome() {
  if (!pickerLayer) return;
  const grad = state.gradients[pickerLayer];
  const gradientOn = Boolean(grad && grad.enabled);
  if (!gradientOn && pickerSlot === 'secondary') pickerSlot = 'primary';

  el.pickerSlots.hidden = !gradientOn;
  const primaryActive = pickerSlot !== 'secondary';
  el.pickerSlotPrimary.classList.toggle('is-active', primaryActive);
  el.pickerSlotPrimary.setAttribute('aria-pressed', String(primaryActive));
  el.pickerSlotSecondary.classList.toggle('is-active', !primaryActive);
  el.pickerSlotSecondary.setAttribute('aria-pressed', String(!primaryActive));

  const first = state[pickerLayer];
  const second = grad ? grad.color2 : first;
  el.pickerSlotPrimarySwatch.style.background = first;
  el.pickerSlotSecondarySwatch.style.background = second;
  el.pickerSlotPrimaryHex.textContent = first;
  el.pickerSlotSecondaryHex.textContent = second;
}

function syncPickerStructure() {
  if (!pickerOpen || !pickerLayer) return;

  const isBackground = pickerLayer === 'background';
  const isTransparent = isBackground && state.transparent;
  const grad = state.gradients[pickerLayer];
  const gradientOn = Boolean(grad && grad.enabled) && !isTransparent;
  if (!grad.enabled && pickerSlot === 'secondary') pickerSlot = 'primary';

  el.pickerModeRow.hidden = false;
  el.pickerModeTransparent.hidden = !isBackground;
  setPickerModeButton(el.pickerModeSolid, !isTransparent && !gradientOn);
  setPickerModeButton(el.pickerModeGradient, !isTransparent && gradientOn);
  setPickerModeButton(el.pickerModeTransparent, isTransparent);

  el.pickerBody.hidden = isTransparent;
  el.pickerTransparentNote.hidden = !isTransparent;
  el.pickerGradientPanel.hidden = !gradientOn;
  el.picker.classList.toggle('has-gradient', gradientOn);

  updatePickerSlotChrome();

  if (!gradientOn || !grad) {
    el.pickerGradientSummary.textContent = '';
    el.pickerPatternHint.textContent = '';
    el.pickerGradientNote.textContent = '';
    return;
  }

  const patternMeta = GRADIENT_PATTERN_BY_ID[grad.pattern] || GRADIENT_PATTERNS[0];
  const usesAngle = !patternMeta || patternMeta.usesAngle !== false;
  const arrow = directionArrow(grad.angle);

  el.pickerPatterns.style.setProperty('--ga', state[pickerLayer]);
  el.pickerPatterns.style.setProperty('--gb', grad.color2);
  patternNodes.forEach((button, id) => {
    const active = id === grad.pattern;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-pressed', String(active));
  });

  el.pickerAngleRow.hidden = !usesAngle;
  el.pickerAngleRange.min = String(limits.gradientAngleMin);
  el.pickerAngleRange.max = String(limits.gradientAngleMax);
  el.pickerAngleRange.value = String(grad.angle);
  el.pickerAngleValue.textContent = `${grad.angle}° ${arrow}`;
  setRangeFill(
    el.pickerAngleRange,
    ((grad.angle - limits.gradientAngleMin) / (limits.gradientAngleMax - limits.gradientAngleMin)) * 100,
  );

  el.pickerGradientSummary.textContent = `${patternMeta ? patternMeta.name : grad.pattern} · ${usesAngle ? `${grad.angle}° ${arrow}` : (CENTER_PATTERN_LABELS[grad.pattern] || '中心扩散')}`;
  el.pickerPatternHint.textContent = PATTERN_HINTS[grad.pattern] || '';

  const fxPct = Math.round(grad.focusX * 100);
  const fyPct = Math.round(grad.focusY * 100);
  el.focusPadPointer.style.left = `${(grad.focusX * 100).toFixed(2)}%`;
  el.focusPadPointer.style.top = `${(grad.focusY * 100).toFixed(2)}%`;
  el.focusPadPointer.style.setProperty('--focus-color', state[pickerLayer]);
  el.focusPointValue.textContent = `X ${fxPct}% · Y ${fyPct}%`;
  el.focusPad.setAttribute('aria-valuenow', String(fxPct));
  el.focusPad.setAttribute('aria-valuetext', `高亮位置：水平 ${fxPct}%，垂直 ${fyPct}%`);
  el.focusPadMode.textContent = FOCUS_PAD_LABELS[grad.pattern] || '高亮光带位置';
  el.pickerGradientNote.textContent = patternMeta ? patternMeta.desc : '';
}

function updatePickerChrome({ syncHexInput = true } = {}) {
  if (!pickerLayer) return;

  const { h, s, v } = pickerHsv;
  const hex = hsvToHex(h, s, v);
  const { r, g, b } = hexToRgb(hex);

  el.svPlane.style.backgroundColor = `hsl(${Math.round(h)}, 100%, 50%)`;
  el.svPointer.style.left = `${(s * 100).toFixed(2)}%`;
  el.svPointer.style.top = `${((1 - v) * 100).toFixed(2)}%`;
  el.svPointer.style.setProperty('--pointer-color', hex);

  el.hueRange.value = String(Math.round(h));
  el.hueRange.style.setProperty('--hue-color', `hsl(${Math.round(h)}, 100%, 50%)`);

  if (syncHexInput) el.hexInput.value = hex;
  el.rgbReadout.textContent = `${r}, ${g}, ${b}`;
  el.svPlane.setAttribute('aria-valuenow', String(Math.round(s * 100)));
  el.svPlane.setAttribute(
    'aria-valuetext',
    `饱和度 ${Math.round(s * 100)}%，明度 ${Math.round(v * 100)}%，当前色值 ${hex}`,
  );

  el.quickSwatches.querySelectorAll('.quick-swatch').forEach((swatch) => {
    const active = swatch.dataset.hex === hex;
    swatch.classList.toggle('is-active', active);
    swatch.setAttribute('aria-pressed', String(active));
  });
}

function syncPickerFromLayer() {
  if (!pickerOpen || !pickerLayer) return;

  syncPickerStructure();

  const isBackground = pickerLayer === 'background';
  const isTransparent = isBackground && state.transparent;
  if (isTransparent) {
    el.rgbReadout.textContent = '—';
    return;
  }

  pickerHsv = rgbStringToHsv(pickerColorValue());
  updatePickerChrome();
}

function openPicker(layerKey, anchorRow) {
  if (!LAYER_BY_KEY[layerKey]) return;
  if (historyMenu && historyMenu.isOpen()) historyMenu.close({ restoreFocus: false });

  pickerOpen = true;
  pickerLayer = layerKey;
  pickerSlot = 'primary';
  el.pickerTitle.textContent = LAYER_BY_KEY[layerKey].name;
  el.picker.hidden = false;
  el.picker.dataset.sheet = mobileQuery.matches ? 'true' : 'false';
  syncPickerFromLayer();
  updateLayerRows();
  positionPicker();

  // 键盘打开时把焦点交给色板，方便方向键微调；不影响鼠标操作。
  if (document.activeElement === anchorRow && anchorRow.matches(':focus-visible')) {
    el.svPlane.focus({ preventScroll: true });
  }
}

function closePicker({ restoreFocus = false } = {}) {
  if (!pickerOpen) return;
  if (historyMenu && historyMenu.isOpen()) historyMenu.close({ restoreFocus: false });
  const lastLayer = pickerLayer;
  pickerOpen = false;
  pickerLayer = null;
  svDragging = false;
  focusDragging = false;
  el.picker.hidden = true;
  el.picker.dataset.sheet = 'false';
  el.picker.style.left = '';
  el.picker.style.top = '';
  updateLayerRows();

  if (restoreFocus && lastLayer && layerNodes[lastLayer]) {
    layerNodes[lastLayer].row.focus({ preventScroll: true });
  }
}

function positionPicker() {
  if (!pickerOpen) return;

  if (mobileQuery.matches) {
    el.picker.dataset.sheet = 'true';
    el.picker.style.left = '';
    el.picker.style.top = '';
    return;
  }

  el.picker.dataset.sheet = 'false';
  const node = layerNodes[pickerLayer];
  const anchor = node ? node.swatch : null;
  if (!anchor) return;

  const rect = anchor.getBoundingClientRect();
  const gap = 14;
  const margin = 12;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const pw = el.picker.offsetWidth || 300;
  const ph = el.picker.offsetHeight || 430;

  let left = rect.right + gap;
  if (left + pw > vw - margin) {
    left = rect.left - pw - gap;
    if (left < margin) left = clamp(rect.left, margin, Math.max(margin, vw - pw - margin));
  }
  left = clamp(left, margin, Math.max(margin, vw - pw - margin));

  let top = rect.top - 26;
  if (top + ph > vh - margin) top = vh - margin - ph;
  top = clamp(top, margin, Math.max(margin, vh - ph - margin));

  el.picker.style.left = `${Math.round(left)}px`;
  el.picker.style.top = `${Math.round(top)}px`;
}

function scheduleViewportUpdate() {
  if (viewportRaf) return;
  viewportRaf = window.requestAnimationFrame(() => {
    viewportRaf = 0;
    if (!pickerOpen) return;
    el.picker.dataset.sheet = mobileQuery.matches ? 'true' : 'false';
    positionPicker();
  });
}

function commitPickerHsv({ fromHexInput = false } = {}) {
  if (!pickerLayer) return;
  const hex = hsvToHex(pickerHsv.h, pickerHsv.s, pickerHsv.v);
  setPickerColorValue(hex);
  applyState({
    pickerSync: 'preserve',
    syncHexInput: !fromHexInput,
    skipPickerReposition: true,
  });
}

function updatePickerFromPointer(event) {
  const rect = el.svPlane.getBoundingClientRect();
  pickerHsv.s = clamp((event.clientX - rect.left) / rect.width, 0, 1);
  pickerHsv.v = clamp(1 - (event.clientY - rect.top) / rect.height, 0, 1);
  commitPickerHsv();
}

function updateFocusFromPointer(event) {
  if (!pickerLayer) return;
  const grad = activeGradient();
  if (!grad || !grad.enabled) return;
  const rect = el.focusPad.getBoundingClientRect();
  grad.focusX = Math.round(clamp((event.clientX - rect.left) / rect.width, 0, 1) * 100) / 100;
  grad.focusY = Math.round(clamp((event.clientY - rect.top) / rect.height, 0, 1) * 100) / 100;
  applyState({ pickerSync: 'preserve', skipPickerReposition: true });
}

/* --------------------------------------------------------------------------
   调色盘交互
   -------------------------------------------------------------------------- */
function bindPickerEvents() {
  el.layerList.addEventListener('click', (event) => {
    const row = event.target.closest('.layer-row');
    if (!row) return;
    const key = row.dataset.layer;
    if (pickerOpen && pickerLayer === key) {
      closePicker();
    } else {
      openPicker(key, row);
    }
  });

  el.pickerClose.addEventListener('click', () => closePicker({ restoreFocus: true }));

  el.pickerModeSolid.addEventListener('click', () => {
    if (!pickerLayer) return;
    const isBackground = pickerLayer === 'background';
    const grad = state.gradients[pickerLayer];
    let changed = false;
    if (isBackground && state.transparent) {
      state.transparent = false;
      changed = true;
    }
    if (grad.enabled) {
      grad.enabled = false;
      changed = true;
    }
    pickerSlot = 'primary';
    if (changed) applyState({ pickerSync: 'derive' });
  });

  el.pickerModeGradient.addEventListener('click', () => {
    if (!pickerLayer) return;
    const isBackground = pickerLayer === 'background';
    const grad = state.gradients[pickerLayer];
    const alreadyActive = grad.enabled && !(isBackground && state.transparent);
    if (alreadyActive) {
      pickerSlot = 'primary';
      syncPickerFromLayer();
      return;
    }
    if (isBackground && state.transparent) state.transparent = false;
    if (!grad.enabled) {
      grad.enabled = true;
      if (String(grad.color2).toUpperCase() === String(state[pickerLayer]).toUpperCase()) {
        grad.color2 = suggestGradientPair(state[pickerLayer], pickerLayer);
      }
    }
    pickerSlot = 'primary';
    applyState({ pickerSync: 'derive' });
  });

  el.pickerModeTransparent.addEventListener('click', () => {
    if (pickerLayer !== 'background' || state.transparent) return;
    state.transparent = true;
    applyState({ pickerSync: 'derive' });
  });

  el.pickerToSolid.addEventListener('click', () => {
    if (!pickerLayer) return;
    state.transparent = false;
    state.gradients[pickerLayer].enabled = false;
    pickerSlot = 'primary';
    applyState({ pickerSync: 'derive' });
  });

  el.pickerSlotPrimary.addEventListener('click', () => {
    pickerSlot = 'primary';
    syncPickerFromLayer();
  });

  el.pickerSlotSecondary.addEventListener('click', () => {
    if (!pickerLayer || !state.gradients[pickerLayer].enabled) return;
    pickerSlot = 'secondary';
    syncPickerFromLayer();
  });

  el.pickerPatterns.addEventListener('click', (event) => {
    const button = event.target.closest('.pattern-option');
    const grad = activeGradient();
    if (!button || !grad || !grad.enabled) return;
    const pattern = button.dataset.pattern;
    if (!GRADIENT_PATTERN_IDS.includes(pattern) || grad.pattern === pattern) return;
    grad.pattern = pattern;
    applyState({ pickerSync: 'preserve' });
  });

  el.pickerAngleRange.addEventListener('input', () => {
    const grad = activeGradient();
    if (!grad || !grad.enabled) return;
    grad.angle = Math.round(clamp(
      Number(el.pickerAngleRange.value) || 0,
      limits.gradientAngleMin,
      limits.gradientAngleMax,
    ));
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.focusPad.addEventListener('pointerdown', (event) => {
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    const grad = activeGradient();
    if (!grad || !grad.enabled) return;
    focusDragging = true;
    el.focusPad.focus({ preventScroll: true });
    try {
      el.focusPad.setPointerCapture(event.pointerId);
    } catch (error) {
      /* 部分浏览器在合成事件下不支持捕获，忽略即可。 */
    }
    updateFocusFromPointer(event);
  });

  el.focusPad.addEventListener('pointermove', (event) => {
    if (!focusDragging) return;
    updateFocusFromPointer(event);
  });

  const endFocusDrag = (event) => {
    if (!focusDragging) return;
    focusDragging = false;
    try {
      el.focusPad.releasePointerCapture(event.pointerId);
    } catch (error) {
      /* 已释放时忽略。 */
    }
  };
  el.focusPad.addEventListener('pointerup', endFocusDrag);
  el.focusPad.addEventListener('pointercancel', endFocusDrag);
  el.focusPad.addEventListener('lostpointercapture', () => { focusDragging = false; });

  el.focusPad.addEventListener('keydown', (event) => {
    const grad = activeGradient();
    if (!grad || !grad.enabled) return;
    const step = event.shiftKey ? 0.01 : 0.05;
    let handled = true;
    switch (event.key) {
      case 'ArrowLeft': grad.focusX = Math.round(clamp(grad.focusX - step, 0, 1) * 100) / 100; break;
      case 'ArrowRight': grad.focusX = Math.round(clamp(grad.focusX + step, 0, 1) * 100) / 100; break;
      case 'ArrowUp': grad.focusY = Math.round(clamp(grad.focusY - step, 0, 1) * 100) / 100; break;
      case 'ArrowDown': grad.focusY = Math.round(clamp(grad.focusY + step, 0, 1) * 100) / 100; break;
      default: handled = false;
    }
    if (handled) {
      event.preventDefault();
      applyState({ pickerSync: 'preserve', skipPickerReposition: true });
    }
  });

  el.focusCenterBtn.addEventListener('click', () => {
    const grad = activeGradient();
    if (!grad || !grad.enabled) return;
    grad.focusX = 0.5;
    grad.focusY = 0.5;
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.svPlane.addEventListener('pointerdown', (event) => {
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    svDragging = true;
    el.svPlane.focus({ preventScroll: true });
    try {
      el.svPlane.setPointerCapture(event.pointerId);
    } catch (error) {
      /* 部分浏览器在合成事件下不支持捕获，忽略即可。 */
    }
    updatePickerFromPointer(event);
  });

  el.svPlane.addEventListener('pointermove', (event) => {
    if (!svDragging) return;
    updatePickerFromPointer(event);
  });

  const endSvDrag = (event) => {
    if (!svDragging) return;
    svDragging = false;
    try {
      el.svPlane.releasePointerCapture(event.pointerId);
    } catch (error) {
      /* 已释放时忽略。 */
    }
  };
  el.svPlane.addEventListener('pointerup', endSvDrag);
  el.svPlane.addEventListener('pointercancel', endSvDrag);
  el.svPlane.addEventListener('lostpointercapture', () => { svDragging = false; });

  el.svPlane.addEventListener('keydown', (event) => {
    const step = event.shiftKey ? 0.1 : 0.02;
    let handled = true;
    switch (event.key) {
      case 'ArrowLeft': pickerHsv.s = clamp(pickerHsv.s - step, 0, 1); break;
      case 'ArrowRight': pickerHsv.s = clamp(pickerHsv.s + step, 0, 1); break;
      case 'ArrowUp': pickerHsv.v = clamp(pickerHsv.v + step, 0, 1); break;
      case 'ArrowDown': pickerHsv.v = clamp(pickerHsv.v - step, 0, 1); break;
      default: handled = false;
    }
    if (handled) {
      event.preventDefault();
      commitPickerHsv();
    }
  });

  el.hueRange.addEventListener('input', () => {
    pickerHsv.h = Number(el.hueRange.value) % 360;
    commitPickerHsv();
  });

  el.hexInput.addEventListener('focus', () => {
    el.hexInput.select();
  });

  el.hexInput.addEventListener('input', () => {
    if (!pickerLayer) return;
    const cleaned = el.hexInput.value.trim().replace(/^#/, '');
    if (!/^[0-9a-fA-F]{6}$/.test(cleaned)) return;
    const hex = `#${cleaned.toUpperCase()}`;
    pickerHsv = rgbStringToHsv(hex);
    setPickerColorValue(hex);
    applyState({ pickerSync: 'preserve', syncHexInput: false, skipPickerReposition: true });
  });

  el.hexInput.addEventListener('blur', () => {
    if (pickerOpen && pickerLayer) syncPickerFromLayer();
  });

  el.hexInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      el.hexInput.blur();
    }
  });

  el.quickSwatches.addEventListener('click', (event) => {
    const button = event.target.closest('.quick-swatch');
    if (!button || !pickerLayer) return;
    const hex = normalizeHex(button.dataset.hex);
    if (!hex) return;
    pickerHsv = rgbStringToHsv(hex);
    setPickerColorValue(hex);
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.copyHexBtn.addEventListener('click', async () => {
    if (!pickerLayer) return;
    const value = pickerColorValue();
    const copied = await copyText(value);
    showToast(copied ? `已复制 ${value}` : '复制失败，请手动选择色值', copied ? 'success' : 'error');
  });

  if (el.pickerHistoryBtn && historyMenu) {
    el.pickerHistoryBtn.addEventListener('click', () => {
      if (!pickerLayer) return;
      historyMenu.openFor(el.pickerHistoryBtn, {
        align: 'end',
        onSelect: (hex) => {
          if (!pickerLayer) return;
          const normalized = normalizeHex(hex);
          if (!normalized) return;
          pickerHsv = rgbStringToHsv(normalized);
          setPickerColorValue(normalized);
          applyState({ pickerSync: 'preserve', skipPickerReposition: true });
        },
      });
    });
  }

  if ('EyeDropper' in window) {
    el.eyedropperBtn.hidden = false;
    el.eyedropperBtn.addEventListener('click', async () => {
      if (!pickerLayer) return;
      try {
        const result = await new window.EyeDropper().open();
        const hex = normalizeHex(result && result.sRGBHex);
        if (!hex) return;
        pickerHsv = rgbStringToHsv(hex);
        setPickerColorValue(hex);
        applyState({ pickerSync: 'preserve', skipPickerReposition: true });
      } catch (error) {
        if (!error || error.name !== 'AbortError') console.warn('屏幕取色失败：', error);
      }
    });
  }

  // 点击浮层外部关闭；图层行自身由 click 处理器切换/替换，不在这里拦截。
  document.addEventListener('pointerdown', (event) => {
    if (!pickerOpen) return;
    const target = event.target;
    if (!(target instanceof Element)) return;
    if (el.picker.contains(target) || target.closest('.layer-row')) return;
    if (el.colorHistoryMenu && el.colorHistoryMenu.contains(target)) return;
    closePicker();
  }, true);

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && pickerOpen) {
      event.preventDefault();
      closePicker({ restoreFocus: true });
    }
  });

  window.addEventListener('resize', scheduleViewportUpdate);
  window.addEventListener('scroll', scheduleViewportUpdate, true);
}

/* --------------------------------------------------------------------------
   配色操作：预设、随机灵感、重置
   -------------------------------------------------------------------------- */
function applyPreset(presetId) {
  const preset = presets.find((item) => item.id === presetId);
  if (!preset) return;
  Object.assign(state, preset.colors);
  state.gradients = cloneGradients(preset.gradients, preset.colors);
  for (const key of LAYER_KEYS) state.gradients[key].enabled = false;
  state.preset = preset.id;
  applyState({ pickerSync: 'derive' });
}

function randomInt(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

function makeInspiredPalette() {
  const hue = randomInt(0, 359);
  const background = '#06080C';
  const offsets = [42, 150, 180, 205];
  const offset = offsets[randomInt(0, offsets.length - 1)];
  const lightMode = Math.random() < 0.24;

  if (lightMode) {
    const base = hslToHex(hue, 32 + Math.random() * 36, 88 + Math.random() * 5);
    const center = hslToHex(hue + 16, 28 + Math.random() * 34, 82 + Math.random() * 6);
    const ring = hslToHex(hue + offset, 58 + Math.random() * 24, 36 + Math.random() * 9);
    const line = hslToHex(hue + offset + 28, 55 + Math.random() * 26, 43 + Math.random() * 8);
    const dot = hslToHex(hue + offset + 64, 58 + Math.random() * 24, 40 + Math.random() * 8);
    return { background, base, ring, line, dot, center };
  }

  const saturation = 48 + Math.random() * 34;
  const baseLight = 13 + Math.random() * 8;
  const base = hslToHex(hue, saturation, baseLight);
  const center = hslToHex(hue + 14, saturation - 6, Math.max(9, baseLight - 3));
  const ring = Math.random() < 0.7
    ? hslToHex(hue, 10 + Math.random() * 16, 95 + Math.random() * 4)
    : '#FFFFFF';
  const line = hslToHex(hue + offset, 70 + Math.random() * 24, 61 + Math.random() * 7);
  const dot = hslToHex(hue + offset + 58, 72 + Math.random() * 20, 61 + Math.random() * 6);
  return { background, base, ring, line, dot, center };
}

function shufflePalette() {
  Object.assign(state, makeInspiredPalette());
  for (const key of LAYER_KEYS) {
    const grad = state.gradients[key];
    grad.color2 = grad.enabled ? suggestGradientPair(state[key], key) : state[key];
  }
  applyState({ pickerSync: 'derive' });
  showToast('已生成一组新的协调配色');
}

function resetToDefault() {
  closePicker();
  state = createDefaultState();
  applyState({ persist: true });
  resetView();
  showToast('已恢复初始预设与清晰效果');
}

/* --------------------------------------------------------------------------
   导出 PNG
   -------------------------------------------------------------------------- */
async function exportPng() {
  if (exporting) return;
  exporting = true;

  const labels = el.exportLabels.map((label) => label.textContent);
  el.exportBtns.forEach((button) => {
    button.disabled = true;
    button.classList.add('is-loading');
    button.setAttribute('aria-busy', 'true');
  });
  el.exportLabels.forEach((label) => { label.textContent = '正在渲染…'; });

  try {
    const exportPreset = presets.find((item) => item.id === state.preset);
    const presetName = exportPreset ? exportPreset.name : '自定义配色';
    const payload = { ...avatarConfig(), size: state.size };
    const outputSize = payload.nestWhite ? payload.nestSize : payload.size;
    const filename = `环刻_群头像打底_${presetName}_${outputSize}${payload.nestWhite ? '_纯白底' : ''}.png`;
    const response = await fetch('/api/render', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'image/png' },
      body: JSON.stringify(payload),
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

    showToast(`已导出 ${filename}`);
  } catch (error) {
    console.error('导出失败：', error);
    const message = error instanceof TypeError
      ? '无法连接渲染服务，请确认 Flask 服务正在运行'
      : (error && error.message ? error.message : '未知错误');
    showToast(`导出失败：${message}`, 'error');
  } finally {
    exporting = false;
    el.exportBtns.forEach((button) => {
      button.disabled = false;
      button.classList.remove('is-loading');
      button.removeAttribute('aria-busy');
    });
    el.exportLabels.forEach((label, index) => {
      label.textContent = labels[index] || '导出 PNG';
    });
  }
}

/* --------------------------------------------------------------------------
   配置导入 / 导出：把全部头像参数写成 JSON，下次导入即可复刻一模一样的头像
   -------------------------------------------------------------------------- */
const CONFIG_FORMAT = 'huan-ke-avatar-config';
const CONFIG_VERSION = 1;
const CONFIG_KEYS = new Set([
  ...LAYER_KEYS,
  'transparent', 'showRing', 'showLine', 'showDot', 'swapOrnaments', 'nestWhite',
  'dotCount', 'blur', 'blurStart', 'ringWidth', 'ringGap', 'ornamentGap', 'centerGlass',
  'gradients', 'size', 'nestSize', 'preset',
]);
const GRADIENT_FIELDS = ['enabled', 'color2', 'pattern', 'angle', 'focusX', 'focusY'];

function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function buildConfigExport() {
  const preset = presets.find((item) => item.id === state.preset);
  return {
    format: CONFIG_FORMAT,
    version: CONFIG_VERSION,
    exportedAt: new Date().toISOString(),
    presetName: preset ? preset.name : '自定义配色',
    config: {
      ...avatarConfig(),
      size: state.size,
      // 原样保存：null 表示自动跟随头像尺寸的 2 倍，便于导入后继续联动。
      nestSize: state.nestSize,
      preset: state.preset,
    },
  };
}

function exportConfigFile() {
  try {
    const payload = buildConfigExport();
    const preset = presets.find((item) => item.id === state.preset);
    const presetName = preset ? preset.name : '自定义配色';
    const totalSize = state.nestWhite ? resolvedNestSize() : state.size;
    const filename = `环刻_头像配置_${presetName}_${totalSize}px.json`;
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json;charset=utf-8' });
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
    showToast(`已导出配置文件 ${filename}`);
  } catch (error) {
    console.error('导出配置失败：', error);
    showToast('导出配置失败，请重试', 'error');
  }
}

function extractImportedConfig(raw) {
  if (!isPlainObject(raw)) throw new Error('配置文件根节点必须是 JSON 对象');
  if ('config' in raw) {
    if (!isPlainObject(raw.config)) throw new Error('配置文件中的 config 字段必须是对象');
    return raw.config;
  }
  return raw;
}

function validateImportedConfig(cfg) {
  const unknown = Object.keys(cfg).filter((key) => !CONFIG_KEYS.has(key));
  if (unknown.length) throw new Error(`包含无法识别的配置项：${unknown.join('、')}`);
  const meaningful = Object.keys(cfg).filter((key) => key !== 'preset');
  if (!meaningful.length) throw new Error('配置文件中没有可用的头像参数');
  if ('preset' in cfg && cfg.preset !== null && typeof cfg.preset !== 'string') {
    throw new Error('preset 必须是字符串');
  }

  for (const key of LAYER_KEYS) {
    if (key in cfg && !normalizeHex(cfg[key])) {
      throw new Error(`${key} 不是有效的颜色值（示例 #05132E）`);
    }
  }
  for (const key of ['transparent', 'showRing', 'showLine', 'showDot', 'swapOrnaments', 'nestWhite']) {
    if (key in cfg && typeof cfg[key] !== 'boolean') throw new Error(`${key} 必须是布尔值`);
  }

  if ('size' in cfg) {
    if (!Number.isInteger(cfg.size)) throw new Error('size 必须是整数');
    if (!isValidAvatarSize(cfg.size)) throw new Error(`size 需在 ${limits.sizeMin}–${limits.sizeMax} 之间`);
  }
  const finalSize = 'size' in cfg ? cfg.size : defaults.size;
  const maxNest = limits.nestSizeMax ?? 4096;
  if ('nestSize' in cfg && cfg.nestSize !== null) {
    if (!Number.isInteger(cfg.nestSize)) throw new Error('nestSize 必须是整数或 null');
    if (cfg.nestSize < finalSize) throw new Error(`nestSize 不能小于输出尺寸 size（当前 size=${finalSize}）`);
    if (cfg.nestSize > maxNest) throw new Error(`nestSize 需在 ${finalSize}–${maxNest} 之间`);
  }

  if ('dotCount' in cfg) {
    if (!Number.isInteger(cfg.dotCount)) throw new Error('dotCount 必须是整数');
    if (cfg.dotCount < limits.dotCountMin || cfg.dotCount > limits.dotCountMax) {
      throw new Error(`dotCount 需在 ${limits.dotCountMin}–${limits.dotCountMax} 之间`);
    }
  }

  const numberRanges = [
    ['blur', limits.blurMin, limits.blurMax],
    ['blurStart', limits.blurStartMin, limits.blurStartMax],
    ['ringWidth', limits.ringWidthMin, limits.ringWidthMax],
    ['ringGap', limits.ringGapMin, limits.ringGapMax],
    ['centerGlass', limits.centerGlassMin ?? 0, limits.centerGlassMax ?? 32],
  ];
  for (const [key, lower, upper] of numberRanges) {
    if (!(key in cfg)) continue;
    const value = cfg[key];
    if (typeof value !== 'number' || !Number.isFinite(value)) throw new Error(`${key} 必须是数字`);
    if (value < lower || value > upper) throw new Error(`${key} 需在 ${lower}–${upper} 之间`);
  }
  const ringWidth = 'ringWidth' in cfg ? cfg.ringWidth : defaults.ringWidth;
  const ringGap = 'ringGap' in cfg ? cfg.ringGap : defaults.ringGap;
  if (ringWidth + ringGap > limits.ringBand + 1e-9) {
    throw new Error(`ringWidth 与 ringGap 之和不能超过 ${limits.ringBand}`);
  }
  if ('ornamentGap' in cfg && cfg.ornamentGap !== null) {
    const gap = cfg.ornamentGap;
    if (typeof gap !== 'number' || !Number.isFinite(gap)) throw new Error('ornamentGap 必须是数字或 null');
    if (gap < limits.ornamentGapMin || gap > limits.ornamentGapMax) {
      throw new Error(`ornamentGap 需在 ${limits.ornamentGapMin}–${limits.ornamentGapMax} 之间`);
    }
  }

  if ('gradients' in cfg) {
    if (!isPlainObject(cfg.gradients)) throw new Error('gradients 必须是按图层名组织的对象');
    for (const [layer, entry] of Object.entries(cfg.gradients)) {
      if (!LAYER_KEYS.includes(layer)) throw new Error(`gradients 包含未知图层：${layer}`);
      if (!isPlainObject(entry)) throw new Error(`gradients.${layer} 必须是对象`);
      for (const field of Object.keys(entry)) {
        if (!GRADIENT_FIELDS.includes(field)) throw new Error(`gradients.${layer} 包含未知配置项：${field}`);
      }
      if ('enabled' in entry && typeof entry.enabled !== 'boolean') {
        throw new Error(`gradients.${layer}.enabled 必须是布尔值`);
      }
      if ('color2' in entry && !normalizeHex(entry.color2)) {
        throw new Error(`gradients.${layer}.color2 不是有效的颜色值`);
      }
      if ('pattern' in entry) {
        const pattern = entry.pattern === 'stripes' ? 'rays' : entry.pattern;
        if (!GRADIENT_PATTERN_IDS.includes(pattern)) {
          throw new Error(`gradients.${layer}.pattern 需为 ${GRADIENT_PATTERN_IDS.join(' / ')} 之一`);
        }
      }
      if ('angle' in entry) {
        if (typeof entry.angle !== 'number' || !Number.isFinite(entry.angle)) {
          throw new Error(`gradients.${layer}.angle 必须是数字`);
        }
        if (entry.angle < limits.gradientAngleMin || entry.angle > limits.gradientAngleMax) {
          throw new Error(`gradients.${layer}.angle 需在 ${limits.gradientAngleMin}–${limits.gradientAngleMax} 之间`);
        }
      }
      for (const field of ['focusX', 'focusY']) {
        if (!(field in entry)) continue;
        const value = entry[field];
        if (typeof value !== 'number' || !Number.isFinite(value)) {
          throw new Error(`gradients.${layer}.${field} 必须是数字`);
        }
        if (value < limits.gradientFocusMin || value > limits.gradientFocusMax) {
          throw new Error(`gradients.${layer}.${field} 需在 ${limits.gradientFocusMin}–${limits.gradientFocusMax} 之间`);
        }
      }
    }
  }
}

async function handleImportConfigFile(event) {
  const input = event.target;
  const file = input.files && input.files[0];
  input.value = '';
  if (!file) return;

  try {
    if (file.size > 512 * 1024) throw new Error('配置文件过大（上限 512 KB）');
    const text = await file.text();
    let raw;
    try {
      raw = JSON.parse(text);
    } catch (error) {
      throw new Error('文件不是合法的 JSON');
    }
    const config = extractImportedConfig(raw);
    validateImportedConfig(config);

    const uiBlur = state.uiBlur;
    closePicker();
    const next = sanitizeState(config);
    next.uiBlur = uiBlur;
    next.preset = detectPreset(next);
    state = next;
    applyState({ pickerSync: 'derive' });
    resetView();

    const totalSize = state.nestWhite ? resolvedNestSize() : state.size;
    showToast(`已导入配置：输出 ${totalSize} px${state.nestWhite ? ' · 含嵌套纯白背景' : ''}`);
  } catch (error) {
    console.warn('导入配置失败：', error);
    const message = error && error.message ? error.message : '未知错误';
    showToast(`导入配置失败：${message}`, 'error');
  }
}

/* --------------------------------------------------------------------------
   通用交互：复制、Toast、快捷键
   -------------------------------------------------------------------------- */
async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (error) {
    /* 继续走降级复制。 */
  }

  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.position = 'fixed';
  area.style.top = '-1000px';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.select();
  let copied = false;
  try {
    copied = document.execCommand('copy');
  } catch (error) {
    copied = false;
  }
  area.remove();
  return copied;
}

function showToast(message, type = 'success') {
  while (el.toastRegion.children.length >= 3) {
    el.toastRegion.firstElementChild.remove();
  }

  const toast = document.createElement('div');
  toast.className = `toast${type === 'error' ? ' toast--error' : ''}`;
  toast.setAttribute('role', 'status');

  const dot = document.createElement('span');
  dot.className = 'toast__dot';
  dot.setAttribute('aria-hidden', 'true');
  dot.innerHTML = `<svg viewBox="0 0 24 24"><use href="#icon-${type === 'error' ? 'close' : 'check'}"></use></svg>`;

  const text = document.createElement('span');
  text.textContent = message;

  toast.append(dot, text);
  el.toastRegion.appendChild(toast);
  window.requestAnimationFrame(() => toast.classList.add('is-visible'));

  const lifespan = type === 'error' ? 5400 : 3200;
  window.setTimeout(() => {
    toast.classList.remove('is-visible');
    window.setTimeout(() => toast.remove(), 340);
  }, lifespan);
}

/* --------------------------------------------------------------------------
   其余控件事件
   -------------------------------------------------------------------------- */
function bindEvents() {
  bindPickerEvents();
  bindPreviewEvents();

  el.transparentToggle.addEventListener('click', () => {
    state.transparent = !state.transparent;
    applyState();
  });

  el.ringToggle.addEventListener('click', () => {
    state.showRing = !state.showRing;
    applyState();
  });

  el.ringGapRange.addEventListener('input', () => {
    const maxGap = Math.max(limits.ringGapMin, limits.ringBand - state.ringWidth);
    state.ringGap = Math.round(clamp(Number(el.ringGapRange.value), limits.ringGapMin, maxGap));
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.ringWidthRange.addEventListener('input', () => {
    const maxWidth = Math.max(limits.ringWidthMin, limits.ringBand - state.ringGap);
    state.ringWidth = Math.round(clamp(Number(el.ringWidthRange.value), limits.ringWidthMin, maxWidth));
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.lineToggle.addEventListener('click', () => {
    state.showLine = !state.showLine;
    applyState();
  });

  el.dotToggle.addEventListener('click', () => {
    state.showDot = !state.showDot;
    applyState();
  });

  el.swapOrnamentsBtn.addEventListener('click', () => {
    if (!(state.showLine && state.showDot)) return;
    state.swapOrnaments = !state.swapOrnaments;
    applyState();
  });

  if (el.ornamentGapRange) {
    el.ornamentGapRange.addEventListener('input', () => {
      const maxGap = ornamentGapMax();
      const value = Math.round(clamp(
        Number(el.ornamentGapRange.value),
        limits.ornamentGapMin,
        maxGap,
      ) * 2) / 2;
      state.ornamentGap = value;
      applyState({ pickerSync: 'preserve', skipPickerReposition: true });
    });
  }

  el.dotDensityRange.addEventListener('input', () => {
    state.dotCount = Math.round(clamp(
      Number(el.dotDensityRange.value),
      limits.dotCountMin,
      limits.dotCountMax,
    ));
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.avatarBlurRange.addEventListener('input', () => {
    state.blur = Number(el.avatarBlurRange.value);
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.blurStartRange.addEventListener('input', () => {
    state.blurStart = Math.round(clamp(
      Number(el.blurStartRange.value),
      limits.blurStartMin,
      limits.blurStartMax,
    ));
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.glassBlurRange.addEventListener('input', () => {
    state.uiBlur = Number(el.glassBlurRange.value);
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.centerGlassRange.addEventListener('input', () => {
    state.centerGlass = Math.round(clamp(
      Number(el.centerGlassRange.value),
      limits.centerGlassMin ?? 0,
      limits.centerGlassMax ?? 32,
    ));
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.presetGrid.addEventListener('click', (event) => {
    const card = event.target.closest('.preset-card');
    if (!card) return;
    applyPreset(card.dataset.preset);
  });

  el.shuffleBtn.addEventListener('click', shufflePalette);

  el.sizeOptions.addEventListener('click', (event) => {
    const button = event.target.closest('.size-option');
    if (!button) return;
    const size = Number(button.dataset.size);
    if (!EXPORT_SIZES.includes(size)) return;
    state.size = size;
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.customSizeInput.addEventListener('input', () => {
    const text = el.customSizeInput.value.trim();
    const value = Number(text);
    const valid = /^\d+$/.test(text) && isValidAvatarSize(value);
    if (!valid) {
      const showInvalid = text !== '';
      el.customSizeRow.classList.toggle('is-invalid', showInvalid);
      if (showInvalid) el.customSizeInput.setAttribute('aria-invalid', 'true');
      else el.customSizeInput.removeAttribute('aria-invalid');
      el.customSizeHint.textContent = showInvalid
        ? `需为 ${limits.sizeMin}–${limits.sizeMax} 整数`
        : `${limits.sizeMin}–${limits.sizeMax} 整数`;
      return;
    }
    el.customSizeRow.classList.remove('is-invalid');
    el.customSizeInput.removeAttribute('aria-invalid');
    el.customSizeHint.textContent = `${limits.sizeMin}–${limits.sizeMax} 整数`;
    if (value !== state.size) {
      state.size = value;
      applyState({ pickerSync: 'preserve', skipPickerReposition: true, syncSizeInput: false });
    }
  });

  el.customSizeInput.addEventListener('blur', () => {
    el.customSizeRow.classList.remove('is-invalid');
    el.customSizeInput.removeAttribute('aria-invalid');
    el.customSizeHint.textContent = `${limits.sizeMin}–${limits.sizeMax} 整数`;
    el.customSizeInput.value = String(state.size);
  });

  el.customSizeInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      el.customSizeInput.blur();
    }
  });

  el.nestWhiteToggle.addEventListener('click', () => {
    state.nestWhite = !state.nestWhite;
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.nestSizeInput.addEventListener('input', () => {
    const text = el.nestSizeInput.value.trim();
    const value = Number(text);
    const maxNest = limits.nestSizeMax ?? 4096;
    const valid = /^\d+$/.test(text) && Number.isInteger(value) && value >= state.size && value <= maxNest;
    if (!valid) {
      const showInvalid = text !== '';
      el.nestSizeRow.classList.toggle('is-invalid', showInvalid);
      if (showInvalid) el.nestSizeInput.setAttribute('aria-invalid', 'true');
      else el.nestSizeInput.removeAttribute('aria-invalid');
      return;
    }
    el.nestSizeRow.classList.remove('is-invalid');
    el.nestSizeInput.removeAttribute('aria-invalid');
    if (state.nestSize !== value) {
      state.nestSize = value;
      applyState({ pickerSync: 'preserve', skipPickerReposition: true, syncNestInput: false });
    }
  });

  el.nestSizeInput.addEventListener('blur', () => {
    el.nestSizeRow.classList.remove('is-invalid');
    el.nestSizeInput.removeAttribute('aria-invalid');
    el.nestSizeInput.value = String(resolvedNestSize());
  });

  el.nestSizeInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      el.nestSizeInput.blur();
    }
  });

  el.nestSizeAutoBtn.addEventListener('click', () => {
    if (!state.nestWhite) return;
    state.nestSize = null;
    applyState({ pickerSync: 'preserve', skipPickerReposition: true });
  });

  el.exportConfigBtn.addEventListener('click', exportConfigFile);
  el.importConfigBtn.addEventListener('click', () => el.importConfigInput.click());
  el.importConfigInput.addEventListener('change', handleImportConfigFile);

  el.resetBtn.addEventListener('click', resetToDefault);

  el.exportBtns.forEach((button) => {
    button.addEventListener('click', exportPng);
  });

  document.addEventListener('keydown', (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
      if (el.colorModal && !el.colorModal.hidden) return;
      if (el.nestModal && !el.nestModal.hidden) return;
      event.preventDefault();
      exportPng();
    }
  });
}

/* --------------------------------------------------------------------------
   初始化
   -------------------------------------------------------------------------- */
function init() {
  el.avatarBlurRange.max = String(limits.avatarBlurUiMax);
  el.glassBlurRange.max = String(limits.glassBlurMax);
  el.centerGlassRange.max = String(limits.centerGlassMax ?? 32);
  el.customSizeInput.min = String(limits.sizeMin);
  el.customSizeInput.max = String(limits.sizeMax);
  el.customSizeInput.placeholder = `${limits.sizeMin}–${limits.sizeMax}`;
  el.nestSizeInput.max = String(limits.nestSizeMax ?? 4096);

  renderLayerList();
  renderPresetGrid();
  renderSizeOptions();
  renderQuickSwatches();
  renderPatternOptions();
  initScrollbars();
  historyMenu = initColorHistoryMenu({ copyText, showToast });
  bindEvents();
  initImageEyedropper({
    copyText,
    showToast,
    historyMenu,
    onOpen: () => closePicker(),
  });
  initNestedImageTool({
    showToast,
    onOpen: () => closePicker(),
  });

  applyState({ persist: false });
  resetView();
  drawPreviewNow();
  scheduleScrollbars();
}

init();