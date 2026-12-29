/* 颜色工具：十六进制、RGB、HSV、HSL 互转，以及对比度/氛围色计算。 */

export function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

export function normalizeHex(value) {
  if (typeof value !== 'string') return null;
  let hex = value.trim().replace(/^#/, '');
  if (/^[0-9a-f]{3}$/i.test(hex)) {
    hex = hex.split('').map((c) => c + c).join('');
  }
  if (!/^[0-9a-f]{6}$/i.test(hex)) return null;
  return `#${hex.toUpperCase()}`;
}

export function hexToRgb(value) {
  const hex = (normalizeHex(value) || '#000000').slice(1);
  return {
    r: parseInt(hex.slice(0, 2), 16),
    g: parseInt(hex.slice(2, 4), 16),
    b: parseInt(hex.slice(4, 6), 16),
  };
}

export function rgbToHex(r, g, b) {
  const toHex = (n) => clamp(Math.round(n), 0, 255).toString(16).padStart(2, '0').toUpperCase();
  return `#${toHex(r)}${toHex(g)}${toHex(b)}`;
}

export function rgbToHsv(r, g, b) {
  const rn = r / 255;
  const gn = g / 255;
  const bn = b / 255;
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const d = max - min;

  let h = 0;
  if (d !== 0) {
    if (max === rn) h = 60 * (((gn - bn) / d) % 6);
    else if (max === gn) h = 60 * ((bn - rn) / d + 2);
    else h = 60 * ((rn - gn) / d + 4);
  }
  if (h < 0) h += 360;

  return { h, s: max === 0 ? 0 : d / max, v: max };
}

export function hsvToRgb(h, s, v) {
  const hue = ((h % 360) + 360) % 360;
  const sat = clamp(s, 0, 1);
  const val = clamp(v, 0, 1);
  const c = val * sat;
  const x = c * (1 - Math.abs(((hue / 60) % 2) - 1));
  const m = val - c;

  let rp = 0;
  let gp = 0;
  let bp = 0;
  if (hue < 60) { rp = c; gp = x; bp = 0; }
  else if (hue < 120) { rp = x; gp = c; bp = 0; }
  else if (hue < 180) { rp = 0; gp = c; bp = x; }
  else if (hue < 240) { rp = 0; gp = x; bp = c; }
  else if (hue < 300) { rp = x; gp = 0; bp = c; }
  else { rp = c; gp = 0; bp = x; }

  return {
    r: Math.round((rp + m) * 255),
    g: Math.round((gp + m) * 255),
    b: Math.round((bp + m) * 255),
  };
}

export function rgbStringToHsv(hex) {
  const { r, g, b } = hexToRgb(hex);
  return rgbToHsv(r, g, b);
}

export function hsvToHex(h, s, v) {
  const { r, g, b } = hsvToRgb(h, s, v);
  return rgbToHex(r, g, b);
}

export function hslToHex(h, s, l) {
  const hue = ((h % 360) + 360) % 360;
  const sat = clamp(s, 0, 100) / 100;
  const light = clamp(l, 0, 100) / 100;
  const a = sat * Math.min(light, 1 - light);
  const f = (n) => {
    const k = (n + hue / 30) % 12;
    return light - a * Math.max(-1, Math.min(k - 3, Math.min(9 - k, 1)));
  };
  return rgbToHex(f(0) * 255, f(8) * 255, f(4) * 255);
}

export function hexToHsl(value) {
  const { r, g, b } = hexToRgb(value);
  const rn = r / 255;
  const gn = g / 255;
  const bn = b / 255;
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const d = max - min;
  const l = (max + min) / 2;

  let h = 0;
  if (d !== 0) {
    if (max === rn) h = 60 * (((gn - bn) / d) % 6);
    else if (max === gn) h = 60 * ((bn - rn) / d + 2);
    else h = 60 * ((rn - gn) / d + 4);
  }
  if (h < 0) h += 360;

  const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
  return { h, s: s * 100, l: l * 100 };
}

export function mix(hexA, hexB, t) {
  const a = hexToRgb(hexA);
  const b = hexToRgb(hexB);
  const k = clamp(t, 0, 1);
  return rgbToHex(
    a.r + (b.r - a.r) * k,
    a.g + (b.g - a.g) * k,
    a.b + (b.b - a.b) * k,
  );
}

export function rotateHue(value, degrees) {
  const { h, s, l } = hexToHsl(value);
  return hslToHex(h + degrees, s, l);
}

export function channelSpread(value) {
  const { r, g, b } = hexToRgb(value);
  return Math.max(r, g, b) - Math.min(r, g, b);
}

function linearize(channel) {
  const c = channel / 255;
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

export function relativeLuminance(value) {
  const { r, g, b } = hexToRgb(value);
  return 0.2126 * linearize(r) + 0.7152 * linearize(g) + 0.0722 * linearize(b);
}

export function contrastRatio(hexA, hexB) {
  const la = relativeLuminance(hexA);
  const lb = relativeLuminance(hexB);
  const hi = Math.max(la, lb);
  const lo = Math.min(la, lb);
  return (hi + 0.05) / (lo + 0.05);
}

/**
 * 把用户选中的细线色提升为界面强调色：保证在深色面板上有足够对比度，
 * 同时给出按钮文字应使用的墨色/白色。
 */
export function toUiAccent(value) {
  const dark = '#0B0D12';
  let accent = normalizeHex(value) || '#F0C84A';
  let guard = 0;
  while (contrastRatio(accent, dark) < 4.5 && guard < 18) {
    accent = mix(accent, '#FFFFFF', 0.1);
    guard += 1;
  }
  const ink = contrastRatio(accent, dark) >= contrastRatio(accent, '#FFFFFF') ? dark : '#FFFFFF';
  const { r, g, b } = hexToRgb(accent);
  return { accent, ink, rgb: `${r}, ${g}, ${b}` };
}

/** 把任意图层色变成适合深色环境光的亮度范围。 */
export function ambientTone(value) {
  const { h, s, l } = hexToHsl(value);
  const sat = clamp(s < 12 ? 46 : s, 42, 88);
  const light = clamp(l < 26 ? 46 : l > 78 ? 58 : l, 40, 62);
  return hslToHex(h, sat, light);
}

export function formatRgbText(value) {
  const { r, g, b } = hexToRgb(value);
  return `${r}, ${g}, ${b}`;
}