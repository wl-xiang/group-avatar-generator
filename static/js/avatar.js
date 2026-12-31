/* Canvas 实时预览：几何比例与 avatar_core.py 保持一致。
   服务端导出使用解析覆盖率算法；这里用 Canvas 路径做同构预览，足够顺滑且与导出结果一致。 */

const TAU = Math.PI * 2;

let scratchCanvas = null;
let blurLayerCanvas = null;
let centerGlassCanvas = null;
let proceduralCanvas = null;
const PROCEDURAL_PATTERNS = new Set(['rays', 'ripple', 'river', 'tornado', 'clouds']);
const PROCEDURAL_MAX_EDGE = 384;

function hexToRgbLocal(value) {
  const hex = String(value || '#000000').replace('#', '');
  return [
    parseInt(hex.slice(0, 2), 16) || 0,
    parseInt(hex.slice(2, 4), 16) || 0,
    parseInt(hex.slice(4, 6), 16) || 0,
  ];
}

function rgbCss(rgb) {
  return `rgb(${Math.round(rgb[0])}, ${Math.round(rgb[1])}, ${Math.round(rgb[2])})`;
}

function clamp01(value, fallback = 0.5) {
  const n = Number(value);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(0, Math.min(1, n));
}

function fillCircle(ctx, cx, cy, radius, paint) {
  ctx.fillStyle = paint;
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, TAU);
  ctx.fill();
}

function strokeRing(ctx, cx, cy, radius, width, paint) {
  ctx.strokeStyle = paint;
  ctx.lineWidth = width;
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, TAU);
  ctx.stroke();
}

function clampNumber(value, min, max, fallback) {
  const n = Number(value);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(min, Math.min(max, n));
}

/** 与 avatar_core.ring_radii 保持一致：in = R_GOLD_IN + ringGap，out = in + ringWidth。 */
function getRingGeometry(config, geometry) {
  const band = Number(geometry.RADIAL_BAND ?? 42);
  const minWidth = Number(geometry.RING_WIDTH_MIN ?? geometry.ORNAMENT_THICKNESS ?? 4);
  const defaultWidth = Number(geometry.RING_WIDTH_DEFAULT ?? 22);
  const defaultGap = Number(geometry.RING_GAP_DEFAULT ?? 16);
  const gap = clampNumber(config.ringGap, Number(geometry.RING_GAP_MIN ?? 0), Math.max(0, band - minWidth), defaultGap);
  const width = clampNumber(config.ringWidth, minWidth, Math.max(minWidth, band - gap), defaultWidth);
  const inner = geometry.R_GOLD_IN + gap;
  return { show: config.showRing !== false, gap, width, inner, outer: inner + width };
}

/** 与 avatar_core.ornament_slots 保持一致：粗环隐藏时内圈装饰整体向外延展到粗环外沿。
 *  显式 ornamentGap 存在时，最外侧装饰中心线 = R_GOLD_IN + ornamentGap，内外仍隔一个节距。 */
function getOrnamentSlots(config, geometry) {
  const visible = [];
  if (config.showLine !== false) visible.push('line');
  if (config.showDot === true) visible.push('dot');
  if (config.swapOrnaments === true) visible.reverse();

  const ring = getRingGeometry(config, geometry);
  const pitch = geometry.ORNAMENT_PITCH ?? (geometry.ORNAMENT_THICKNESS + geometry.ORNAMENT_GAP);
  let outerMid = geometry.ORNAMENT_OUTER_MID;
  let innerMid = geometry.ORNAMENT_INNER_MID;
  const explicitGap = config.ornamentGap;
  if (typeof explicitGap === 'number' && Number.isFinite(explicitGap)) {
    outerMid = geometry.R_GOLD_IN + explicitGap;
    innerMid = outerMid - pitch;
  } else if (!ring.show) {
    const half = Math.max(geometry.ORNAMENT_THICKNESS, geometry.DOT_DIAMETER) / 2;
    outerMid = Math.max(geometry.ORNAMENT_OUTER_MID, ring.outer - half);
    innerMid = outerMid - pitch;
  }

  const slots = { line: null, dot: null };
  visible.forEach((key, index) => {
    slots[key] = index === 0 ? outerMid : innerMid;
  });
  return slots;
}

