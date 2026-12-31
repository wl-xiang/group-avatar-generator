"""群头像圆形打底的渲染核心。

几何、配色表与解析覆盖率算法均来自 ``generate_demo.py``，在此基础上把
原先写死的三层配色拆成六个可独立设置的图层，并增加可选的圆内高斯柔焦：

* 画布背景（圆外区域，默认透明）
* 圆底（R 504 的整圆底色，同时构成最外细边与粗环之间的窄带）
* 粗环（默认 R 478–500；可显隐，环内沿 = 462 + ringGap、外沿 = 内沿 + ringWidth，
  ringWidth 不得细于细衬线 4px，且 ringGap + ringWidth ≤ 42）
* 细衬线与圆点虚线（独立配色、可独立开关；粗环显示时默认占据外圈 R 464
  与内圈 R 452 中心线，仅一项时自动外撑到外圈；粗环隐藏时整体向外延展：
  最外侧装饰外缘对齐到粗环外沿且不低于 R464，内圈再向内退一个节距；
  可通过 ``ornamentGap`` 显式指定最外侧装饰中心线到 Logo 边缘的距离，
  细衬线与圆点虚线按固定节距同步移动）
* 中心圆底（r < 462，留给 Logo）

每个图层除单色外还支持独立的双色渐变（线性 / 径向 / 锥形 / 放射纹 /
水波纹 / 河流 / 龙卷风 / 云雾），可配置渐变方向角与高亮位置；默认全部关闭。
中心圆底还支持独立的毛玻璃效果（``centerGlass``）：对中心圆底自身填充的
花纹/渐变做高斯柔化后再按圆底轮廓裁切，外圈图层保持清晰。
细衬线与圆点虚线支持对调内外位置；当六个图层取默认值（单色）、且柔焦为 0 时，
圆内像素与原脚本逐像素一致。为了兼容旧配置，省略 ``dot`` 时圆点沿用 ``line``
的颜色；省略 ``gradients.dot`` 而提供 ``gradients.line`` 时圆点沿用细衬线渐变。

可选地，可通过 ``nestWhite`` 开启「嵌套纯白背景」：先在 ``size`` 尺寸下渲染
群头像，再把整张头像居中合成到一张 ``nestSize × nestSize`` 的纯白正方形画布上
（``nestSize`` 省略或为 ``null`` 时默认取 ``size`` 的两倍，且不得小于 ``size``）。
"""
from __future__ import annotations

import copy
import math
import re
from typing import Any, Mapping

import numpy as np
from PIL import Image, ImageFilter

# ---------------------------------------------------------------------------
# 1. 画布与几何（与 generate_demo.py 完全一致）
# ---------------------------------------------------------------------------
SIZE = 1024
CENTER = 512.0
R_EDGE = 504.0   # 最外底色细边外沿
R_RING_OUT = 500.0   # 粗环外沿
R_RING_IN = 478.0   # 粗环内沿
R_GOLD_OUT = 466.0   # 细衬线外沿
R_GOLD_IN = 462.0   # 细衬线内沿

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

COLOR_KEYS = ("background", "base", "ring", "line", "dot", "center")
BOOLEAN_KEYS = ("transparent", "showRing", "showLine", "showDot", "swapOrnaments", "nestWhite")
INT_KEYS = ("dotCount",)
NUMBER_KEYS = ("blur", "blurStart", "ringWidth", "ringGap", "centerGlass")
CONFIG_KEYS = frozenset((*COLOR_KEYS, *BOOLEAN_KEYS, *INT_KEYS, *NUMBER_KEYS, "ornamentGap", "gradients", "size", "nestSize"))

GRADIENT_KEYS = ("enabled", "color2", "pattern", "angle", "focusX", "focusY")
GRADIENT_PATTERNS = (
    {"id": "linear", "name": "线性", "desc": "线性光带：主色亮带经过高亮位置，沿方向角向两侧渐隐为辅色。", "usesAngle": True},
    {"id": "radial", "name": "径向", "desc": "径向光晕：以高亮位置为中心，主色向外扩散到辅色。", "usesAngle": False},
    {"id": "conic", "name": "锥形", "desc": "锥形旋光：围绕高亮位置，沿方向角在亮部主色与暗部辅色间对称旋转。", "usesAngle": True},
    {"id": "rays", "name": "放射纹", "desc": "放射纹：从高亮位置向外发散的重复双色光束，沿方向角旋转。", "usesAngle": True},
    {"id": "ripple", "name": "水波纹", "desc": "水波纹：以高亮位置为中心，主色与辅色像水面涟漪一样一圈圈向外扩散。", "usesAngle": False},
    {"id": "river", "name": "河流", "desc": "河流：主色汇成一条蜿蜒河道沿方向角流淌，向两侧渐隐为辅色。", "usesAngle": True},
    {"id": "tornado", "name": "龙卷风", "desc": "龙卷风：围绕高亮位置旋转的螺旋风带，主色风臂与辅色交替盘旋。", "usesAngle": True},
    {"id": "clouds", "name": "云雾", "desc": "云雾：多组柔和波纹叠加成的云海色块，主色与辅色自然晕染。", "usesAngle": False},
)
GRADIENT_PATTERN_IDS = tuple(item["id"] for item in GRADIENT_PATTERNS)
PROCEDURAL_GRADIENT_PATTERNS = ("ripple", "river", "tornado", "clouds")
GRADIENT_ANGLE_MIN = 0.0
GRADIENT_ANGLE_MAX = 360.0
GRADIENT_FOCUS_MIN = 0.0
GRADIENT_FOCUS_MAX = 1.0
RAY_COUNT = 12.0       # 放射纹：绕高亮位置一整圈的主色光束数量
RIPPLE_PERIOD = 0.16   # 水波纹：相邻主色环之间的归一化径向周期
RIVER_WIDTH = 0.24     # 河流：河道半宽（归一化坐标）
RIVER_WAVE1 = 0.72     # 河流：主弯曲波长
RIVER_AMP1 = 0.11      # 河流：主弯曲振幅
RIVER_WAVE2 = 0.31     # 河流：次弯曲波长
RIVER_AMP2 = 0.04      # 河流：次弯曲振幅
RIVER_PHASE2 = 1.3     # 河流：次弯曲相位
TORNADO_ARMS = 3.0     # 龙卷风：螺旋风臂数量
TORNADO_PITCH = 0.18   # 龙卷风：相邻风臂的归一化径向周期

