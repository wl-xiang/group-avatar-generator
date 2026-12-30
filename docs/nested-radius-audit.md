# 嵌套圆角审计与修改对比

审计范围：桌面基准视口 `1440 × 900`（`> 1220px`），并补充中屏 `<= 1220px` 与移动端 `<= 860px`。本次只调整圆角半径，布局、颜色、描边宽度、间距与组件尺寸均未改动。

## 计算口径

取父容器外圆角 `R`、父级描边 `s`、父子外缘之间的内间距 `p`，则沿直边量得：

```text
d = s + p
```

按规则得到内圆角 `r`，再以组件短边的一半 `min(w, h) / 2` 限制最大半径：

- `d ≤ 0.5R`：`r = R - d`（紧邻时两道弧共用圆心）
- `0.5R < d ≤ 1.25R`：`r = 0.5R`
- `1.25R < d < 2R`：`r` 从 `0.5R` 线性过渡到 `B`
- `d ≥ 2R`：`r = B`

以下三类保持原形状约束，不强行套用同心公式：

1. **独立胶囊**（`border-radius: 999px` 的按钮、分段控件外框）；
2. **圆形图形**（`border-radius: 50%` 的缩略图、徽标、开关圆点、色板光标）；
3. **非等距角**（同一角两侧的 `d` 不同，或子组件只贴近父容器某一条直边而不在父角弧邻域内）。

## 修改前后对比（桌面 `> 1220px`）

| 嵌套对（父 → 子） | 父 R | 描边 | 内间距（水平 / 垂直） | d | 区间判定 | 修改前 r（独立 B） | 修改后 r | 短边上限 |
| --- | ---: | ---: | --- | ---: | --- | ---: | ---: | ---: |
| `.panel` → `.section-heading__num` | 28px | 1px | 20px / 18px（左栏），18px / 18px（右栏） | 21px / 19px | `0.5R < d ≤ 1.25R`（14–35） | 12px | **14px** | 18px |
| `.panel` → `.layer-row` | 28px | 1px | 水平 20px | 21px | `0.5R < d ≤ 1.25R` | 15px | **14px** | 26px |
| `.panel` → `.inline-setting` | 28px | 1px | 水平 20px | 21px | `0.5R < d ≤ 1.25R` | 15px | **14px** | 26.2px |
| `.panel` → `.slider-card` | 28px | 1px | 水平 20px | 21px | `0.5R < d ≤ 1.25R` | 16px | **14px** | 52.6px |
| `.panel` → `.export-card` | 28px | 1px | 水平 18px | 19px | `0.5R < d ≤ 1.25R` | 20px | **14px** | 113.7px |
| `.panel` → `.footnote` | 28px | 1px | 水平 18px / 底部 16px | 19px / 17px | `0.5R < d ≤ 1.25R` | 16px | **14px** | 25px |
| `.panel` → `.preset-card` | 28px | 1px | 水平 18px | 19px | `0.5R < d ≤ 1.25R` | 14px | 14px（不变） | 24.5px |
| `.layer-row` → `.layer-swatch` | 14px | 1px | 左 8px / 上 6px | 9px / 7px | 左：中间区间 → 7；上：`d ≤ 0.5R` → `14-7=7` | 12px | **7px** | 19px |
| `.slider-card` → `.value-badge` | 14px | 1px | 上 11px / 右 14px | 12px / 15px | 均落入 `0.5R < d ≤ 1.25R`（7–17.5） | 8px | **7px** | ≈11.9px |
| `.size-options` → `.size-option` | 13px | 1px | 四边 4px | 5px | `d ≤ 0.5R`（6.5） | 9px | **8px**（`13-5`） | 15px |
| `.picker__mode` → 分段按钮 | 12px | 1px | 四边 4px | 5px | `d ≤ 0.5R`（6） | 9px | **7px**（`12-5`） | ≈14.5px |
| `.picker-popover` → `.picker__head .icon-btn` | 22px | 1px | 四边 16px | 17px | `0.5R < d ≤ 1.25R`（11–27.5） | 10px | **11px**（`0.5R`） | 15px |
| `.zoom-controls` → `.zoom-btn` / `.zoom-fit`（本次新增） | 18px（36px 高胶囊按短边折半） | 1px | 四边 3px | 4px | `d ≤ 0.5R`（9） | —（新增） | **14px**（`18-4`，即 28px 圆形按钮） | 14px |

说明：