/** 与 avatar_core._gradient_scalar 的新增花纹（水波纹 / 河流 / 龙卷风 / 云雾）同数学定义。 */
function proceduralGradientT(pattern, angle, fx, fy, u, v, geometry) {
  const dx = u - fx;
  const dy = v - fy;
  if (pattern === 'rays') {
    const dist = Math.hypot(dx, dy);
    // 与后端一致：主色光束沿方向角向外辐射（0° 向上、90° 向右）。
    const theta = Math.atan2(dy, dx) - angle + Math.PI / 2;
    const rays = geometry.RAY_COUNT ?? 12;
    const phase = rays * theta / TAU;
    const frac = phase - Math.floor(phase);
    const t = frac <= 0.5 ? frac * 2 : (1 - frac) * 2;
    return dist > 1e-9 ? t : 0;
  }
  if (pattern === 'ripple') {
    const dist = Math.hypot(dx, dy);
    const period = geometry.RIPPLE_PERIOD ?? 0.16;
    return 0.5 - 0.5 * Math.cos(TAU * dist / period);
  }
  if (pattern === 'river') {
    const vx = Math.sin(angle);
    const vy = -Math.cos(angle);
    const s = dx * vx + dy * vy;
    const q = dx * -vy + dy * vx;
    const meander = 0.11 * Math.sin(TAU * s / 0.72)
      + 0.04 * Math.sin(TAU * s / 0.31 + 1.3);
    const width = Math.min(1, Math.abs(q - meander) / (geometry.RIVER_WIDTH ?? 0.24));
    return width * width * (3 - 2 * width);
  }
  if (pattern === 'tornado') {
    const dist = Math.hypot(dx, dy);
    const theta = Math.atan2(dy, dx) + angle;
    const arms = geometry.TORNADO_ARMS ?? 3;
    const pitch = geometry.TORNADO_PITCH ?? 0.18;
    const phase = arms * theta / TAU + dist / pitch;
    return 0.5 - 0.5 * Math.cos(TAU * phase);
  }
  if (pattern === 'clouds') {
    const w1 = Math.sin(TAU * (1.4 * dx + 0.8 * dy) + 1.0);
    const w2 = Math.sin(TAU * (-0.9 * dx + 1.7 * dy) + 2.3);
    const w3 = Math.cos(TAU * (2.3 * dx + 0.4 * dy) - 0.7);
    const n = (w1 + w2 + 0.6 * w3) / 2.6;
    return Math.max(0, Math.min(1, 0.5 + 0.65 * n));
  }
  return 0;
}

function getProceduralCanvas() {
  if (typeof document === 'undefined') return null;
  if (!proceduralCanvas) proceduralCanvas = document.createElement('canvas');
  return proceduralCanvas;
}

/** 新花纹无法由 CanvasGradient 表达，按目标画布大小生成位图再作为 CanvasPattern 填充；
 *  图像坐标与后端归一化坐标 [0, 1] × [0, 1] 完全对齐，边缘处按同一公式自然延伸。 */
function createProceduralPattern(ctx, pattern, grad, geometry, a, b, left, top, modelSize, angle, fx, fy) {
  if (typeof ctx.createPattern !== 'function' || typeof DOMMatrix === 'undefined') return null;
  const targetW = ctx.canvas.width;
  const targetH = ctx.canvas.height;
  if (!targetW || !targetH) return null;
  const canvas = getProceduralCanvas();
  if (!canvas) return null;

  const resScale = Math.min(1, PROCEDURAL_MAX_EDGE / Math.max(targetW, targetH));
  const bw = Math.max(1, Math.round(targetW * resScale));
  const bh = Math.max(1, Math.round(targetH * resScale));
  canvas.width = bw;
  canvas.height = bh;
  const pctx = canvas.getContext('2d');
  if (!pctx) return null;
  const image = pctx.createImageData(bw, bh);
  const data = image.data;
  const invRes = 1 / resScale;
  const us = new Float64Array(bw);
  for (let x = 0; x < bw; x += 1) {
    us[x] = ((x + 0.5) * invRes - left) / modelSize;
  }
  for (let y = 0; y < bh; y += 1) {
    const v = ((y + 0.5) * invRes - top) / modelSize;
    let ptr = y * bw * 4;
    for (let x = 0; x < bw; x += 1) {
      const t = proceduralGradientT(pattern, angle, fx, fy, us[x], v, geometry);
      data[ptr] = a[0] + (b[0] - a[0]) * t;
      data[ptr + 1] = a[1] + (b[1] - a[1]) * t;
      data[ptr + 2] = a[2] + (b[2] - a[2]) * t;
      data[ptr + 3] = 255;
      ptr += 4;
    }
  }
  pctx.putImageData(image, 0, 0);

  const patternObj = ctx.createPattern(canvas, 'no-repeat');
  if (!patternObj) return null;
  if (typeof patternObj.setTransform === 'function') {
    patternObj.setTransform(new DOMMatrix([
      targetW / bw, 0, 0,
      targetH / bh, 0, 0,
    ]));
    return patternObj;
  }
  return null;
}

