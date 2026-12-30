/* 「从图片取色历史中选择」Dropdown Menu：所有取色入口共用的浮层菜单。 */
import { normalizeHex, hexToRgb } from './color.js';
import { getImageColorHistory, subscribeImageColorHistory } from './image-color-history.js';

const MENU_ITEMS = '.history-menu__select, .history-menu__copy';

export function initColorHistoryMenu({ copyText, showToast } = {}) {
  const menu = document.getElementById('colorHistoryMenu');
  const list = document.getElementById('colorHistoryMenuList');
  const empty = document.getElementById('colorHistoryMenuEmpty');
  const count = document.getElementById('colorHistoryMenuCount');
  if (!menu || !list || !empty || !count) return null;

  let isOpen = false;
  let anchorEl = null;
  let alignMode = 'end';
  let selectHandler = null;
  let closeHandler = null;

  function menuItems() {
    return Array.from(menu.querySelectorAll(MENU_ITEMS));
  }

  function render() {
    const history = getImageColorHistory();
    const active = document.activeElement;
    const activeHex = active instanceof HTMLElement && menu.contains(active)
      ? active.dataset.selectHex || active.dataset.copyHex || ''
      : '';
    const activeClass = active instanceof HTMLElement && menu.contains(active)
      ? active.className
      : '';

    count.textContent = `${history.length} 色`;
    empty.hidden = history.length > 0;
    list.hidden = history.length === 0;
    list.replaceChildren();

    for (const hex of history) {
      const { r, g, b } = hexToRgb(hex);
      const item = document.createElement('div');
      item.className = 'history-menu__item';
      item.setAttribute('role', 'none');

      const select = document.createElement('button');
      select.type = 'button';
      select.className = 'history-menu__select';
      select.setAttribute('role', 'menuitem');
      select.dataset.selectHex = hex;
      select.title = `使用 ${hex}`;
      select.setAttribute('aria-label', `选择颜色 ${hex}`);

      const swatch = document.createElement('span');
      swatch.className = 'history-menu__swatch';
      swatch.style.setProperty('--swatch', hex);
      swatch.setAttribute('aria-hidden', 'true');

      const meta = document.createElement('span');
      meta.className = 'history-menu__meta';
      const strong = document.createElement('strong');
      strong.textContent = hex;
      const small = document.createElement('small');
      small.textContent = `RGB ${r}, ${g}, ${b}`;
      meta.append(strong, small);
      select.append(swatch, meta);

      const copyBtn = document.createElement('button');
      copyBtn.type = 'button';
      copyBtn.className = 'history-menu__copy';
      copyBtn.setAttribute('role', 'menuitem');
      copyBtn.dataset.copyHex = hex;
      copyBtn.title = `复制 ${hex}`;
      copyBtn.setAttribute('aria-label', `复制颜色 ${hex}`);
      copyBtn.innerHTML = '<svg aria-hidden="true"><use href="#icon-copy"></use></svg>';

      item.append(select, copyBtn);
      list.append(item);
    }

    // 历史变化重建列表后，尽量把焦点还给原来的条目，避免键盘焦点丢到 body。
    if (isOpen) {
      if (activeHex) {
        const same = menuItems().find((node) => (
          node.dataset.selectHex === activeHex || node.dataset.copyHex === activeHex
        ) && (node.className === activeClass || !activeClass));
        if (same) same.focus({ preventScroll: true });
      } else if (active instanceof HTMLElement && !menu.contains(document.activeElement)) {
        const first = menuItems()[0];
        (first || menu).focus({ preventScroll: true });
      }
    }
  }

  function position() {
    if (!isOpen || !anchorEl) return;
    const rect = anchorEl.getBoundingClientRect();
    const margin = 10;
    const gap = 8;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const mw = menu.offsetWidth || 280;
    const mh = menu.offsetHeight || 220;

    let left = alignMode === 'start' ? rect.left : rect.right - mw;
    left = Math.max(margin, Math.min(left, Math.max(margin, vw - margin - mw)));

    let top = rect.bottom + gap;
    if (top + mh > vh - margin) {
      const above = rect.top - gap - mh;
      top = above >= margin ? above : Math.max(margin, vh - margin - mh);
    }
    top = Math.max(margin, Math.min(top, Math.max(margin, vh - margin - mh)));

    menu.style.left = `${Math.round(left)}px`;
    menu.style.top = `${Math.round(top)}px`;
  }

  function close({ restoreFocus = true } = {}) {
    if (!isOpen) return;
    const previousAnchor = anchorEl;
    const callback = closeHandler;
    isOpen = false;
    anchorEl = null;
    selectHandler = null;
    closeHandler = null;
    menu.hidden = true;
    if (previousAnchor) {
      previousAnchor.setAttribute('aria-expanded', 'false');
      if (restoreFocus && document.contains(previousAnchor) && typeof previousAnchor.focus === 'function') {
        previousAnchor.focus({ preventScroll: true });
      }
    }
    if (typeof callback === 'function') callback();
  }

  function openFor(anchor, { align = 'end', onSelect, onClose } = {}) {
    if (!(anchor instanceof HTMLElement)) return;
    if (isOpen && anchorEl === anchor) {
      close({ restoreFocus: false });
      return;
    }
    if (isOpen) close({ restoreFocus: false });

    anchorEl = anchor;
    alignMode = align === 'start' ? 'start' : 'end';
    selectHandler = typeof onSelect === 'function' ? onSelect : null;
    closeHandler = typeof onClose === 'function' ? onClose : null;
    render();
    menu.hidden = false;
    isOpen = true;
    anchor.setAttribute('aria-expanded', 'true');
    position();

    const first = menuItems()[0];
    (first || menu).focus({ preventScroll: true });
  }

  async function copyColor(hex) {
    const value = normalizeHex(hex);
    if (!value || typeof copyText !== 'function') return;
    const copied = await copyText(value);
    if (typeof showToast === 'function') {
      showToast(
        copied ? `已复制 ${value}` : `复制失败，请手动选择 ${value}`,
        copied ? 'success' : 'error',
      );
    }
  }

  menu.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    const copyBtn = target.closest('.history-menu__copy');
    if (copyBtn) {
      copyColor(copyBtn.dataset.copyHex || '');
      return;
    }
    const select = target.closest('.history-menu__select');
    if (!select) return;
    const hex = normalizeHex(select.dataset.selectHex || '');
    if (!hex) return;
    const handler = selectHandler;
    close({ restoreFocus: true });
    if (handler) handler(hex);
  });

  menu.addEventListener('keydown', (event) => {
    if (!isOpen) return;
    const items = menuItems();
    if (!items.length) return;
    const index = items.indexOf(document.activeElement);
    let next = null;
    switch (event.key) {
      case 'ArrowDown':
        next = items[(index + 1 + items.length) % items.length];
        break;
      case 'ArrowUp':
        next = items[(index - 1 + items.length) % items.length];
        break;
      case 'Home':
        next = items[0];
        break;
      case 'End':
        next = items[items.length - 1];
        break;
      default:
        return;
    }
    event.preventDefault();
    event.stopPropagation();
    if (next) next.focus({ preventScroll: true });
  });

  window.addEventListener('keydown', (event) => {
    if (!isOpen) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      close({ restoreFocus: true });
      return;
    }
    if (event.key === 'Tab') {
      // 先关闭菜单并把焦点还给触发按钮，后续 Tab 由页面（含弹窗焦点陷阱）自然接管。
      close({ restoreFocus: true });
    }
  }, true);

  document.addEventListener('pointerdown', (event) => {
    if (!isOpen) return;
    const target = event.target;
    if (!(target instanceof Element)) return;
    if (menu.contains(target)) return;
    if (anchorEl && anchorEl.contains(target)) return;
    close({ restoreFocus: false });
  }, true);

  window.addEventListener('resize', position);
  window.addEventListener('scroll', position, true);

  subscribeImageColorHistory((next) => {
    count.textContent = `${next.length} 色`;
    if (isOpen) {
      render();
      position();
    } else {
      render();
    }
  });

  return {
    openFor,
    close,
    isOpen: () => isOpen,
    contains: (node) => Boolean(node && menu.contains(node)),
    refresh: () => {
      if (isOpen) {
        render();
        position();
      }
    },
  };
}