- `.layer-row` 的色块角两侧间距不完全相等（左 9px、上 7px），分别落入不同区间但结果都收敛为 `7px`，因此按光学校正取 7px；色块短边上限 19px 不触发限制。
- `.slider-card` 的数值徽章同理：两个方向的间距分别算出中间区间与 `0.5R`，统一取 7px。
- `.zoom-controls` 的外胶囊高度 36px，外半径被限制为 18px；内按钮 28px，最大半径 14px，恰好与 `R - d = 18 - 4 = 14px` 重合，内按钮保持正圆。

## 保持不变的项（形状 / 非等距约束）

| 嵌套对 / 组件 | 父 R | 描边 + 间距 | 判定与处理 |
| --- | ---: | --- | --- |
| `.export-card` → `.size-options` | 14px | 水平 14px+1px=15px；垂直约 40px | 两侧非等距且不在父角弧邻域，保留独立 `B = 13px` |
| `.export-card` → `.btn--large` | 14px | 底部总距约 38.5px（按钮下还有说明文字） | `d ≥ 2R`（28px），`r = B = 15px`，保持不变 |
| `.layer-row` → `.layer-hex` | 14px | 垂直 14px；水平受右侧箭头影响约 34px | 非等距，保留 `B = 8px` |
| `.panel` → `#shuffleBtn`、顶栏 / 导出胶囊按钮 | 28px | — | 独立胶囊，保留 `999px` |
| `.preset-card` → `__mini` / `__check`，`.footnote` → `__mark`，`.switch`，range thumb，色板指针，透明提示圆环 | — | — | 圆形图形，保留 `50%` / `999px` |
| `.picker-popover` → `.picker__mode` / `.sv-plane` / `.transparent-note__icon` | 22px | 水平 17px，垂直距离远大于水平 | 非等距；保留 `12px` / `14px` / `20px` |
| `.ornament-card` → `.ornament-option`（内圈装饰选项） | 14px | 水平 10px+1px=11px；垂直在标题行下方（>40px） | 非等距，保留 `B = 7px`（与 `--radius-badge` 一致；移动端 6px） |
| `.ornament-card` → `.mini-btn`（对调）、`.ornament-option` → `.switch--sm` | — | — | 独立胶囊 / 开关，保留 `999px` 与 `50%` 圆形滑块 |
| `.token-strip` → `.token-chip` | 18px | 水平 7px / 垂直 8px | 非等距且 chip 当前无底色与描边，保留 `12px` |

## 双色渐变面板新增控件（本次）

| 嵌套对（父 → 子） | 父 R | 描边 | 内间距 | d | 区间判定 | 修改前 r（独立 B） | 修改后 r | 短边上限 |
| --- | ---: | ---: | --- | ---: | --- | ---: | ---: | ---: |
| `.picker-popover` → `.picker-slot`（主色/辅色槽） | 22px | 1px | 水平 16px | 17px | `0.5R < d ≤ 1.25R`（11–27.5） | —（新增，初稿 10px） | **11px**（`0.5R`） | 17px |
| `.picker-popover` → `.focus-pad`（高亮位置方盘） | 22px | 1px | 水平 16px | 17px | `0.5R < d ≤ 1.25R`（11–27.5） | —（新增，初稿 12px） | **11px**（`0.5R`） | 39px |
| `.picker-slot` → `.picker-slot__swatch` | 11px | 1px | 四边 5px | 6px | `0.5R < d ≤ 1.25R`（5.5–13.75） | —（新增，初稿 6px） | **6px** | 11px |

说明：

- `.picker-slot` / `.focus-pad` 的水平方向贴近调色盘浮层（R22、内间距 16、描边 1），因此按中间区间收敛为 `0.5R = 11px`；`.picker-slot` 内 22px 色块在 `R=11、d=1+5=6` 下保持 6px。
- `.pattern-option`（线性 / 径向 / 锥形 / 斜纹 / 水波纹 / 河流 / 龙卷风 / 云雾 8 宫格按钮，4×2 排布）位于无底色、无圆角的 `.pattern-grid` 内，四边等距 5px，与带圆角的 `.picker__mode` 无嵌套父子关系，作为独立按钮保留 `B = 9px`；按钮内部 `.pattern-option__glyph`（顶部 5px、底部 4px、左右 4px，加 1px 描边）按中间区间收敛为 `0.5R = 4.5px`，新增 4 种花纹缩略图沿用同一几何。
- `.focus-pad__pointer`（高亮落点）为圆形图形，保留 `50%`；`.picker__gradient`、`.pattern-grid`、`.focus-pad-row`、`.picker-slots` 均为无圆角布局容器，不参与嵌套计算。
- `.picker-popover` 在内容超出视口时允许滚动，但通过 `scrollbar-width: none` 与 `::-webkit-scrollbar { display: none }` 隐藏原生滚动条，避免滚动条切穿 22px 圆角边；滚动能力（滚轮 / 触摸 / 键盘）保持不变。

