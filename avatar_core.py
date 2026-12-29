"""群头像圆形打底的渲染核心。

几何、配色表与解析覆盖率算法均来自 ``generate_demo.py``，在此基础上把
原先写死的三层配色拆成五个可独立设置的图层，并增加可选的圆内高斯柔焦：

* 画布背景（圆外区域，可设为透明）
* 圆底（R 504 的整圆底色，同时构成最外细边与粗环之间的窄带）
* 粗环（R 478–500）
* 细衬线（R 462–466）
* 中心圆底（r < 462，留给 Logo）

当五个图层取默认值、且柔焦为 0 时，渲染结果与原脚本逐像素一致。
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

COLOR_KEYS = ("background", "base", "ring", "line", "center")
CONFIG_KEYS = frozenset((*COLOR_KEYS, "transparent", "blur", "size"))

SIZE_MIN = 128
SIZE_MAX = 4096
BLUR_MIN = 0.0
BLUR_MAX = 32.0
SIZE_OPTIONS = (128, 256, 512, 1024, 2048, 4096)
GLASS_BLUR_DEFAULT = 18
GLASS_BLUR_MAX = 32
AVATAR_BLUR_UI_MAX = 28

# 几何顺序与 RING_* 命名保持直观：从外到内。
GEOMETRY = {
    "SIZE": SIZE,
    "CENTER": CENTER,
    "R_EDGE": R_EDGE,
    "R_RING_OUT": R_RING_OUT,
    "R_RING_IN": R_RING_IN,
    "R_GOLD_OUT": R_GOLD_OUT,
    "R_GOLD_IN": R_GOLD_IN,
}

# ---------------------------------------------------------------------------
# 2. 预设：沿用 generate_demo.py 的 STYLES，拆成五个图层色
# ---------------------------------------------------------------------------
def _solid_preset(pid, name, base, ring, line, *, bg="#000000", tag=""):
    return {
        "id": pid,
        "name": name,
        "tag": tag,
        "colors": {
            "background": bg,
            "base": base,
            "ring": ring,
            "line": line,
            "center": base,
        },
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
    "transparent": False,
    "blur": 0,
    "size": SIZE,
}

LAYERS = [
    {"key": "background", "name": "画布背景", "en": "CANVAS", "desc": "圆外区域，可设为透明"},
    {"key": "base", "name": "圆底", "en": "BASE", "desc": "外沿细边与环间留白"},
    {"key": "ring", "name": "粗环", "en": "OUTER RING", "desc": "22px 主视觉粗环"},
    {"key": "line", "name": "细衬线", "en": "HAIRLINE", "desc": "4px 内圈精致细线"},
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
            return {**copy.deepcopy(preset["colors"]), "transparent": False, "blur": 0, "size": SIZE}
    raise ConfigError(f"未知预设：{preset_id}")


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
        if key in raw:
            cfg[key] = normalize_hex(raw[key], key)

    if "transparent" in raw:
        if not isinstance(raw["transparent"], bool):
            raise ConfigError("transparent 必须是布尔值")
        cfg["transparent"] = raw["transparent"]

    if "size" in raw:
        size = raw["size"]
        if isinstance(size, bool) or not isinstance(size, int):
            raise ConfigError("size 必须是整数")
        if not SIZE_MIN <= size <= SIZE_MAX:
            raise ConfigError(f"size 需在 {SIZE_MIN}–{SIZE_MAX} 之间")
        cfg["size"] = size

    if "blur" in raw:
        blur = raw["blur"]
        if isinstance(blur, bool) or not isinstance(blur, (int, float)):
            raise ConfigError("blur 必须是数字")
        if not math.isfinite(float(blur)):
            raise ConfigError("blur 必须是有限数字")
        if not BLUR_MIN <= float(blur) <= BLUR_MAX:
            raise ConfigError(f"blur 需在 {BLUR_MIN:g}–{BLUR_MAX:g} 之间")
        cfg["blur"] = float(blur)

    return cfg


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


def _axis(size: int, center: float, scale: float, dtype: type) -> np.ndarray:
    return ((np.arange(size, dtype=dtype) + dtype(0.5) - dtype(center)) / dtype(scale)).astype(dtype, copy=False)


def _layers_image(size: int, cfg: Mapping[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """返回 (圆内图层 RGB 浮点数组, 外圆 alpha 覆盖率)。"""
    scale = size / SIZE
    center = size / 2.0
    # 2048 以内使用 float64，与原始脚本的逐像素结果严格一致；
    # 4096 时改用 float32，把峰值内存控制在可接受范围内。
    dtype = np.float64 if size <= 2048 else np.float32

    axis = _axis(size, center, scale, dtype)
    r = np.sqrt(axis[None, :] ** 2 + axis[:, None] ** 2)

    base = hex_to_rgb(cfg["base"])
    ring = hex_to_rgb(cfg["ring"])
    line = hex_to_rgb(cfg["line"])
    center_rgb = hex_to_rgb(cfg["center"])

    img = np.empty((size, size, 3), dtype=dtype)
    img[:] = base

    # 中心圆底先铺在最下层；与圆底同色时跳过以保证与原始脚本逐位一致。
    if center_rgb != base:
        _blend_inplace(img, center_rgb, disk_cover(r, R_GOLD_IN))

    _blend_inplace(img, ring, ring_cover(r, R_RING_IN, R_RING_OUT))
    _blend_inplace(img, line, ring_cover(r, R_GOLD_IN, R_GOLD_OUT))

    alpha = disk_cover(r, R_EDGE)
    return img, alpha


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
    img, alpha = _layers_image(out_size, cfg)

    if cfg["blur"] > 0:
        rgb8 = np.rint(np.clip(img, 0.0, 255.0)).astype(np.uint8)
        blurred = Image.fromarray(rgb8).filter(ImageFilter.GaussianBlur(radius=cfg["blur"] * out_size / SIZE))
        img = np.asarray(blurred, dtype=np.float64 if out_size <= 2048 else np.float32)

    rgba = np.empty((out_size, out_size, 4), dtype=np.uint8)

    if cfg["transparent"]:
        # 边缘半透明像素保留底色本身，避免透明底出现黑边（同原始脚本）。
        rgba[..., :3] = np.rint(np.clip(img, 0.0, 255.0)).astype(np.uint8)
        rgba[..., 3] = np.rint(alpha * 255.0).astype(np.uint8)
    else:
        bg = hex_to_rgb(cfg["background"])
        out = np.empty_like(img)
        inv_alpha = 1.0 - alpha
        for channel in range(3):
            out[..., channel] = img[..., channel] * alpha + bg[channel] * inv_alpha
        rgba[..., :3] = np.rint(np.clip(out, 0.0, 255.0)).astype(np.uint8)
        rgba[..., 3] = 255

    return Image.fromarray(rgba)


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
        "geometry": dict(GEOMETRY),
        "limits": {
            "sizeOptions": list(SIZE_OPTIONS),
            "sizeMin": SIZE_MIN,
            "sizeMax": SIZE_MAX,
            "blurMin": BLUR_MIN,
            "blurMax": BLUR_MAX,
            "avatarBlurUiMax": AVATAR_BLUR_UI_MAX,
            "glassBlurDefault": GLASS_BLUR_DEFAULT,
            "glassBlurMax": GLASS_BLUR_MAX,
        },
    }