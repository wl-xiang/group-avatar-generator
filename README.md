# 环刻 · 群头像打底工坊

基于 [`generate_demo.py`](./generate_demo.py) 的群头像圆形打底 Web 项目：**Python Flask + 纯 HTML / CSS / JavaScript**，没有前端框架、没有 CDN、没有构建步骤，离线也能跑。

`Python 3.10+` · `Flask 3.x` · `原生 HTML / CSS / JS` · `零前端构建`

## 能做什么

- **六个图层独立调色，支持单色与双色渐变**：画布背景、圆底、粗环、细衬线、圆点虚线、中心圆底六个图层都能单独设为单色，或开启「双色渐变」——分别编辑主色（高亮色）与辅色（渐隐色），并调节渐变花纹、渐变方向角与高亮位置；圆外区域默认透明（RGBA PNG），可切换为纯色或渐变背景。
- **细衬线与圆点虚线可独立开关、独立调色**：圆点虚线拥有专属颜色与渐变配置，不再与细衬线共用颜色（默认预设中两者颜色相同，旧配置省略 `dot` 时仍自动沿用细衬线色）。细衬线默认显示，圆点虚线默认关闭、可按需开启；只显示其中一项时它自动占据原细衬线的外圈位置（R 464 中心线），两项都显示时默认外圈实线、内圈圆点（R 452），并支持一键对调内外位置。圆点密度可用滑条在 24–180 点之间调节（默认 72 点）。
- **完整的调色盘**：自定义 SV 明度/饱和度平面 + 色相滑条 + HEX 输入 + RGB 读数，支持屏幕取色器（EyeDropper）、复制色值、12 色快捷色板；渐变模式下提供「主色 / 辅色」双色槽，可分别取色并实时预览花纹、方向与高亮位置。
- **10 组风格预设 + 随机灵感**：完整保留原脚本的 10 套配色（墨藏青、藏蓝、深藏青、墨黑、活力橙、雅致紫、高饱和蓝及三套反转色），另可一键生成一组协调配色。
- **两种模糊效果**：
  - **圆内柔焦（0–28 px，边界可内移 0–180 px）**：写入导出图，只柔化外圆内部，外轮廓保持清晰；「柔焦起始点」可把柔焦边界从圆周向内移动，移动后外圈环与圆底保持清晰，起始半径以内才应用完整柔焦，边界处 10 px 平滑过渡；
  - **界面毛玻璃（0–32 px）**：实时改变面板的 `backdrop-filter: blur(...)` 与通透度，仅影响界面观感，不写入导出图。
- **实时预览与缩放查看**：Canvas 按同一套几何与配色即时重绘，调色台、背景环境光、强调色和预览头像同步更新。预览区支持按钮、滚轮、键盘缩放（100%–400%），放大后可拖动平移查看细节；缩放仅影响查看，不改变配置与导出图。
- **服务端无损导出**：选择 128 / 256 / 512 / 1024 / 2048 / 4096 六档尺寸（API 接受 128–4096 任意整数），Flask 按解析覆盖率算法逐像素重新渲染 PNG，不是截图；文件名自动带上配色名与尺寸。128px 档保留六层结构与抗锯齿细线，适合小尺寸头像场景。
- **细节**：侧栏原生滚动条完全隐藏，改为面板内侧的自绘胶囊滚动指示器，上下各留 24px 避开面板圆角；所有相邻嵌套组件按分段圆角规则统一收敛（见 [`docs/nested-radius-audit.md`](./docs/nested-radius-audit.md)）；本机自动保存、自定义重置、响应式布局（桌面三栏 / 中等屏幕双栏 / 手机单栏 + 底部抽屉调色盘）、键盘可操作、`prefers-reduced-motion` 适配。
- **完全离线可用**：全部样式、脚本、图标、字体栈本地化，不引用任何 CDN、在线字体或外部脚本；页面响应带 `Content-Security-Policy` 限制所有资源仅同源加载，测试会扫描模板与静态资源并阻断回归。