/**
 * 生成某个图层的填充/描边颜料：未开启渐变时返回十六进制颜色；
 * 开启后返回与 avatar_core._gradient_scalar 同定义的 CanvasGradient。
 * 坐标系使用整个 1024 基准画布归一化到 [0, 1]，(ox, oy) 是模型中心在目标画布上的位置。
 */
function getLayerPaint(ctx, key, config, geometry, ox, oy, scale) {
  const primary = config[key];
  const grad = config.gradients && config.gradients[key];
  if (!grad || grad.enabled !== true) return primary;

  const a = hexToRgbLocal(primary);
  const b = hexToRgbLocal(grad.color2);
  const fx = clamp01(grad.focusX);
  const fy = clamp01(grad.focusY);
  const angle = (Number(grad.angle) || 0) * Math.PI / 180;
  const vx = Math.sin(angle);
  const vy = -Math.cos(angle);
  const pattern = grad.pattern || 'linear';

  const modelSize = geometry.SIZE * scale;
  const left = ox - modelSize / 2;
  const top = oy - modelSize / 2;
  const fxPx = left + fx * modelSize;
  const fyPx = top + fy * modelSize;
  const corners = [[0, 0], [1, 0], [0, 1], [1, 1]];

  if (PROCEDURAL_PATTERNS.has(pattern)) {
    const patternObj = createProceduralPattern(
      ctx, pattern, grad, geometry, a, b, left, top, modelSize, angle, fx, fy,
    );
    if (patternObj) return patternObj;
    // 极旧浏览器不支持 CanvasPattern.setTransform 时退回径向渐变，至少保留双色效果。
    const extent = Math.max(...corners.map(([cx, cy]) => Math.hypot(cx - fx, cy - fy)));
    const fallback = ctx.createRadialGradient(fxPx, fyPx, 0, fxPx, fyPx, Math.max(1e-6, extent) * modelSize);
    fallback.addColorStop(0, rgbCss(a));
    fallback.addColorStop(1, rgbCss(b));
    return fallback;
  }

  if (pattern === 'radial') {
    let extent = 0;
    for (const [cx, cy] of corners) {
      extent = Math.max(extent, Math.hypot(cx - fx, cy - fy));
    }
    const radius = Math.max(1e-6, extent) * modelSize;
    const gradient = ctx.createRadialGradient(fxPx, fyPx, 0, fxPx, fyPx, radius);
    gradient.addColorStop(0, rgbCss(a));
    gradient.addColorStop(1, rgbCss(b));
    return gradient;
  }

  if (pattern === 'conic') {
    if (typeof ctx.createConicGradient !== 'function') {
      const fallback = ctx.createLinearGradient(
        fxPx - modelSize / 2, fyPx - modelSize / 2,
        fxPx + modelSize / 2, fyPx + modelSize / 2,
      );
      fallback.addColorStop(0, rgbCss(b));
      fallback.addColorStop(0.5, rgbCss(a));
      fallback.addColorStop(1, rgbCss(b));
      return fallback;
    }
    // Canvas conic 角度从 +x 轴顺时针计算；本项目的方向角 0° 向上。
    const gradient = ctx.createConicGradient(angle + Math.PI / 2, fxPx, fyPx);
    gradient.addColorStop(0, rgbCss(b));
    gradient.addColorStop(0.5, rgbCss(a));
    gradient.addColorStop(1, rgbCss(b));
    return gradient;
  }

  // linear：以高亮位置为主色亮带，沿方向角向两侧渐隐为辅色。
  let extent = 0;
  for (const [cx, cy] of corners) {
    extent = Math.max(extent, Math.abs((cx - fx) * vx + (cy - fy) * vy));
  }
  const span = Math.max(1e-6, extent) * modelSize;
  const gradient = ctx.createLinearGradient(
    fxPx - vx * span, fyPx - vy * span,
    fxPx + vx * span, fyPx + vy * span,
  );
  gradient.addColorStop(0, rgbCss(b));
  gradient.addColorStop(0.5, rgbCss(a));
  gradient.addColorStop(1, rgbCss(b));
  return gradient;
}

