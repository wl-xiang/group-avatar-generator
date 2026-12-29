/* Canvas 实时预览：几何比例与 avatar_core.py 保持一致。
   服务端导出使用解析覆盖率算法；这里用 Canvas 路径做同构预览，足够顺滑且与导出结果一致。 */

const TAU = Math.PI * 2;

let scratchCanvas = null;
let blurLayerCanvas = null;

function fillCircle(ctx, cx, cy, radius, color) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, TAU);
  ctx.fill();
}

function strokeRing(ctx, cx, cy, radius, width, color) {
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, TAU);
  ctx.stroke();
}

/** 与 avatar_core.ornament_slots 保持一致：仅一项时自动占外圈，两项时按 swapOrnaments 对调。 */
function getOrnamentSlots(config, geometry) {
  const visible = [];
  if (config.showLine !== false) visible.push('line');
  if (config.showDot === true) visible.push('dot');
  if (config.swapOrnaments === true) visible.reverse();

  const slots = { line: null, dot: null };
  visible.forEach((key, index) => {
    slots[key] = index === 0 ? geometry.ORNAMENT_OUTER_MID : geometry.ORNAMENT_INNER_MID;
  });
  return slots;
}

function drawOrnaments(ctx, cx, cy, scale, config, geometry) {
  const slots = getOrnamentSlots(config, geometry);

  if (slots.line !== null) {
    strokeRing(ctx, cx, cy, slots.line * scale, geometry.ORNAMENT_THICKNESS * scale, config.line);
  }

  if (slots.dot !== null) {
    const dotRadius = (geometry.DOT_DIAMETER / 2) * scale;
    const orbit = slots.dot * scale;
    const dotCount = Math.max(1, Math.round(Number(config.dotCount) || geometry.DOT_COUNT));
    for (let i = 0; i < dotCount; i += 1) {
      const angle = (i / dotCount) * TAU;
      fillCircle(ctx, cx + Math.cos(angle) * orbit, cy + Math.sin(angle) * orbit, dotRadius, config.line);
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

/**
 * 在 canvas 上绘制头像打底。
 * @param {HTMLCanvasElement} canvas 正方形画布（内部像素尺寸可任意）
 * @param {object} config 包含五个颜色、transparent、showLine、showDot、swapOrnaments、dotCount、blur、blurStart
 * @param {object} geometry 来自后端 client_config.geometry
 */
export function drawAvatar(canvas, config, geometry) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const width = canvas.width;
  const height = canvas.height;
  const scale = Math.min(width, height) / geometry.SIZE;
  const cx = width / 2;
  const cy = height / 2;

  const rEdge = geometry.R_EDGE * scale;
  const rRingMid = ((geometry.R_RING_OUT + geometry.R_RING_IN) / 2) * scale;
  const ringWidth = (geometry.R_RING_OUT - geometry.R_RING_IN) * scale;
  const rCenter = geometry.R_GOLD_IN * scale;

  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.filter = 'none';
  ctx.clearRect(0, 0, width, height);

  const fillBackground = () => {
    if (config.transparent) return;
    ctx.fillStyle = config.background;
    ctx.fillRect(0, 0, width, height);
  };

  const drawLayers = (target, ox, oy) => {
    fillCircle(target, ox, oy, rEdge, config.base);
    fillCircle(target, ox, oy, rCenter, config.center);
    strokeRing(target, ox, oy, rRingMid, ringWidth, config.ring);
    drawOrnaments(target, ox, oy, scale, config, geometry);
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
      offCtx.fillStyle = config.base;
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