## 快速开始

需要 Python 3.10 及以上（开发与验证环境：Python 3.13 / Windows 11 AMD64）。

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

打开 <http://127.0.0.1:5000> 即可使用。

可选环境变量：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `HOST` | `127.0.0.1` | 监听地址（局域网访问可设为 `0.0.0.0`） |
| `PORT` | `5000` | 监听端口 |
| `FLASK_DEBUG` | `0` | 设为 `1` 开启调试模式 |

也可以使用 Flask CLI：`flask --app app run --debug`。

## 使用说明

1. 在左侧「组件调色」点击任意图层，打开调色盘：
   - 单色模式：拖动明度/饱和度平面或色相条、直接输入 6 位 HEX 并回车、点快捷色板，或使用屏幕取色器 / 复制色值；
   - 双色渐变模式：点击「渐变」切换到双色，先在「主色 · 高亮 / 辅色 · 渐隐」两个色槽中选择要编辑的颜色，再使用下方的色板、HEX、取色器调色；
   - 渐变选项：「渐变花纹」可选线性 / 径向 / 锥形 / 斜纹；除径向外的花纹可用「渐变方向」0–360° 调节（0° 向上、90° 向右）；「高亮位置」可点击或拖动二维落点（支持方向键与 Shift 微调、回到中心），决定主色最亮处的位置；画布背景的调色盘额外提供「透明」模式。
2. 「透明画布」默认开启（圆外透明、导出 RGBA）；需要圆外底时关闭开关，或在画布背景的调色盘里切到「单色」或「渐变」。
3. 圆点虚线有独立的「圆点虚线」图层，点击即可像其他图层一样设置单色或双色渐变；「内圈装饰」里分别开关「细衬线」与「圆点虚线」：仅保留一项时，该项会自动外撑到原细衬线位置；两项都显示时可用「对调」切换谁在外圈、谁在内圈。开启圆点虚线后，「圆点密度」滑条可在 24–180 点之间调节圆点数量（默认 72 点）。
4. 拖动「圆内柔焦」实时改变导出图的柔化程度；再拖动下方「柔焦起始点」可把柔焦边界从圆周向内移动 0–180 px（0 为「圆周」，此时整圆内部均匀柔焦；内移后外圈保持清晰）。「界面毛玻璃」只改变面板磨砂强度，不写入导出图。
5. 预览区底部工具条可缩放：点击 `−` / `+` 按档位缩放，直接在小图上滚动滚轮以指针位置为锚点连续缩放；缩放大于 100% 后按住拖动可平移查看，`适应` 按钮或键盘 `0` / `Home` 复位。聚焦预览框后也可用 `+` / `-` 与方向键操作。
6. 在右侧选择风格预设、随机配色与导出尺寸（128 起，最大 4096），点击「导出 PNG」或按 `Ctrl / ⌘ + Enter` 下载。

## 双色渐变说明

每个图层的渐变独立保存在 `gradients.<layer>` 中，未开启时使用该图层原来的单色，默认渲染与原脚本保持逐像素一致。开启后主色为高亮色（`t = 0`），辅色为渐隐色（`t = 1`），坐标统一使用整张 1024 基准画布的归一化坐标 `[0, 1] × [0, 1]`，前端 Canvas 与服务端 NumPy 使用同一套数学定义。

| 渐变花纹 | 进度 `t` 定义 | 方向角 | 高亮位置 | 视觉效果 |
| --- | --- | --- | --- | --- |
| `linear` 线性 | `t = |s| / L`，`s` 为像素相对高亮点在方向向量上的投影，`L` 为画布四角最大投影距离 | 0–360°（0° 向上、90° 向右、180° 向下、顺时针） | 决定亮带中心/中心线位置 | 主色亮带经过高亮位置，沿方向角向两侧渐隐为辅色 |
| `radial` 径向 | `t = 到高亮点距离 / 画布四角最远距离` | 不适用（UI 自动隐藏方向滑条） | 光晕圆心 | 以高亮位置为中心的主色光晕向外扩散到辅色 |
| `conic` 锥形 | `t = 像素方向与方向角夹角 / π`（0 同向、π 反向） | 决定主色亮部朝向 | 旋光中心 | 围绕高亮位置对称旋转，沿方向角亮部为主色、反向为暗部辅色，无接缝 |
| `stripes` 斜纹 | `t` 为 `s` 的三角波，周期 `STRIPE_PERIOD = 0.24`（画布归一化边长） | 控制条纹延伸方向 | 主色亮带经过高亮位置 | 沿方向角重复排布柔和的双色条纹 |