SIZE_MIN = 16
SIZE_MAX = 1024
BLUR_MIN = 0.0
BLUR_MAX = 32.0
BLUR_START_MIN = 0.0
BLUR_START_MAX = 180.0
BLUR_START_FEATHER = 10.0   # 柔焦起始点外侧的光学过渡带（1024 基准 px）
CENTER_GLASS_MIN = 0.0
CENTER_GLASS_MAX = 32.0     # 中心圆底毛玻璃柔化半径上限（1024 基准 px）
SIZE_OPTIONS = (48, 128, 256, 512, 1024)
# 嵌套纯白背景：白底正方形边长必须不小于头像尺寸，默认取头像尺寸的 2 倍。
NEST_SIZE_FACTOR = 2
NEST_SIZE_MAX = 4096
GLASS_BLUR_DEFAULT = 18
GLASS_BLUR_MAX = 32
AVATAR_BLUR_UI_MAX = 28

# 内圈装饰几何（1024 基准画布，随输出尺寸等比缩放）。
# 外圈槽位即原细衬线位置 R 462–466，中心线 R 464；内圈槽位向内退一个节距。
ORNAMENT_THICKNESS = R_GOLD_OUT - R_GOLD_IN   # 4px 细衬线线宽
ORNAMENT_GAP = 8.0                            # 两圈之间的净间距
ORNAMENT_PITCH = ORNAMENT_THICKNESS + ORNAMENT_GAP
ORNAMENT_OUTER_MID = (R_GOLD_OUT + R_GOLD_IN) / 2.0   # 464：原细衬线中心线
ORNAMENT_INNER_MID = ORNAMENT_OUTER_MID - ORNAMENT_PITCH  # 452
DOT_COUNT = 72
DOT_COUNT_MIN = 24
DOT_COUNT_MAX = 180
DOT_DIAMETER = 5.0
ORNAMENT_LOGO_GAP_DEFAULT = ORNAMENT_OUTER_MID - R_GOLD_IN  # 2：默认外圈中心线到 Logo 边缘的距离
ORNAMENT_GAP_MIN = 0.0
ORNAMENT_GAP_MAX = (R_EDGE - R_GOLD_IN) - max(ORNAMENT_THICKNESS, DOT_DIAMETER) / 2.0  # 39.5：圆点虚线外沿贴到 R_EDGE

# 粗环几何（1024 基准画布，随输出尺寸等比缩放）。
# 默认：内沿 478、外沿 500，与原始脚本完全一致；环内沿到中心圆底边缘（R=462）的距离为 16px。
RING_WIDTH_DEFAULT = R_RING_OUT - R_RING_IN   # 22：粗环粗细默认值
RING_GAP_DEFAULT = R_RING_IN - R_GOLD_IN      # 16：粗环内沿到中心圆底（Logo）边缘的默认距离
RADIAL_BAND = R_EDGE - R_GOLD_IN              # 42：从 Logo 边缘到最外边缘的可用径向带宽
RING_WIDTH_MIN = ORNAMENT_THICKNESS           # 4：粗环不能比细衬线更细
RING_WIDTH_MAX = RADIAL_BAND                  # 42（环距为 0 时占满可用带宽）
RING_GAP_MIN = 0.0
RING_GAP_MAX = RADIAL_BAND - RING_WIDTH_MIN   # 38
RING_OUTER_CLEARANCE = 4.0                    # 默认粗环外沿与 R_EDGE 的留白（504 - 500）

# 几何顺序与 RING_* 命名保持直观：从外到内。
GEOMETRY = {
    "SIZE": SIZE,
    "CENTER": CENTER,
    "R_EDGE": R_EDGE,
    "R_RING_OUT": R_RING_OUT,
    "R_RING_IN": R_RING_IN,
    "RING_WIDTH_DEFAULT": RING_WIDTH_DEFAULT,
    "RING_GAP_DEFAULT": RING_GAP_DEFAULT,
    "RING_WIDTH_MIN": RING_WIDTH_MIN,
    "RING_WIDTH_MAX": RING_WIDTH_MAX,
    "RING_GAP_MIN": RING_GAP_MIN,
    "RING_GAP_MAX": RING_GAP_MAX,
    "RADIAL_BAND": RADIAL_BAND,
    "R_GOLD_OUT": R_GOLD_OUT,
    "R_GOLD_IN": R_GOLD_IN,
    "ORNAMENT_THICKNESS": ORNAMENT_THICKNESS,
    "ORNAMENT_GAP": ORNAMENT_GAP,
    "ORNAMENT_PITCH": ORNAMENT_PITCH,
    "ORNAMENT_OUTER_MID": ORNAMENT_OUTER_MID,
    "ORNAMENT_INNER_MID": ORNAMENT_INNER_MID,
    "ORNAMENT_LOGO_GAP_DEFAULT": ORNAMENT_LOGO_GAP_DEFAULT,
    "ORNAMENT_GAP_MIN": ORNAMENT_GAP_MIN,
    "ORNAMENT_GAP_MAX": ORNAMENT_GAP_MAX,
    "DOT_COUNT": DOT_COUNT,
    "DOT_DIAMETER": DOT_DIAMETER,
    "BLUR_START_FEATHER": BLUR_START_FEATHER,
    "RAY_COUNT": RAY_COUNT,
    "CENTER_GLASS_MIN": CENTER_GLASS_MIN,
    "CENTER_GLASS_MAX": CENTER_GLASS_MAX,
    "RIPPLE_PERIOD": RIPPLE_PERIOD,
    "RIVER_WIDTH": RIVER_WIDTH,
    "TORNADO_ARMS": TORNADO_ARMS,
    "TORNADO_PITCH": TORNADO_PITCH,
}