## 粗环结构卡片与开关修复（本次）

| 嵌套对 / 组件 | 父 R | 描边 + 间距 | 判定与处理 |
| --- | ---: | --- | --- |
| `.panel` → `.ring-card`（新增粗环结构卡片，复用 `.ornament-card`） | 28px（移动端 24px） | 水平 20px + 1px = 21px（移动端 16px + 1px = 17px） | 与 `.ornament-card` / `.slider-card` 同层同形，保留 `--radius-control`（桌面 14px、移动端 12px），不新增大圆角子容器 |
| `.ring-card` → `.ring-control`（环距 / 粗细两行） | — | — | 无底色、无描边的布局容器，不参与嵌套圆角计算；内部滑块与输出徽章沿用既有圆形滑块与 7px 徽章 |
| `.ornament-card` → `.switch.switch--sm`（内圈装饰两个小开关） | — | — | 独立胶囊与圆形滑块，保留 `999px` 与 `50%`；本次用 `.switch.switch--sm` 提高优先级，修复被后声明 `.switch` 覆盖成 42×24 / 18px 滑块及位移 18px 的问题，恢复 34×20、14px 滑块、位移 14px |
| `.ornament-option__copy` → `strong` / `small` | — | — | 文本自身不设圆角；增加 `max-width: 100%; overflow: hidden; text-overflow: ellipsis`，避免说明文字溢出文字盒压住开关 |

## 响应式圆角

| 断点 | 父容器 | 父 R | 描边 + 内间距 | 计算 | 结果 |
| --- | --- | ---: | --- | --- | --- |
| `861–1220px` | `.panel` | 28px | 1px + 20/18px | `0.5R < d ≤ 1.25R` | 子卡片保持 14px |
| `≤ 860px` | `.panel` | 24px | 1px + 16px（左/右） | `0.5R = 12px < 17px ≤ 30px` | `--radius-nested/card/control: 12px`；色块与数值徽章降为 6px |
| `≤ 420px` | `.panel` | 24px | 1px + 13px（左/右） | 仍落入中间区间 | 仍为 12px / 6px |
| `≤ 860px` | 调色盘底部抽屉 | 24px | 1px + 16px | `0.5R = 12px` | 关闭按钮、`.picker-slot`、`.focus-pad` 均为 12px；`.picker-slot__swatch` 仍为 6px（`12-6`） |

尺寸较小的分段控件（`.size-options` 13px → 8px、`.picker__mode` 12px → 7px）尺寸固定，不随面板断点变化；其内部 `d = 5px` 的几何关系在所有断点一致。

## 对应实现位置

- 圆角变量与嵌套覆写：`static/css/style.css`（`:root` 的 `--radius-panel / --radius-nested / --radius-card / --radius-control / --radius-swatch / --radius-badge`，以及 `@media (max-width: 860px)` 覆盖）。
- 自绘滚动条：`templates/index.html` 的 `.panel__scrollbar` 与 `static/js/app.js` 的 `computeScrollbar() / initScrollbars()`。
- 预览缩放：`templates/index.html` 的 `.zoom-controls` 与 `static/js/app.js` 的 `applyView() / setZoom() / stepZoom() / resetView()`。
- 粗环结构控件与内圈装饰开关：`templates/index.html` 的 `#ringCard` / `#ornamentCard`，`static/css/style.css` 的 `.ring-controls` / `.ring-control` / `.switch.switch--sm` / `.ornament-option__copy` 规则。

## 图片取色弹窗（本次）