- **渐变方向**：`angle` 取 0–360° 的整数，采用 CSS 线性渐变角度约定（0° 指向正上，90° 指向正右，顺时针增加）。径向不受方向角影响，界面会隐藏该滑条。
- **高亮位置**：`focusX`、`focusY` 取 0–1（界面显示为百分比），例如 `(0.5, 0.5)` 为中心、`(0.2, 0.3)` 为左上偏内。二维方盘支持点击/拖动定位，聚焦后方向键每次移动 5%，`Shift + 方向键` 移动 1%，「回到中心」恢复 `(0.5, 0.5)`。
- **双色槽**：主色仍写入该图层原有字段（如 `base`），辅色写入 `gradients.base.color2`。切换回单色时不会丢失辅色设置，再次切回渐变可继续使用。
- **预设与随机**：每个图层都支持独立的单色与双色渐变，包括圆点虚线。点击任意风格预设会把六个图层恢复为单色并关闭所有渐变（预设内圆点初始与细衬线同色）；「随机一组协调配色」保留当前开启的渐变花纹、方向与高亮位置，并按新主色自动生成协调的辅色（圆点会生成与细衬线错开的独立色相）。
- **导出与预览**：Canvas 实时预览与服务端 `/api/render` 都支持全部六个图层（含背景、细衬线、独立圆点颜色/渐变、柔焦与柔焦起始点组合）。1024px 实测预览与服务端导出的最大通道误差 ≤ 2/255（仅浮点与取整差异），4096px 六层全渐变导出约 2 秒。

## 模糊效果说明

| 控件 | 范围 | 作用范围 | 是否写入导出图 |
| --- | --- | --- | --- |
| 圆内柔焦 | 0–28 px（1024 基准画布，按输出尺寸等比缩放） | 外圆内部、柔焦起始点以内的图层 | ✅ 是，Flask 导出时用 Pillow 高斯模糊重新计算 |
| 柔焦起始点 | 0–180 px（1024 基准画布，从外圆周向内移动的距离） | 调整柔焦生效边界：`起始半径 = 504 − 内移量`，起始半径以内完整柔焦，向外 10 px 平滑过渡到清晰 | ✅ 是，Canvas 预览与服务端按同一径向权重合成 |
| 界面毛玻璃 | 0–18–32 px | 三块面板的 `backdrop-filter` 与背景透明度 | ❌ 否，仅界面效果 |

「圆内柔焦」先在整张圆底图上合成中心、粗环、细线，再整体模糊并按 `R = 504` 的外圆轮廓裁切，所以外轮廓不会发虚、透明边不会出现黑边。默认柔焦起始点为 0（即圆周），整圆内部直接使用模糊结果，保持与初始实现一致；内移起始点后，先铺清晰图层，再按 `起始半径 → 起始半径 + 10` 的 smoothstep 径向遮罩叠加模糊层，外圈环与圆底因此保持清晰。`blur = 0` 时起始点不产生视觉变化。

## API

### `GET /api/health`

```json
{ "status": "ok", "service": "huan-ke-avatar-studio" }
```

### `POST /api/render`

请求头 `Content-Type: application/json`，返回 `image/png`（附件下载）。未传的字段回落为默认「墨藏青」。