# ---------------------------------------------------------------------------
# 2. 预设：沿用 generate_demo.py 的 STYLES，拆成六个图层色（圆点默认与细衬线同色）
# ---------------------------------------------------------------------------
def _default_gradients(colors: Mapping[str, str]) -> dict[str, dict[str, Any]]:
    """每个图层默认关闭渐变；辅色先回落到该图层主色，避免空值。"""
    return {
        key: {
            "enabled": False,
            "color2": colors[key],
            "pattern": "linear",
            "angle": 135.0,
            "focusX": 0.5,
            "focusY": 0.5,
        }
        for key in COLOR_KEYS
    }


def _solid_preset(pid, name, base, ring, line, *, bg="#000000", tag=""):
    colors = {
        "background": bg,
        "base": base,
        "ring": ring,
        "line": line,
        "dot": line,
        "center": base,
    }
    return {
        "id": pid,
        "name": name,
        "tag": tag,
        "colors": colors,
        "gradients": _default_gradients(colors),
    }


PRESETS = [
    _solid_preset("ink-navy", "墨藏青", "#05132E", "#FFFFFF", "#F0C84A", tag="确认稿"),
    _solid_preset("navy", "藏蓝", "#0F2E63", "#FFFFFF", "#F0C84A"),
    _solid_preset("deep-navy", "深藏青", "#0A1C46", "#FFFFFF", "#F0C84A"),
    _solid_preset("ink-black", "墨黑", "#20242D", "#FFFFFF", "#F0C84A"),
    _solid_preset("tangerine", "活力橙", "#EE6C16", "#FFFFFF", "#FFFFFF"),
    _solid_preset("violet", "雅致紫", "#703AB8", "#FFFFFF", "#FFFFFF"),
    _solid_preset("electric-blue", "高饱和蓝", "#0B63F6", "#FFFFFF", "#FFFFFF"),
    _solid_preset("tangerine-reverse", "橙白反转", "#FFFFFF", "#EE6C16", "#EE6C16"),
    _solid_preset("violet-reverse", "紫白反转", "#FFFFFF", "#703AB8", "#703AB8"),
    _solid_preset("blue-reverse", "蓝白反转", "#FFFFFF", "#0B63F6", "#0B63F6"),
]

DEFAULT_PRESET_ID = "ink-navy"
DEFAULT_CONFIG: dict[str, Any] = {
    **copy.deepcopy(PRESETS[0]["colors"]),
    "gradients": copy.deepcopy(PRESETS[0]["gradients"]),
    "transparent": True,
    "showRing": True,
    "showLine": True,
    "showDot": False,
    "swapOrnaments": False,
    "dotCount": DOT_COUNT,
    "ringWidth": RING_WIDTH_DEFAULT,
    "ringGap": RING_GAP_DEFAULT,
    "ornamentGap": None,
    "blur": 0,
    "blurStart": 0.0,
    "centerGlass": 0.0,
    "size": SIZE,
    "nestWhite": False,
    "nestSize": None,
}

LAYERS = [
    {"key": "background", "name": "画布背景", "en": "CANVAS", "desc": "圆外区域，可设为透明"},
    {"key": "base", "name": "圆底", "en": "BASE", "desc": "外沿细边与环间留白"},
    {"key": "ring", "name": "粗环", "en": "OUTER RING", "desc": "主视觉粗环，可显隐、调距与调宽"},
    {"key": "line", "name": "细衬线", "en": "HAIRLINE", "desc": "4px 细实线，可独立配色"},
    {"key": "dot", "name": "圆点虚线", "en": "DOT RING", "desc": "沿圆周排布的圆点，独立配色"},
    {"key": "center", "name": "中心圆底", "en": "CORE", "desc": "留给 Logo 的大面积底色"},
]


class ConfigError(ValueError):
    """配置校验失败。消息可直接展示给调用方。"""


_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")


def normalize_hex(value: Any, field: str = "颜色") -> str:
    """把 ``#rrggbb`` / ``rrggbb`` 归一化成大写 ``#RRGGBB``。"""
    if not isinstance(value, str):
        raise ConfigError(f"{field} 必须是 #RRGGBB 格式的字符串")
    match = _HEX_RE.match(value.strip())
    if not match:
        raise ConfigError(f"{field} 不是有效的十六进制颜色（示例：#05132E）")
    return f"#{match.group(1).upper()}"


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    """``#RRGGBB`` → ``(r, g, b)``。"""
    h = normalize_hex(value).lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def preset_to_config(preset_id: str) -> dict[str, Any]:
    """按预设 id 生成完整配置副本。"""
    for preset in PRESETS:
        if preset["id"] == preset_id:
            return {
                **copy.deepcopy(preset["colors"]),
                "gradients": copy.deepcopy(preset["gradients"]),
                "transparent": True,
                "showRing": True,
                "showLine": True,
                "showDot": False,
                "swapOrnaments": False,
                "dotCount": DOT_COUNT,
                "ringWidth": RING_WIDTH_DEFAULT,
                "ringGap": RING_GAP_DEFAULT,
                "ornamentGap": None,
                "blur": 0,
                "blurStart": 0.0,
                "centerGlass": 0.0,
                "size": SIZE,
                "nestWhite": False,
                "nestSize": None,
            }
    raise ConfigError(f"未知预设：{preset_id}")