function drawOrnaments(ctx, cx, cy, scale, config, geometry) {
  const slots = getOrnamentSlots(config, geometry);

  if (slots.line !== null) {
    const linePaint = getLayerPaint(ctx, 'line', config, geometry, cx, cy, scale);
    strokeRing(ctx, cx, cy, slots.line * scale, geometry.ORNAMENT_THICKNESS * scale, linePaint);
  }

  if (slots.dot !== null) {
    const dotPaint = getLayerPaint(ctx, 'dot', config, geometry, cx, cy, scale);
    const dotRadius = (geometry.DOT_DIAMETER / 2) * scale;
    const orbit = slots.dot * scale;
    const dotCount = Math.max(1, Math.round(Number(config.dotCount) || geometry.DOT_COUNT));
    for (let i = 0; i < dotCount; i += 1) {
      const angle = (i / dotCount) * TAU;
      fillCircle(ctx, cx + Math.cos(angle) * orbit, cy + Math.sin(angle) * orbit, dotRadius, dotPaint);
    }
  }
}

function getScratchCanvas(width, height) {
  if (typeof document === 'undefined') return null;
  if (!scratchCanvas) scratchCanvas = document.createElement('canvas');
  if (scratchCanvas.width !== width || scratchCanvas.height !== height) {
    scratchCanvas.width = width;
    scratchCanvas.height = height;
  }
  return scratchCanvas;
}

function getBlurLayerCanvas(width, height) {
  if (typeof document === 'undefined') return null;
  if (!blurLayerCanvas) blurLayerCanvas = document.createElement('canvas');
  if (blurLayerCanvas.width !== width || blurLayerCanvas.height !== height) {
    blurLayerCanvas.width = width;
    blurLayerCanvas.height = height;
  }
  return blurLayerCanvas;
}

function getCenterGlassCanvas(width, height) {
  if (typeof document === 'undefined') return null;
  if (!centerGlassCanvas) centerGlassCanvas = document.createElement('canvas');
  if (centerGlassCanvas.width !== width || centerGlassCanvas.height !== height) {
    centerGlassCanvas.width = width;
    centerGlassCanvas.height = height;
  }
  return centerGlassCanvas;
}

/**
 * 在 canvas 上绘制头像打底。
 * @param {HTMLCanvasElement} canvas 正方形画布（内部像素尺寸可任意）
 * @param {object} config 包含六个颜色、gradients、transparent、showRing、showLine、showDot、swapOrnaments、ringWidth、ringGap、dotCount、blur、blurStart
 * @param {object} geometry 来自后端 client_config.geometry
 */