```json
{
  "background": "#000000",
  "base": "#05132E",
  "ring": "#FFFFFF",
  "line": "#F0C84A",
  "dot": "#F0C84A",
  "center": "#05132E",
  "transparent": true,
  "showLine": true,
  "showDot": false,
  "swapOrnaments": false,
  "dotCount": 72,
  "blur": 0,
  "blurStart": 0,
  "size": 1024,
  "gradients": {
    "background": { "enabled": false, "color2": "#000000", "pattern": "linear", "angle": 135, "focusX": 0.5, "focusY": 0.5 },
    "base": { "enabled": false, "color2": "#05132E", "pattern": "linear", "angle": 135, "focusX": 0.5, "focusY": 0.5 },
    "ring": { "enabled": false, "color2": "#FFFFFF", "pattern": "linear", "angle": 135, "focusX": 0.5, "focusY": 0.5 },
    "line": { "enabled": false, "color2": "#F0C84A", "pattern": "linear", "angle": 135, "focusX": 0.5, "focusY": 0.5 },
    "dot": { "enabled": false, "color2": "#F0C84A", "pattern": "linear", "angle": 135, "focusX": 0.5, "focusY": 0.5 },
    "center": { "enabled": false, "color2": "#05132E", "pattern": "linear", "angle": 135, "focusX": 0.5, "focusY": 0.5 }
  }
}
```

| 字段 | 类型 | 取值 | 说明 |
| --- | --- | --- | --- |
| `background` | string | `#RRGGBB` | 圆外背景色，`transparent=true` 时不参与合成 |
| `base` | string | `#RRGGBB` | 圆底（含外沿细边与环间窄带） |
| `ring` | string | `#RRGGBB` | 粗环（R 478–500） |
| `line` | string | `#RRGGBB` | 细衬线颜色；默认占据 R 462–466 |
| `dot` | string | `#RRGGBB` | 圆点虚线独立颜色；省略时自动沿用 `line`，兼容旧请求 |
| `center` | string | `#RRGGBB` | 中心圆底（r < 462） |
| `transparent` | boolean | `true` / `false` | 是否导出透明四角；**默认 `true`** |
| `showLine` | boolean | `true` / `false` | 是否显示细衬线实线；默认 `true` |
| `showDot` | boolean | `true` / `false` | 是否显示圆点虚线；默认 `false` |
| `swapOrnaments` | boolean | `true` / `false` | 两项都显示时是否对调内外位置；默认 `false`。仅一项可见时无论该值如何都自动占外圈 R 464 |
| `dotCount` | integer | `24`–`180` | 圆点虚线的圆点数量；默认 `72` |
| `blur` | number | `0`–`32` | 圆内柔焦半径（1024 基准 px，随尺寸缩放） |
| `blurStart` | number | `0`–`180` | 柔焦起始点从外圆周向内移动的距离（1024 基准 px）；默认 `0`（圆周） |
| `size` | integer | `128`–`4096` | 输出边长；界面提供 128 / 256 / 512 / 1024 / 2048 / 4096 六档 |
| `gradients` | object | 可缺省 | 按图层组织的双色渐变配置，接受 `background` / `base` / `ring` / `line` / `dot` / `center` 六个键；缺省时全部关闭并使用单色。每个图层可只传部分字段，未传字段自动补齐。兼容旧请求：省略 `dot` 颜色时圆点沿用 `line`；省略 `gradients.dot` 但传入 `gradients.line` 时圆点沿用细衬线渐变；显式传入 `dot` 颜色时圆点不再跟随细衬线渐变。 |
| `gradients.<layer>.enabled` | boolean | `true` / `false` | 是否启用该图层双色渐变；默认 `false` |
| `gradients.<layer>.color2` | string | `#RRGGBB` | 辅色（渐隐色）；默认等于该图层默认主色（圆点未传 `color2` 时等于 `dot`） |
| `gradients.<layer>.pattern` | string | `linear` / `radial` / `conic` / `stripes` | 渐变花纹；默认 `linear` |
| `gradients.<layer>.angle` | number | `0`–`360` | 渐变方向角（0° 向上、90° 向右）；默认 `135`；径向不使用 |
| `gradients.<layer>.focusX` | number | `0`–`1` | 高亮位置横坐标（0 左、1 右）；默认 `0.5` |
| `gradients.<layer>.focusY` | number | `0`–`1` | 高亮位置纵坐标（0 上、1 下）；默认 `0.5` |