def _normalize_gradients(raw: Any, defaults: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """校验每个图层的双色渐变配置，未提供的图层/字段自动补齐。"""
    if not isinstance(raw, Mapping):
        raise ConfigError("gradients 必须是按图层名组织的对象")
    unknown_layers = sorted(set(raw) - set(COLOR_KEYS))
    if unknown_layers:
        raise ConfigError(f"gradients 包含未知图层：{', '.join(unknown_layers)}")

    result = copy.deepcopy(dict(defaults))
    for layer_key, entry in raw.items():
        if not isinstance(entry, Mapping):
            raise ConfigError(f"gradients.{layer_key} 必须是对象")
        unknown_fields = sorted(set(entry) - set(GRADIENT_KEYS))
        if unknown_fields:
            raise ConfigError(f"gradients.{layer_key} 包含未知配置项：{', '.join(unknown_fields)}")

        target = result[layer_key]
        prefix = f"gradients.{layer_key}"

        if "enabled" in entry:
            if not isinstance(entry["enabled"], bool):
                raise ConfigError(f"{prefix}.enabled 必须是布尔值")
            target["enabled"] = entry["enabled"]
        if "color2" in entry:
            target["color2"] = normalize_hex(entry["color2"], f"{prefix}.color2")
        if "pattern" in entry:
            pattern = entry["pattern"]
            # 旧配置里的「斜纹」(stripes) 已由「放射纹」(rays) 取代，读取时自动迁移。
            if pattern == "stripes":
                pattern = "rays"
            if pattern not in GRADIENT_PATTERN_IDS:
                raise ConfigError(f"{prefix}.pattern 需为 {' / '.join(GRADIENT_PATTERN_IDS)} 之一")
            target["pattern"] = pattern
        for field, lower, upper in (
            ("angle", GRADIENT_ANGLE_MIN, GRADIENT_ANGLE_MAX),
            ("focusX", GRADIENT_FOCUS_MIN, GRADIENT_FOCUS_MAX),
            ("focusY", GRADIENT_FOCUS_MIN, GRADIENT_FOCUS_MAX),
        ):
            if field not in entry:
                continue
            value = entry[field]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ConfigError(f"{prefix}.{field} 必须是数字")
            if not math.isfinite(float(value)):
                raise ConfigError(f"{prefix}.{field} 必须是有限数字")
            if not lower <= float(value) <= upper:
                raise ConfigError(f"{prefix}.{field} 需在 {lower:g}–{upper:g} 之间")
            target[field] = float(value)
    return result


def normalize_config(raw: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """校验并补全渲染配置，返回全新字典。

    未提供的字段回落到默认预设；未知字段直接报错，避免拼写错误被静默忽略。
    """
    if raw is None:
        raw = {}
    if not isinstance(raw, Mapping):
        raise ConfigError("配置必须是一个 JSON 对象")

    unknown = sorted(set(raw) - CONFIG_KEYS)
    if unknown:
        raise ConfigError(f"未知配置项：{', '.join(unknown)}")

    cfg: dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)

    for key in COLOR_KEYS:
        if key != "dot" and key in raw:
            cfg[key] = normalize_hex(raw[key], key)

    if "dot" in raw:
        cfg["dot"] = normalize_hex(raw["dot"], "dot")
    else:
        # 旧配置没有 dot 字段：圆点沿用细衬线颜色，保持原有渲染结果。
        cfg["dot"] = cfg["line"]

    if "gradients" in raw:
        cfg["gradients"] = _normalize_gradients(raw["gradients"], DEFAULT_CONFIG["gradients"])
        raw_grads = raw["gradients"]
        if "dot" not in raw_grads and "line" in raw_grads and "dot" not in raw:
            # 旧请求只给了细衬线渐变：圆点原本跟随细衬线，迁移为圆点也使用同一渐变。
            cfg["gradients"]["dot"] = copy.deepcopy(cfg["gradients"]["line"])
        elif "dot" not in raw_grads or "color2" not in raw_grads["dot"]:
            cfg["gradients"]["dot"]["color2"] = cfg["dot"]
    else:
        cfg["gradients"]["dot"]["color2"] = cfg["dot"]

    for key in BOOLEAN_KEYS:
        if key in raw:
            if not isinstance(raw[key], bool):
                raise ConfigError(f"{key} 必须是布尔值")
            cfg[key] = raw[key]

    if "size" in raw:
        size = raw["size"]
        if isinstance(size, bool) or not isinstance(size, int):
            raise ConfigError("size 必须是整数")
        if not SIZE_MIN <= size <= SIZE_MAX:
            raise ConfigError(f"size 需在 {SIZE_MIN}–{SIZE_MAX} 之间")
        cfg["size"] = size

    # 嵌套纯白背景尺寸：省略或 null 表示自动跟随输出尺寸的 2 倍。
    nest_raw = raw.get("nestSize")
    if nest_raw is None:
        cfg["nestSize"] = cfg["size"] * NEST_SIZE_FACTOR
    else:
        if isinstance(nest_raw, bool) or not isinstance(nest_raw, int):
            raise ConfigError("nestSize 必须是整数")
        if nest_raw < cfg["size"]:
            raise ConfigError(f"nestSize 不能小于输出尺寸 size（当前 size={cfg['size']}）")
        if nest_raw > NEST_SIZE_MAX:
            raise ConfigError(f"nestSize 需在 {cfg['size']}–{NEST_SIZE_MAX} 之间")
        cfg["nestSize"] = nest_raw

    if "dotCount" in raw:
        count = raw["dotCount"]
        if isinstance(count, bool) or not isinstance(count, int):
            raise ConfigError("dotCount 必须是整数")
        if not DOT_COUNT_MIN <= count <= DOT_COUNT_MAX:
            raise ConfigError(f"dotCount 需在 {DOT_COUNT_MIN}–{DOT_COUNT_MAX} 之间")
        cfg["dotCount"] = count

    for key, lower, upper in (
        ("blur", BLUR_MIN, BLUR_MAX),
        ("blurStart", BLUR_START_MIN, BLUR_START_MAX),
        ("ringWidth", RING_WIDTH_MIN, RING_WIDTH_MAX),
        ("ringGap", RING_GAP_MIN, RING_GAP_MAX),
        ("centerGlass", CENTER_GLASS_MIN, CENTER_GLASS_MAX),
    ):
        if key not in raw:
            continue
        value = raw[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ConfigError(f"{key} 必须是数字")
        if not math.isfinite(float(value)):
            raise ConfigError(f"{key} 必须是有限数字")
        if not lower <= float(value) <= upper:
            raise ConfigError(f"{key} 需在 {lower:g}–{upper:g} 之间")
        cfg[key] = float(value)

    if cfg["ringGap"] + cfg["ringWidth"] > RADIAL_BAND + 1e-9:
        raise ConfigError(
            f"ringWidth 与 ringGap 之和不能超过 {RADIAL_BAND:g}"
            f"（当前 {cfg['ringWidth']:g} + {cfg['ringGap']:g} = {cfg['ringWidth'] + cfg['ringGap']:g}）"
        )

    if "ornamentGap" in raw:
        gap = raw["ornamentGap"]
        if gap is None:
            cfg["ornamentGap"] = None
        else:
            if isinstance(gap, bool) or not isinstance(gap, (int, float)):
                raise ConfigError("ornamentGap 必须是数字或 null")
            if not math.isfinite(float(gap)):
                raise ConfigError("ornamentGap 必须是有限数字")
            if not ORNAMENT_GAP_MIN <= float(gap) <= ORNAMENT_GAP_MAX:
                raise ConfigError(f"ornamentGap 需在 {ORNAMENT_GAP_MIN:g}–{ORNAMENT_GAP_MAX:g} 之间")
            cfg["ornamentGap"] = float(gap)

    return cfg


def ring_radii(cfg: Mapping[str, Any]) -> tuple[float, float]:
    """返回粗环的 (内沿半径, 外沿半径)，1024 基准 px。

    内沿 = 中心圆底（Logo）边缘 R_GOLD_IN + ringGap；
    外沿 = 内沿 + ringWidth。默认值得到 (478, 500)。
    """
    inner = R_GOLD_IN + float(cfg.get("ringGap", RING_GAP_DEFAULT))
    outer = inner + float(cfg.get("ringWidth", RING_WIDTH_DEFAULT))
    return inner, outer


# ---------------------------------------------------------------------------
# 3. 解析覆盖率渲染
# ---------------------------------------------------------------------------
def disk_cover(r: np.ndarray, radius: float) -> np.ndarray:
    """r <= radius 的像素覆盖率：边界处 1px 线性过渡（解析抗锯齿）。"""
    return np.clip(radius - r + 0.5, 0.0, 1.0)


def ring_cover(r: np.ndarray, r_in: float, r_out: float) -> np.ndarray:
    """r_in <= r <= r_out 的圆环覆盖率。"""
    return np.clip(r - r_in + 0.5, 0.0, 1.0) * np.clip(r_out - r + 0.5, 0.0, 1.0)


def _blend_inplace(img: np.ndarray, color: tuple[int, int, int], cov: np.ndarray) -> None:
    """把 ``color`` 按覆盖率 ``cov`` 叠到 ``img`` 上（逐通道原地计算，省内存）。"""
    inv = 1.0 - cov
    for channel in range(3):
        band = img[..., channel]
        band *= inv
        band += np.float32(color[channel] * cov) if img.dtype == np.float32 else color[channel] * cov


def _gradient_scalar(
    pattern: str,
    grad: Mapping[str, Any],
    u: np.ndarray,
    v: np.ndarray,
    dtype: type,
) -> np.ndarray:
    """计算归一化渐变进度 t（0 = 主色/高亮，1 = 辅色），形状为 (len(v), len(u))。

    坐标系为整个 1024 基准画布的归一化坐标 [0, 1] × [0, 1]；
    ``angle`` 沿用 CSS 线性渐变约定：0° 向上、90° 向右、180° 向下。
    八种花纹与前端 Canvas 预览保持同一数学定义。
    """
    angle = math.radians(float(grad["angle"]))
    vx = dtype(math.sin(angle))
    vy = dtype(-math.cos(angle))
    fx = float(grad["focusX"])
    fy = float(grad["focusY"])
    dx = u[None, :] - dtype(fx)
    dy = v[:, None] - dtype(fy)
    zero = dtype(0.0)
    one = dtype(1.0)

    if pattern == "radial":
        dist = np.sqrt(dx * dx + dy * dy)
        extent = max(math.hypot(cx - fx, cy - fy) for cx, cy in ((0, 0), (1, 0), (0, 1), (1, 1)))
        return np.clip(dist / dtype(max(extent, 1e-6)), zero, one).astype(dtype, copy=False)

    if pattern == "conic":
        s = dx * vx + dy * vy
        dist = np.sqrt(dx * dx + dy * dy)
        denom = np.maximum(dist, dtype(1e-12))
        cos_val = np.clip(s / denom, -1.0, 1.0)
        t = np.arccos(cos_val) * dtype(1.0 / math.pi)
        t = np.where(dist > dtype(1e-9), t, zero)
        return t.astype(dtype, copy=False)

    if pattern == "rays":
        dist = np.sqrt(dx * dx + dy * dy)
        # 主色光束沿方向角向外辐射：0° 向上、90° 向右（与线性/河流方向角一致）。
        theta = np.arctan2(dy, dx) - dtype(angle) + dtype(math.pi / 2.0)
        phase = dtype(RAY_COUNT) * theta / dtype(2.0 * math.pi)
        frac = phase - np.floor(phase)
        t = np.where(frac <= 0.5, frac * 2.0, (1.0 - frac) * 2.0)
        t = np.where(dist > dtype(1e-9), t, zero)
        return t.astype(dtype, copy=False)

    s = dx * vx + dy * vy
    if pattern == "ripple":
        dist = np.sqrt(dx * dx + dy * dy)
        wave = np.cos(dtype(2.0 * math.pi) * dist / dtype(RIPPLE_PERIOD))
        return np.clip(dtype(0.5) - dtype(0.5) * wave, zero, one).astype(dtype, copy=False)

    if pattern == "river":
        q = dx * dtype(-vy) + dy * dtype(vx)
        meander = (
            dtype(RIVER_AMP1) * np.sin(dtype(2.0 * math.pi) * s / dtype(RIVER_WAVE1))
            + dtype(RIVER_AMP2) * np.sin(
                dtype(2.0 * math.pi) * s / dtype(RIVER_WAVE2) + dtype(RIVER_PHASE2)
            )
        )
        width = np.clip(np.abs(q - meander) / dtype(RIVER_WIDTH), zero, one)
        return (width * width * (dtype(3.0) - dtype(2.0) * width)).astype(dtype, copy=False)

    if pattern == "tornado":
        dist = np.sqrt(dx * dx + dy * dy)
        theta = np.arctan2(dy, dx) + dtype(angle)
        phase = dtype(TORNADO_ARMS) * theta / dtype(2.0 * math.pi) + dist / dtype(TORNADO_PITCH)
        wave = np.cos(dtype(2.0 * math.pi) * phase)
        return np.clip(dtype(0.5) - dtype(0.5) * wave, zero, one).astype(dtype, copy=False)

    if pattern == "clouds":
        w1 = np.sin(dtype(2.0 * math.pi) * (dtype(1.4) * dx + dtype(0.8) * dy) + dtype(1.0))
        w2 = np.sin(dtype(2.0 * math.pi) * (dtype(-0.9) * dx + dtype(1.7) * dy) + dtype(2.3))
        w3 = np.cos(dtype(2.0 * math.pi) * (dtype(2.3) * dx + dtype(0.4) * dy) - dtype(0.7))
        n = (w1 + w2 + dtype(0.6) * w3) / dtype(2.6)
        return np.clip(dtype(0.5) + dtype(0.65) * n, zero, one).astype(dtype, copy=False)

    # linear：以高亮位置为中心、沿方向角对称的线性光带。
    extent = max(
        abs((cx - fx) * float(vx) + (cy - fy) * float(vy))
        for cx, cy in ((0, 0), (1, 0), (0, 1), (1, 1))
    )
    return np.clip(np.abs(s) / dtype(max(extent, 1e-6)), zero, one).astype(dtype, copy=False)


def _fill_gradient_inplace(
    img: np.ndarray,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
    t: np.ndarray,
) -> None:
    """用双色渐变铺满 ``img`` 的 RGB 通道。"""
    for channel in range(3):
        delta = color_b[channel] - color_a[channel]
        if delta == 0:
            img[..., channel] = color_a[channel]
        else:
            img[..., channel] = color_a[channel] + delta * t


def _blend_gradient_inplace(
    img: np.ndarray,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
    t: np.ndarray,
    cov: np.ndarray,
) -> None:
    """把双色渐变按覆盖率 ``cov`` 叠到 ``img`` 上（逐通道原地计算）。"""
    inv = 1.0 - cov
    for channel in range(3):
        band = img[..., channel]
        band *= inv
        delta = color_b[channel] - color_a[channel]
        source = color_a[channel] + delta * t if delta != 0 else color_a[channel]
        band += source * cov


def _axis(size: int, center: float, scale: float, dtype: type) -> np.ndarray:
    return ((np.arange(size, dtype=dtype) + dtype(0.5) - dtype(center)) / dtype(scale)).astype(dtype, copy=False)


def ornament_slots(cfg: Mapping[str, Any]) -> dict[str, float | None]:
    """返回细衬线与圆点虚线各自的中心线半径（1024 基准 px）。

    粗环显示时：可见装饰占据外圈（原细衬线位 R=464）与内圈（R=452）；
    粗环隐藏时：内圈装饰整体向外延展，最外侧装饰的外缘对齐到粗环的
    外沿 ``ring_out``（且不低于原外圈中心线 R=464），内圈再向内退一个节距。
    只显示一项时它始终占最外槽位；两项都显示时按 ``swapOrnaments`` 决定内外。
    若配置了显式 ``ornamentGap``（最外侧装饰中心线到 Logo 边缘 R462 的距离），
    则无论粗环显隐都按该距离定位外圈，内圈同步向内退一个节距；省略或为
    ``null`` 时沿用上述自动规则（默认与旧渲染逐像素一致）。
    """
    visible: list[str] = []
    if cfg.get("showLine", True):
        visible.append("line")
    if cfg.get("showDot", False):
        visible.append("dot")
    if cfg.get("swapOrnaments", False):
        visible.reverse()

    explicit_gap = cfg.get("ornamentGap")
    if explicit_gap is not None:
        outer_mid = R_GOLD_IN + float(explicit_gap)
        inner_mid = outer_mid - ORNAMENT_PITCH
    elif cfg.get("showRing", True):
        outer_mid, inner_mid = ORNAMENT_OUTER_MID, ORNAMENT_INNER_MID
    else:
        _, ring_out = ring_radii(cfg)
        ornament_half = max(ORNAMENT_THICKNESS, DOT_DIAMETER) / 2.0
        outer_mid = max(ORNAMENT_OUTER_MID, ring_out - ornament_half)
        inner_mid = outer_mid - ORNAMENT_PITCH

    slots: dict[str, float | None] = {"line": None, "dot": None}
    for index, key in enumerate(visible):
        slots[key] = outer_mid if index == 0 else inner_mid
    return slots


def _draw_dot_ring(
    img: np.ndarray,
    size: int,
    center: float,
    scale: float,
    radius: float,
    color: tuple[int, int, int],
    dtype: type,
    count: int,
    *,
    gradient: Mapping[str, Any] | None = None,
    color2: tuple[int, int, int] | None = None,
    u: np.ndarray | None = None,
    v: np.ndarray | None = None,
) -> None:
    """沿半径 ``radius`` 的圆周绘制 ``count`` 个等距解析圆点（圆点虚线）。

    每个点按解析覆盖率叠到局部像素窗口，避免在 4096 尺寸下构造整张
    临时覆盖率矩阵；圆点使用独立的 ``dot`` 颜色与 ``gradients.dot`` 渐变。
    """
    dot_radius = DOT_DIAMETER / 2.0
    extent_px = (dot_radius + 0.5) * scale
    pixel_dtype = np.float32 if dtype is np.float32 else np.float64
    rgb = (np.float32(color[0]), np.float32(color[1]), np.float32(color[2])) if pixel_dtype is np.float32 else color
    use_gradient = gradient is not None and color2 is not None and u is not None and v is not None

    for index in range(count):
        angle = (2.0 * math.pi * index) / count
        px = center + radius * math.cos(angle) * scale
        py = center + radius * math.sin(angle) * scale

        x0 = max(0, int(math.floor(px - extent_px - 1.0)))
        x1 = min(size, int(math.ceil(px + extent_px + 1.0)))
        y0 = max(0, int(math.floor(py - extent_px - 1.0)))
        y1 = min(size, int(math.ceil(py + extent_px + 1.0)))
        if x0 >= x1 or y0 >= y1:
            continue

        xs = (np.arange(x0, x1, dtype=pixel_dtype) + pixel_dtype(0.5) - pixel_dtype(px)) / pixel_dtype(scale)
        ys = (np.arange(y0, y1, dtype=pixel_dtype) + pixel_dtype(0.5) - pixel_dtype(py)) / pixel_dtype(scale)
        dist = np.sqrt(xs[None, :] ** 2 + ys[:, None] ** 2)
        cov = np.clip(dot_radius - dist + 0.5, 0.0, 1.0).astype(pixel_dtype, copy=False)

        region = img[y0:y1, x0:x1, :]
        if use_gradient:
            t = _gradient_scalar(gradient["pattern"], gradient, u[x0:x1], v[y0:y1], pixel_dtype)
            _blend_gradient_inplace(region, color, color2, t, cov)
            continue

        inv = 1.0 - cov
        for channel in range(3):
            band = region[..., channel]
            band *= inv
            band += rgb[channel] * cov


def _layers_image(size: int, cfg: Mapping[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """返回 (圆内图层 RGB 浮点数组, 外圆 alpha 覆盖率, 归一化半径网格)。"""
    scale = size / SIZE
    center = size / 2.0
    # 2048 以内使用 float64，与原始脚本的逐像素结果严格一致；
    # 更大的尺寸（仅内部复用）改用 float32，把峰值内存控制在可接受范围内。
    dtype = np.float64 if size <= 2048 else np.float32

    axis = _axis(size, center, scale, dtype)
    r = np.sqrt(axis[None, :] ** 2 + axis[:, None] ** 2)

    base = hex_to_rgb(cfg["base"])
    ring = hex_to_rgb(cfg["ring"])
    line = hex_to_rgb(cfg["line"])
    dot_color = hex_to_rgb(cfg["dot"])
    center_rgb = hex_to_rgb(cfg["center"])
    gradients = cfg["gradients"]

    def gradient_of(key: str) -> Mapping[str, Any] | None:
        grad = gradients[key]
        return grad if grad.get("enabled") else None

    base_grad = gradient_of("base")
    center_grad = gradient_of("center")
    ring_grad = gradient_of("ring")
    line_grad = gradient_of("line")
    dot_grad = gradient_of("dot")
    need_uv = any(g is not None for g in (base_grad, center_grad, ring_grad, line_grad, dot_grad))
    if need_uv:
        u = (np.arange(size, dtype=dtype) + dtype(0.5)) / dtype(size)
        v = u
    else:
        u = v = None

    img = np.empty((size, size, 3), dtype=dtype)
    if base_grad is not None:
        t = _gradient_scalar(base_grad["pattern"], base_grad, u, v, dtype)
        _fill_gradient_inplace(img, base, hex_to_rgb(base_grad["color2"]), t)
    else:
        img[:] = base

    # 中心圆底先铺在最下层；与纯色圆底同色时跳过以保证与原始脚本逐位一致。
    if center_grad is not None or base_grad is not None or center_rgb != base:
        cov = disk_cover(r, R_GOLD_IN)
        if center_grad is not None:
            center_color2 = hex_to_rgb(center_grad["color2"])
            t = _gradient_scalar(center_grad["pattern"], center_grad, u, v, dtype)
            glass = float(cfg.get("centerGlass", 0.0))
            if glass > 0:
                # 毛玻璃：只把中心圆底自身填充的花纹/渐变高斯柔化，再按圆底轮廓裁切，
                # 外圈图层与圆底边界保持清晰。
                layer = np.empty_like(img)
                _fill_gradient_inplace(layer, center_rgb, center_color2, t)
                rgb8 = np.rint(np.clip(layer, 0.0, 255.0)).astype(np.uint8)
                blurred = Image.fromarray(rgb8).filter(
                    ImageFilter.GaussianBlur(radius=glass * scale)
                )
                blurred_arr = np.asarray(blurred, dtype=dtype)
                inv = dtype(1.0) - cov
                for channel in range(3):
                    band = img[..., channel]
                    band *= inv
                    band += blurred_arr[..., channel] * cov
            else:
                _blend_gradient_inplace(img, center_rgb, center_color2, t, cov)
        else:
            _blend_inplace(img, center_rgb, cov)

    if cfg.get("showRing", True):
        ring_in, ring_out = ring_radii(cfg)
        cov = ring_cover(r, ring_in, ring_out)
        if ring_grad is not None:
            t = _gradient_scalar(ring_grad["pattern"], ring_grad, u, v, dtype)
            _blend_gradient_inplace(img, ring, hex_to_rgb(ring_grad["color2"]), t, cov)
        else:
            _blend_inplace(img, ring, cov)

    slots = ornament_slots(cfg)
    line_color2 = hex_to_rgb(line_grad["color2"]) if line_grad is not None else None
    if slots["line"] is not None:
        mid = slots["line"]
        cov = ring_cover(r, mid - ORNAMENT_THICKNESS / 2.0, mid + ORNAMENT_THICKNESS / 2.0)
        if line_grad is not None:
            t = _gradient_scalar(line_grad["pattern"], line_grad, u, v, dtype)
            _blend_gradient_inplace(img, line, line_color2, t, cov)
        else:
            _blend_inplace(img, line, cov)
    if slots["dot"] is not None:
        dot_color2 = hex_to_rgb(dot_grad["color2"]) if dot_grad is not None else None
        _draw_dot_ring(
            img, size, center, scale, slots["dot"], dot_color, dtype, cfg["dotCount"],
            gradient=dot_grad, color2=dot_color2, u=u, v=v,
        )

    alpha = disk_cover(r, R_EDGE)
    return img, alpha, r


def render_avatar(
    config: Mapping[str, Any] | None = None,
    *,
    size: int | None = None,
    transparent: bool | None = None,
    blur: float | None = None,
) -> Image.Image:
    """渲染群头像打底，返回 RGBA 模式的 PIL Image。

    参数可通过 ``config`` 传入，也可用关键字覆盖其中个别字段。
    ``blur`` 是 1024 基准画布上的柔焦半径（px），按输出尺寸等比缩放，
    只作用于外圆内部，外轮廓与圆外区域保持清晰。
    ``blurStart`` 是柔焦起始点从外圆周向内移动的距离（1024 基准 px）：
    0 表示从圆周开始（整个圆内柔焦）；大于 0 时起始点外侧保留清晰，
    并在其外侧 10px 过渡带内平滑衔接到柔焦区域。
    """
    raw = dict(config or {})
    if size is not None:
        raw["size"] = size
    if transparent is not None:
        raw["transparent"] = transparent
    if blur is not None:
        raw["blur"] = blur
    cfg = normalize_config(raw)

    out_size = cfg["size"]
    img, alpha, r = _layers_image(out_size, cfg)

    if cfg["blur"] > 0:
        rgb8 = np.rint(np.clip(img, 0.0, 255.0)).astype(np.uint8)
        blurred = Image.fromarray(rgb8).filter(ImageFilter.GaussianBlur(radius=cfg["blur"] * out_size / SIZE))
        blurred_arr = np.asarray(blurred, dtype=img.dtype)

        if cfg["blurStart"] > 0:
            # 起始半径：柔焦从这里向内完全生效；向外 10px 平滑衰减到清晰。
            start_radius = R_EDGE - cfg["blurStart"]
            t = np.clip((start_radius + BLUR_START_FEATHER - r) / BLUR_START_FEATHER, 0.0, 1.0)
            weight = (t * t * (3.0 - 2.0 * t)).astype(img.dtype, copy=False)
            inv_weight = img.dtype.type(1.0) - weight
            for channel in range(3):
                band = img[..., channel]
                band *= inv_weight
                band += blurred_arr[..., channel] * weight
        else:
            img = blurred_arr

    rgba = np.empty((out_size, out_size, 4), dtype=np.uint8)

    if cfg["transparent"]:
        # 边缘半透明像素保留底色本身，避免透明底出现黑边（同原始脚本）。
        rgba[..., :3] = np.rint(np.clip(img, 0.0, 255.0)).astype(np.uint8)
        rgba[..., 3] = np.rint(alpha * 255.0).astype(np.uint8)
    else:
        bg = hex_to_rgb(cfg["background"])
        bg_grad = cfg["gradients"]["background"]
        not_transparent = 1.0 - alpha
        if bg_grad["enabled"]:
            dtype = img.dtype.type
            u = (np.arange(out_size, dtype=dtype) + dtype(0.5)) / dtype(out_size)
            t = _gradient_scalar(bg_grad["pattern"], bg_grad, u, u, dtype)
            bg2 = hex_to_rgb(bg_grad["color2"])
            out = np.empty_like(img)
            for channel in range(3):
                delta = bg2[channel] - bg[channel]
                bg_source = bg[channel] + delta * t if delta != 0 else bg[channel]
                out[..., channel] = img[..., channel] * alpha + bg_source * not_transparent
            rgba[..., :3] = np.rint(np.clip(out, 0.0, 255.0)).astype(np.uint8)
        else:
            out = np.empty_like(img)
            for channel in range(3):
                out[..., channel] = img[..., channel] * alpha + bg[channel] * not_transparent
            rgba[..., :3] = np.rint(np.clip(out, 0.0, 255.0)).astype(np.uint8)
        rgba[..., 3] = 255

    rendered = Image.fromarray(rgba)
    if not cfg["nestWhite"]:
        return rendered

    # 嵌套纯白背景：纯白正方形打底，整张群头像（含其自身背景/透明圆角）居中放置。
    nest_size = cfg["nestSize"]
    canvas = Image.new("RGBA", (nest_size, nest_size), WHITE + (255,))
    offset_x = (nest_size - out_size) // 2
    offset_y = (nest_size - out_size) // 2
    canvas.alpha_composite(rendered, dest=(offset_x, offset_y))
    return canvas


def render_png_bytes(config: Mapping[str, Any] | None = None) -> bytes:
    """渲染并编码为 PNG 字节串（供 Flask 接口直接返回）。"""
    import io

    cfg = normalize_config(config)
    image = render_avatar(cfg)
    buf = io.BytesIO()
    image.save(buf, format="PNG", compress_level=6)
    return buf.getvalue()


def client_config() -> dict[str, Any]:
    """暴露给前端的初始配置，避免前后端各维护一份预设表。"""
    return {
        "presets": copy.deepcopy(PRESETS),
        "default": copy.deepcopy(DEFAULT_CONFIG),
        "layers": copy.deepcopy(LAYERS),
        "gradientPatterns": copy.deepcopy(list(GRADIENT_PATTERNS)),
        "geometry": dict(GEOMETRY),
        "limits": {
            "sizeOptions": list(SIZE_OPTIONS),
            "sizeMin": SIZE_MIN,
            "sizeMax": SIZE_MAX,
            "nestSizeMin": SIZE_MIN,
            "nestSizeMax": NEST_SIZE_MAX,
            "nestSizeFactor": NEST_SIZE_FACTOR,
            "blurMin": BLUR_MIN,
            "blurMax": BLUR_MAX,
            "blurStartMin": BLUR_START_MIN,
            "blurStartMax": BLUR_START_MAX,
            "dotCountMin": DOT_COUNT_MIN,
            "dotCountMax": DOT_COUNT_MAX,
            "ringWidthMin": RING_WIDTH_MIN,
            "ringWidthMax": RING_WIDTH_MAX,
            "ringWidthDefault": RING_WIDTH_DEFAULT,
            "ringGapMin": RING_GAP_MIN,
            "ringGapMax": RING_GAP_MAX,
            "ringGapDefault": RING_GAP_DEFAULT,
            "ringBand": RADIAL_BAND,
            "ornamentGapMin": ORNAMENT_GAP_MIN,
            "ornamentGapMax": ORNAMENT_GAP_MAX,
            "ornamentGapDefault": ORNAMENT_LOGO_GAP_DEFAULT,
            "gradientAngleMin": GRADIENT_ANGLE_MIN,
            "gradientAngleMax": GRADIENT_ANGLE_MAX,
            "gradientFocusMin": GRADIENT_FOCUS_MIN,
            "gradientFocusMax": GRADIENT_FOCUS_MAX,
            "rayCount": RAY_COUNT,
            "centerGlassMin": CENTER_GLASS_MIN,
            "centerGlassMax": CENTER_GLASS_MAX,
            "avatarBlurUiMax": AVATAR_BLUR_UI_MAX,
            "glassBlurDefault": GLASS_BLUR_DEFAULT,
            "glassBlurMax": GLASS_BLUR_MAX,
        },
    }