export function drawAvatar(canvas, config, geometry) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const width = canvas.width;
  const height = canvas.height;
  const nestWhite = config.nestWhite === true;
  let scale = Math.min(width, height) / geometry.SIZE;
  if (nestWhite) {
    // 嵌套纯白背景：整张画布代表 nestSize × nestSize 的白底正方形，
    // 群头像按 size / nestSize 的比例缩小并居中绘制。
    const avatarSize = Math.max(1, Number(config.size) || geometry.SIZE);
    const nestSize = Math.max(avatarSize, Number(config.nestSize) || avatarSize * 2);
    scale = (Math.min(width, height) * avatarSize) / (nestSize * geometry.SIZE);
  }
  const cx = width / 2;
  const cy = height / 2;

  const rEdge = geometry.R_EDGE * scale;
  const ring = getRingGeometry(config, geometry);
  const rRingMid = ((ring.inner + ring.outer) / 2) * scale;
  const ringWidth = ring.width * scale;
  const rCenter = geometry.R_GOLD_IN * scale;
  const avatarSidePx = geometry.SIZE * scale;

  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.filter = 'none';
  ctx.clearRect(0, 0, width, height);

  if (nestWhite) {
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, 0, width, height);
  }

  const fillBackground = () => {
    if (config.transparent) return;
    ctx.fillStyle = getLayerPaint(ctx, 'background', config, geometry, cx, cy, scale);
    if (nestWhite) {
      // 头像自身的背景只铺满居中的群头像正方形，白底在四周保持纯白。
      ctx.fillRect(cx - avatarSidePx / 2, cy - avatarSidePx / 2, avatarSidePx, avatarSidePx);
    } else {
      ctx.fillRect(0, 0, width, height);
    }
  };

  const drawLayers = (target, ox, oy) => {
    fillCircle(target, ox, oy, rEdge, getLayerPaint(target, 'base', config, geometry, ox, oy, scale));
    drawCenterLayer(target, ox, oy);
    if (ring.show) {
      strokeRing(target, ox, oy, rRingMid, ringWidth, getLayerPaint(target, 'ring', config, geometry, ox, oy, scale));
    }
    drawOrnaments(target, ox, oy, scale, config, geometry);
  };

  // 中心圆底：开启毛玻璃时先把整张中心填充（含花纹/渐变）画到离屏画布，
  // 再以圆底轮廓裁切并叠加 blur，得到与后端一致的内部柔化、边界清晰效果。
  const drawCenterLayer = (target, ox, oy) => {
    const glassPx = Math.max(0, Number(config.centerGlass) || 0) * scale;
    const centerGrad = config.gradients && config.gradients.center;
    if (glassPx > 0.01 && centerGrad && centerGrad.enabled === true) {
      const w = target.canvas.width;
      const h = target.canvas.height;
      const layerCanvas = getCenterGlassCanvas(w, h);
      const layerCtx = layerCanvas ? layerCanvas.getContext('2d') : null;
      if (layerCtx) {
        layerCtx.save();
        layerCtx.setTransform(1, 0, 0, 1, 0, 0);
        layerCtx.globalAlpha = 1;
        layerCtx.filter = 'none';
        layerCtx.clearRect(0, 0, w, h);
        layerCtx.fillStyle = getLayerPaint(layerCtx, 'center', config, geometry, ox, oy, scale);
        layerCtx.fillRect(0, 0, w, h);
        layerCtx.restore();

        target.save();
        target.beginPath();
        target.arc(ox, oy, rCenter, 0, TAU);
        target.clip();
        target.filter = `blur(${glassPx.toFixed(3)}px)`;
        target.drawImage(layerCanvas, 0, 0);
        target.restore();
        return;
      }
    }
    fillCircle(target, ox, oy, rCenter, getLayerPaint(target, 'center', config, geometry, ox, oy, scale));
  };

  const blurPx = Math.max(0, Number(config.blur) || 0) * scale;

  if (blurPx > 0.01) {
    // 与后端 ``_layers_image`` 对齐：先在整张「圆底」不透明图上叠好中心、圆环与内圈装饰，
    // 再做整体高斯模糊，最后按外圆轮廓裁切。加一圈 padding，避免画布边界把模糊截断。
    const pad = Math.ceil(blurPx * 3 + 2);
    const off = getScratchCanvas(width + pad * 2, height + pad * 2);
    const blurLayer = getBlurLayerCanvas(width, height);

    if (off && blurLayer) {
      const offCtx = off.getContext('2d');
      offCtx.save();
      offCtx.setTransform(1, 0, 0, 1, 0, 0);
      offCtx.globalAlpha = 1;
      offCtx.globalCompositeOperation = 'source-over';
      offCtx.filter = 'none';
      offCtx.fillStyle = getLayerPaint(offCtx, 'base', config, geometry, cx + pad, cy + pad, scale);
      offCtx.fillRect(0, 0, off.width, off.height);
      offCtx.restore();
      drawLayers(offCtx, cx + pad, cy + pad);

      const layerCtx = blurLayer.getContext('2d');
      layerCtx.save();
      layerCtx.setTransform(1, 0, 0, 1, 0, 0);
      layerCtx.globalAlpha = 1;
      layerCtx.globalCompositeOperation = 'source-over';
      layerCtx.clearRect(0, 0, width, height);
      layerCtx.beginPath();
      layerCtx.arc(cx, cy, rEdge, 0, TAU);
      layerCtx.clip();
      layerCtx.filter = `blur(${blurPx.toFixed(3)}px)`;
      layerCtx.drawImage(off, -pad, -pad);
      layerCtx.restore();

      // 柔焦起始点向内移动：外圈清晰，向内经 10px 过渡带进入完整柔焦。
      const blurStart = Math.max(0, Number(config.blurStart) || 0);
      if (blurStart > 0.001) {
        const featherPx = (geometry.BLUR_START_FEATHER ?? 10) * scale;
        const rStart = Math.max(0, (geometry.R_EDGE - blurStart) * scale);
        layerCtx.save();
        layerCtx.globalCompositeOperation = 'destination-in';
        const mask = layerCtx.createRadialGradient(cx, cy, rStart, cx, cy, rStart + featherPx);
        mask.addColorStop(0, 'rgba(0, 0, 0, 1)');
        mask.addColorStop(0.25, 'rgba(0, 0, 0, 0.84375)');
        mask.addColorStop(0.5, 'rgba(0, 0, 0, 0.5)');
        mask.addColorStop(0.75, 'rgba(0, 0, 0, 0.15625)');
        mask.addColorStop(1, 'rgba(0, 0, 0, 0)');
        layerCtx.fillStyle = mask;
        layerCtx.fillRect(0, 0, width, height);
        layerCtx.restore();
      }

      fillBackground();
      drawLayers(ctx, cx, cy);
      ctx.drawImage(blurLayer, 0, 0);
    } else {
      fillBackground();
      drawLayers(ctx, cx, cy);
    }
  } else {
    fillBackground();
    drawLayers(ctx, cx, cy);
  }

  ctx.restore();
}