错误时返回对应状态码与 JSON：

```json
{ "error": "base 不是有效的十六进制颜色（示例：#05132E）" }
```

- `400` 配置或 JSON 非法；`404` 接口不存在；`405` 方法不允许；`413` 请求体超过 64 KB；`500` 服务端异常。
- 未知字段会被拒绝，避免拼写错误被静默忽略。
- PowerShell 调用示例：

```powershell
$body = @{ base = '#05132E'; ring = '#FFFFFF'; line = '#22D3EE'; center = '#05132E'; size = 1024 } | ConvertTo-Json
Invoke-WebRequest -Uri 'http://127.0.0.1:5000/api/render' -Method Post -ContentType 'application/json' -Body $body -OutFile 'avatar.png'
```

## 与 `generate_demo.py` 的关系

- 原脚本 `generate_demo.py` **保持原样**，仍可独立运行，作为算法基准。
- 新核心 [`avatar_core.py`](./avatar_core.py) 沿用同一套几何常量（`SIZE=1024`、`R_EDGE=504`、粗环 `478–500`、细线 `462–466`）与解析覆盖率合成方式，并把「中心圆底」拆成独立图层。
- 当六层取默认值（`dot=line`）、`showLine=true`、`showDot=false`、`blur=0` 且 `gradients` 全部关闭时，圆内像素与原脚本**逐像素完全一致**（`tests/test_avatar_core.py` 对全部 10 套预设的实心/透明模式做了 `np.array_equal` 对比；默认透明稿对齐原脚本 `--transparent`，显式 `transparent=false` 对齐实心稿）。
- 双色渐变是独立叠加层：开启后解析计算每个像素的归一化渐变进度 `t`，再按 0 = 主色、1 = 辅色做 sRGB 线性通道插值；当辅色等于主色时渲染结果与单色逐像素一致。
- 圆点虚线为独立可选的解析圆点层：默认 72 个直径 5px 的圆点沿中心线等距分布（可用 `dotCount` 在 24–180 之间调节），使用独立的 `dot` 颜色与 `gradients.dot` 渐变，不再依赖细衬线配色。外圈槽位中心线 `R=464`（原细衬线位），内圈中心线 `R=452`（外圈向内收 4px 线宽 + 8px 间距）。
- 前端 Canvas 只是实时预览；最终 PNG 由 Flask 服务端用 NumPy 解析覆盖率重新计算。默认配置下 Canvas 预览与服务端 PNG 的最大通道误差为 1/255；双色渐变下 1024px 实测最大通道误差 ≤ 2/255。

## 项目结构

```text
.
├── app.py                    # Flask 入口、页面、/api/render 与同源 CSP 响应头
├── avatar_core.py            # 渲染核心：预设、校验、解析覆盖率、双色渐变、柔焦、圆点虚线、PNG 编码
├── generate_demo.py          # 原始参考脚本（未改动）
├── templates/
│   └── index.html            # 单页工作台、内联 SVG 图标、调色盘浮层（单色/渐变/透明）、自绘滚动条与缩放工具条
├── static/
│   ├── css/style.css         # 全部样式：玻璃面板、圆角 token、自绘滚动条、缩放工具条、渐变设置面板、响应式
│   ├── js/color.js           # 颜色转换、对比度、强调色与氛围色
│   ├── js/avatar.js          # Canvas 同构预览（含六层单色/双色渐变、独立圆点配色、柔焦、圆点虚线与内外对调）
│   ├── js/app.js             # 状态、调色盘、渐变花纹/方向/高亮位置、预设、导出、装饰开关、滚动指示器、预览缩放/平移
│   └── favicon.svg
├── docs/
│   └── nested-radius-audit.md # 嵌套圆角规则、修改前后对比（R / 描边 / 内间距 / r）
├── tests/
│   ├── test_avatar_core.py   # 像素一致性、六层取色、圆点独立配色/渐变与旧配置兼容、透明通道、装饰开关/对调、柔焦、尺寸、配置校验
│   └── test_app.py           # 页面节点、离线资源扫描、CSP、健康检查、小尺寸 PNG 导出、渐变/圆点接口、错误与限制
├── requirements.txt
├── requirements-dev.txt
└── pytest.ini
```