| 嵌套对（父 → 子） | 父 R | 描边 | 内间距 | d | 区间判定 | 修改后 r | 短边上限 |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| `.color-modal__dialog` → `.color-modal__head .icon-btn`（关闭） | 24px | 1px | 20px | 21px | `0.5R < d ≤ 1.25R`（12–30） | **12px**（`0.5R`） | 15px |
| `.color-modal__dialog` → `.color-stage`（图片舞台） | 24px | 1px | 20px | 21px | `0.5R < d ≤ 1.25R` | **12px** | — |
| `.color-modal__dialog` → `.color-result`（当前取色条） | 24px | 1px | 20px | 21px | `0.5R < d ≤ 1.25R` | **12px** | — |
| `.color-modal__dialog` → `.color-history`（历史侧栏） | 24px | 1px | 20px | 21px | `0.5R < d ≤ 1.25R` | **12px** | — |
| `.color-stage` → `.color-stage__empty`（上传空态框） | 12px | 1px | 水平 10px | 11px | `0.5R < d ≤ 1.25R`（6–15） | **6px**（非等距：上方留白更大，沿用 0.5R） | — |
| `.color-stage` → `.color-stage__image`（图片预览） | 12px | 1px | 10px | 11px | `0.5R < d ≤ 1.25R` | **6px** | — |
| `.color-history` → `.history-item`（历史条目） | 12px | 1px | 12px | 13px | `0.5R < d ≤ 1.25R` | **6px**（取 0.5R，条目短边 40px） | 20px |
| `.color-history` → `.color-history__empty`（历史空态框） | 12px | 1px | 12px | 13px | `0.5R < d ≤ 1.25R` | **6px** | — |

说明：

- `.color-result__swatch`、`.history-item__swatch`、`.history-item__copy`、`.color-stage__empty-icon`、`.color-history__empty-icon` 与放大镜 `.color-loupe` 均为圆形 / 胶囊图形，按规则保留 `50%` / `999px`。
- `.color-modal__main`、`.color-toolbar`、`.color-modal__body` 为无底色、无圆角的布局容器，不参与嵌套计算；`.color-result__copy-btn` 为独立胶囊按钮（`999px`）。
- 断点 `≤ 860px`：弹窗 R 降为 20px、描边 1px、内间距 15px → `d = 16` 落入 `0.5R < d ≤ 1.25R`（10–25），因此关闭按钮、舞台、结果条、历史侧栏统一取 **10px**；舞台与历史自身的描边 + 内间距均为 11px，在父 R10 下落入中间区间（5–12.5），空态框、图片预览、历史条目与历史空态框统一取 **5px**。
- 弹窗 `≤ 420px` 时结果复制按钮收起为 38px 圆形图标按钮（`aria-label` 保留可访问名称），保持胶囊形状约束。

## 第二轮新增控件（缩放工具、取色历史菜单、图层历史按钮、新花纹）

| 嵌套对（父 → 子） | 父 R | 描边 | 内间距 | d | 区间判定 | 修改后 r | 短边上限 |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| `.history-menu` → `.history-menu__item`（历史色条目） | 14px | 1px | 四边 8px（列表右侧另有 2px 滚动条留白） | 9px（右 11px） | 两侧均落入 `0.5R < d ≤ 1.25R`（7–17.5） | **7px**（`0.5R`） | —（条目高约 40px） |
| `.history-menu` → `.history-menu__empty`（历史空态框） | 14px | 1px | 四边 8px | 9px | `0.5R < d ≤ 1.25R` | **7px**（`0.5R`） | — |
| `.history-menu__item` → `.history-menu__select` / `.history-menu__copy` | 7px | 1px | 四边 2px | 3px | `d ≤ 0.5R`（3.5px） | **4px**（`7-3`） | 复制按钮 `28/2=14px`；选择区高约 34px |
| `.color-zoom`（叠加在舞台右下角的缩放胶囊）→ `.color-zoom__btn` | 胶囊有效 R=18px（高 36px） | 1px | 四边 4px | 5px | `d ≤ 0.5R`（9px） | **13px**（`18-5`，26px 按钮取 `999px` 即 13px，与同心公式重合） | 13px |
| `.layer-item` → `.layer-row`（图层横条） | 无圆角容器（仅包含单个 `.layer-row`） | — | — | — | 独立控件，不与父容器嵌套 | 沿用 `--radius-control`（桌面 14px / 移动端 12px） | 行高 ≥ 28px，不触发 |
| `.pattern-option` → `.pattern-option__glyph`（8 种花纹缩略图） | 9px | 1px | 水平 4px；垂直上 5px / 下 4px | 5–6px | `0.5R < d ≤ 1.25R`（4.5–11.25） | **4.5px**（`0.5R`） | 13/2=6.5px |

说明：

