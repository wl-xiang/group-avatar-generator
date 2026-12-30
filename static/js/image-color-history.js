/* 图片取色历史：localStorage 持久化 + 同页订阅，供图片取色弹窗、调色盘与左侧图层行共用。 */
import { normalizeHex } from './color.js';

export const IMAGE_COLOR_HISTORY_KEY = 'ring-atelier:image-eyedropper:v1';
export const IMAGE_COLOR_HISTORY_LIMIT = 24;

function readHistory() {
  try {
    const raw = JSON.parse(window.localStorage.getItem(IMAGE_COLOR_HISTORY_KEY) || '[]');
    if (!Array.isArray(raw)) return [];
    const seen = new Set();
    const result = [];
    for (const entry of raw) {
      const hex = normalizeHex(entry);
      if (!hex || seen.has(hex)) continue;
      seen.add(hex);
      result.push(hex);
      if (result.length >= IMAGE_COLOR_HISTORY_LIMIT) break;
    }
    return result;
  } catch (error) {
    console.warn('读取取色历史失败。', error);
    return [];
  }
}

let history = readHistory();
const listeners = new Set();

function persistHistory() {
  try {
    window.localStorage.setItem(IMAGE_COLOR_HISTORY_KEY, JSON.stringify(history));
  } catch (error) {
    console.warn('保存取色历史失败。', error);
  }
}

function broadcastHistory() {
  const snapshot = history.slice();
  for (const listener of listeners) {
    try {
      listener(snapshot);
    } catch (error) {
      console.warn('同步取色历史失败。', error);
    }
  }
}

export function getImageColorHistory() {
  return history.slice();
}

export function refreshImageColorHistory() {
  const next = readHistory();
  const changed = next.length !== history.length || next.some((hex, index) => hex !== history[index]);
  history = next;
  if (changed) broadcastHistory();
  return history.slice();
}

export function addImageColor(value) {
  const hex = normalizeHex(value);
  if (!hex) return false;
  history = [hex, ...history.filter((item) => item !== hex)].slice(0, IMAGE_COLOR_HISTORY_LIMIT);
  persistHistory();
  broadcastHistory();
  return true;
}

export function clearImageColorHistory() {
  history = [];
  persistHistory();
  broadcastHistory();
}

export function subscribeImageColorHistory(listener) {
  if (typeof listener !== 'function') return () => {};
  listeners.add(listener);
  listener(history.slice());
  return () => listeners.delete(listener);
}

if (typeof window !== 'undefined') {
  window.addEventListener('storage', (event) => {
    if (event.key !== IMAGE_COLOR_HISTORY_KEY) return;
    history = readHistory();
    broadcastHistory();
  });
}