## 测试与自检

```powershell
# 安装测试依赖
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# 运行全部测试
.\.venv\Scripts\python.exe -m pytest

# 编译自检（当前平台，不做交叉编译）
.\.venv\Scripts\python.exe -m compileall -q app.py avatar_core.py generate_demo.py tests
```

当前测试覆盖 141 项（以实际 pytest 运行结果为准）：10 套预设 × 实心/透明逐像素对比、默认透明稿一致性、六层独立取色、圆点虚线独立颜色与渐变、旧配置 `dot`/`gradients.dot` 兼容迁移、六层双色渐变、四种渐变花纹/方向/高亮位置、渐变与默认逐像素一致性、透明通道、圆点虚线开关与单独外撑/内外对调、圆点密度调节、柔焦对称与轮廓保持、柔焦起始点内移、128–4096 尺寸导出与 128px 细线抗锯齿、4096 渐变渲染、页面关键节点、离线资源扫描与 CSP、配置校验、Flask 导出与错误处理。

## 设计备注

- 页面无外部字体、脚本、样式或图标请求：CSS / JS / SVG / favicon 均由 Flask 同源提供，字体使用系统字体栈；响应头 `Content-Security-Policy` 将 `default-src`、`script-src`、`style-src`、`font-src`、`connect-src` 等全部限制为 `'self'`，适合隔离内网/离线环境。
- 预设与图层元数据由后端 `client_config()` 通过 `<script type="application/json">` 注入，前后端只维护一份。
- 本地状态保存在 `localStorage` 的 `ring-atelier:state:v2` 键中（v2 起默认透明画布开启，旧 v1 键不再读取；旧版保存的状态缺少 `gradients` 时自动补齐为全部关闭，不影响原有单色配置；旧状态缺少独立 `dot` 时自动沿用 `line` 颜色，若当时启用了 `gradients.line` 则圆点同步继承该渐变，保持旧稿外观）；「重置」会恢复墨藏青、全部渐变为单色、透明画布开启、细衬线显示、圆点虚线隐藏、未对调、72 点密度、0 px 柔焦、柔焦起始点位于圆周（0）、18 px 毛玻璃与 1024 输出。
- 渐变预览使用 Canvas 原生 `linearGradient` / `radialGradient` / `conicGradient` 与多停靠点线性渐变模拟斜纹，服务端使用广播数组解析计算；锥形渐变在极老浏览器缺少 `createConicGradient` 时会降级为线性预览，但服务端导出的 PNG 始终正确。调色盘浮层自身隐藏原生滚动条（内容超出视口时仍可滚轮/触摸滑动），保持圆角轮廓完整。
- 在暂不支持 Canvas 2D `ctx.filter` 的旧浏览器里，预览可能不显示柔焦，但导出 PNG 仍由服务端正确生成。
- 侧栏滚动指示器根据 `scrollHeight / clientHeight / scrollTop` 计算滑块比例与位置，轨道 `top / bottom: 24px` 完全避开面板圆角，`≤ 1220px` 中屏双栏布局下自动隐藏；键盘与滚轮滚动保持原生行为。
- 嵌套圆角以 `d = 描边 + 内间距` 和父半径 `R` 分段计算，独立胶囊、圆形图形与非等距角保留自身形状约束；完整审计表见 [`docs/nested-radius-audit.md`](./docs/nested-radius-audit.md)。
- 界面仅使用本地系统字体栈；如需固定品牌字体，可在 `static/css/style.css` 的 `--font-serif` / `--font-sans` 中替换。