- `.history-menu` 为 `position: fixed` 的独立浮层（`R=14px`、`1px` 描边、`8px` 内边距），列表 `.history-menu__list` 与菜单头 `.history-menu__head` 均无圆角底色，不参与嵌套；列表 `padding-right: 2px` 让左右 `d` 分别为 9px 与 11px，但都落在同一中间区间，统一取 `7px`。条目内边距由 3px 调整为 2px，使内部按钮精确按 `R-d = 7-3 = 4px` 收敛；色块 `.history-menu__swatch` 保持 `50%` 圆形。
- 左侧图层横条右侧的 `.layer-history-btn`（图片取色历史按钮）已按第三轮要求整体移除，`.layer-item` 内仅保留 `.layer-row` 单控件，沿用 `--radius-control` 档位；调色盘 `#pickerHistoryBtn` 与图片取色弹窗 `#colorHistorySelectBtn` 保留。
- `.color-zoom` 位于 `.color-stage` 右下角 `right/bottom: 10px`，属于叠加的独立胶囊控件（`border-radius: 999px` 属胶囊例外）；其内部三个按钮与数值输出保持胶囊/无底色，26px 按钮在 36px 外胶囊内按 `18-1-4=13px` 正圆收敛。`.color-zoom__value` 与 `.color-zoom__divider` 无底色、无圆角。
- `.ornament-density` 新增「装饰距 Logo 边缘」一行复用既有 `.ornament-density` 结构（无底色、无圆角的布局容器，位于 `.ornament-card` 内）；滑块与 `.value-badge` 沿用既有圆形滑块与 7px 徽章。
- `.color-toolbar__actions` 仅改为允许换行（`flex-wrap: wrap`），内含按钮均为独立胶囊/图标按钮；`#colorHistorySelectBtn` 为独立胶囊按钮（`999px`），不新增嵌套圆角容器。调色盘 `#pickerHistoryBtn` 为 `.picker__values` 下的独立图标胶囊按钮，不改变 `.picker__values` 与相邻按钮的既有几何。

## 第二轮实现位置补充

- `templates/index.html`：`#ornamentGapRow`（装饰距 Logo 滑条）、`#colorStageZoom`（`−` / 百分比 / `+` / `适应`）、`#pickerHistoryBtn`、`#colorHistorySelectBtn`、`#colorHistoryMenu`。
- `static/js/eyedropper.js`：`stageView` 缩放/平移、`applyStageView() / setStageZoom() / stepStageZoom() / resetStageView()`、`endStagePan()`；`static/js/image-color-history.js` 共享历史存储；`static/js/color-history-menu.js` 下拉菜单控制器；`static/js/app.js` 调色盘历史按钮、装饰距 Logo 滑条与渐变花纹；`static/css/style.css` 对应 `.history-menu*` / `.color-zoom*` / `.pattern-option__glyph--*` 规则。

## 第三轮调整（斜纹改放射纹、中心圆底毛玻璃滑条、移除图层历史按钮）

| 嵌套对（父 → 子） | 父 R | 描边 | 内间距 | d | 区间判定 | 修改后 r | 短边上限 |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| `.ornament-card#centerGlassCard` → `.center-glass-control`（新增中心圆底毛玻璃滑条区） | 与既有 `.ornament-card` 相同（桌面 18px / 移动端 12px） | 1px | 16px（桌面）/ 13px（移动端） | 17px / 14px | 与既有 `.ornament-card` 内 `.ornament-density` 完全一致 | 沿用既有 `.ornament-card` 档位（无新增圆角容器） | `.range` 为既有圆形滑块；`.value-badge` 沿用 7px 徽章 |
| `.pattern-option` → `.pattern-option__glyph--rays`（放射纹缩略图） | 9px | 1px | 水平 4px；垂直上 5px / 下 4px | 5–6px | `0.5R < d ≤ 1.25R`（4.5–11.25） | **4.5px**（`0.5R`） | 13/2=6.5px |

- `#centerGlassCard` 复用既有 `.ornament-card` 卡片样式与 `.ornament-density` 布局，只新增 `.center-glass-hint` 纯文本提示（无底色、无圆角），未引入新的嵌套圆角关系。
- `.layer-history-btn` 相关 CSS（含 `≤420px` 宽度规则）已从 `style.css` 删除；左侧六个图层横条只保留 `.layer-row`，其右侧不再有历史按钮。
- `templates/index.html`：新增 `#centerGlassCard`、`#centerGlassRange`、`#centerGlassValue`、`#centerGlassNote`；`static/js/avatar.js` 新增放射纹程序化绘制与中心圆底离屏毛玻璃绘制；`avatar_core.py` 新增 `rays` 花纹、`centerGlass` 校验与渲染。