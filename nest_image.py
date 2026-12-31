"""自定义头像的居中裁切、缩放与纯白背景嵌套。

与主工作台的「群头像打底」不同，这里的输入是用户已经 P 好的任意头像图片：

1. 先检测宽高比：1:1 原样使用；不是 1:1 时居中裁切为最大的正方形；
2. 按 ``size`` 用 LANCZOS 缩放到 ``size × size``；
3. 可选嵌套纯白背景：把缩放后的头像居中合成到一张纯白正方形画布上，
   白底边长默认取头像尺寸的 2 倍（``nestSize`` 省略或为 ``null`` 时），
   也允许显式指定不小于头像尺寸、不超过 4096 的整数；
4. 统一输出 PNG 字节（保留 alpha 通道；嵌套白底后输出不透明纯白底）。
"""
from __future__ import annotations

import io
import re
from typing import Any, Mapping

from PIL import Image, ImageOps, UnidentifiedImageError

SIZE_MIN = 16
SIZE_MAX = 1024
SIZE_OPTIONS = (48, 128, 256, 512, 1024)
SIZE_DEFAULT = 512

NEST_SIZE_FACTOR = 2
NEST_SIZE_MAX = 4096
NEST_WHITE_DEFAULT = True

# 与前端上传限制保持一致：单张图片不超过 25 MB。
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
ALLOWED_FORMATS = ("PNG", "JPEG", "WEBP", "GIF", "BMP")

CONFIG_KEYS = frozenset(("size", "nestWhite", "nestSize"))
_INT_RE = re.compile(r"^\d+$")


class NestImageError(ValueError):
    """自定义嵌套图片的输入或参数不合法。"""


def _parse_int(value: Any, field: str) -> int:
    if isinstance(value, bool):
        raise NestImageError(f"{field} 必须是整数")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if _INT_RE.match(text):
            return int(text)
    raise NestImageError(f"{field} 必须是整数")


def _parse_bool(value: Any, field: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("true", "1", "on", "yes"):
            return True
        if lowered in ("false", "0", "off", "no"):
            return False
    raise NestImageError(f"{field} 必须是布尔值")


def normalize_nest_config(raw: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """校验参数并补全默认值，返回 ``{size, nestWhite, nestSize}``。

    ``raw`` 的值既可以是 JSON 原生类型，也可以是表单字符串。
    ``nestSize`` 省略、为 ``None``、空字符串或 ``"auto"`` 时自动取 ``size * 2``。
    """
    if raw is None:
        raw = {}
    if not isinstance(raw, Mapping):
        raise NestImageError("参数必须是一个对象")

    unknown = sorted(set(raw) - CONFIG_KEYS)
    if unknown:
        raise NestImageError(f"未知参数：{', '.join(unknown)}")

    size = SIZE_DEFAULT
    if "size" in raw and raw["size"] not in (None, ""):
        size = _parse_int(raw["size"], "size")
        if not SIZE_MIN <= size <= SIZE_MAX:
            raise NestImageError(f"size 需在 {SIZE_MIN}–{SIZE_MAX} 之间")

    nest_white = NEST_WHITE_DEFAULT
    if "nestWhite" in raw and raw["nestWhite"] not in (None, ""):
        nest_white = _parse_bool(raw["nestWhite"], "nestWhite")

    nest_raw = raw.get("nestSize")
    if nest_raw is None or (isinstance(nest_raw, str) and nest_raw.strip().lower() in ("", "auto", "null", "none")):
        nest_size = size * NEST_SIZE_FACTOR
    else:
        nest_size = _parse_int(nest_raw, "nestSize")
        if nest_size < size:
            raise NestImageError(f"nestSize 不能小于头像尺寸 size（当前 size={size}）")
        if nest_size > NEST_SIZE_MAX:
            raise NestImageError(f"nestSize 需在 {size}–{NEST_SIZE_MAX} 之间")

    return {"size": size, "nestWhite": nest_white, "nestSize": nest_size}


def load_upload_image(data: bytes) -> Image.Image:
    """解码上传的图片字节并按 EXIF 方向摆正，返回 RGBA 图像。"""
    if not data:
        raise NestImageError("请选择要处理的头像图片")
    if len(data) > MAX_UPLOAD_BYTES:
        raise NestImageError("图片超过 25 MB，请压缩后再试")

    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format not in ALLOWED_FORMATS:
                raise NestImageError("仅支持 PNG / JPG / WebP / GIF / BMP 图片")
        image = Image.open(io.BytesIO(data))
        image.load()
    except NestImageError:
        raise
    except UnidentifiedImageError as exc:
        raise NestImageError("无法识别这张图片，请更换 PNG / JPG / WebP / GIF / BMP 文件") from exc
    except Image.DecompressionBombError as exc:
        raise NestImageError("图片像素尺寸过大，无法安全处理") from exc
    except OSError as exc:
        raise NestImageError("图片文件已损坏或无法读取，请更换文件重试") from exc

    try:
        image = ImageOps.exif_transpose(image)
    except Exception:  # pragma: no cover - 损坏的 EXIF 不应阻断正常图片
        pass

    if image.width < 1 or image.height < 1:
        raise NestImageError("无法读取这张图片的尺寸，请更换文件重试")

    try:
        if image.mode == "RGB":
            return image.copy()
        if image.mode == "RGBA":
            return image.copy()
        return image.convert("RGBA")
    except (OSError, ValueError) as exc:
        raise NestImageError("图片色彩模式不受支持，请更换文件重试") from exc


def detect_square_crop(width: int, height: int) -> dict[str, Any]:
    """检测原图比例并给出居中裁切方案。1:1 原样保留，不做裁切。"""
    if width < 1 or height < 1:
        raise NestImageError("图片尺寸不合法")
    is_square = width == height
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    return {
        "width": width,
        "height": height,
        "isSquare": is_square,
        "cropSide": side,
        "cropBox": (left, top, left + side, top + side),
    }


def center_square_crop(image: Image.Image) -> tuple[Image.Image, bool]:
    """1:1 直接返回原图；否则居中裁切为最大正方形。"""
    info = detect_square_crop(image.width, image.height)
    if info["isSquare"]:
        return image, False
    return image.crop(info["cropBox"]), True


def composite_nest_white(avatar: Image.Image, nest_size: int) -> Image.Image:
    """把正方形头像居中放到 nest_size × nest_size 的纯白画布上。"""
    size = avatar.width
    if avatar.height != size:
        raise NestImageError("头像必须为正方形")
    if nest_size < size:
        raise NestImageError(f"白底尺寸不能小于头像尺寸（当前头像 {size}，白底 {nest_size}）")
    canvas = Image.new("RGBA", (nest_size, nest_size), (255, 255, 255, 255))
    offset = (nest_size - size) // 2
    if avatar.mode != "RGBA":
        avatar = avatar.convert("RGBA")
    canvas.alpha_composite(avatar, dest=(offset, offset))
    return canvas


def render_nested_image(data: bytes, raw_config: Mapping[str, Any] | None = None) -> tuple[Image.Image, dict[str, Any]]:
    """裁切 → 缩放 → 可选纯白底嵌套，返回最终图像与元信息。"""
    cfg = normalize_nest_config(raw_config)
    source = load_upload_image(data)
    source_info = detect_square_crop(source.width, source.height)
    cropped, was_cropped = center_square_crop(source)

    size = cfg["size"]
    avatar = cropped.resize((size, size), Image.Resampling.LANCZOS)

    if cfg["nestWhite"]:
        result = composite_nest_white(avatar, cfg["nestSize"])
        output_size = cfg["nestSize"]
    else:
        result = avatar
        output_size = size

    meta = {
        "size": size,
        "nestWhite": cfg["nestWhite"],
        "nestSize": cfg["nestSize"],
        "outputSize": output_size,
        "sourceWidth": source.width,
        "sourceHeight": source.height,
        "sourceRatio": source_info["width"] / source_info["height"],
        "isSquare": source_info["isSquare"],
        "cropped": was_cropped,
        "cropSide": source_info["cropSide"],
        "avatarWidth": result.width,
        "avatarHeight": result.height,
    }
    return result, meta


def render_nested_png(data: bytes, raw_config: Mapping[str, Any] | None = None) -> tuple[bytes, dict[str, Any]]:
    """渲染并编码为 PNG 字节。"""
    image, meta = render_nested_image(data, raw_config)
    buf = io.BytesIO()
    image.save(buf, format="PNG", compress_level=6)
    return buf.getvalue(), meta


def nest_client_config() -> dict[str, Any]:
    """暴露给前端的参数限制，避免前后端各维护一份常量。"""
    return {
        "sizeOptions": list(SIZE_OPTIONS),
        "sizeMin": SIZE_MIN,
        "sizeMax": SIZE_MAX,
        "sizeDefault": SIZE_DEFAULT,
        "nestSizeFactor": NEST_SIZE_FACTOR,
        "nestSizeMax": NEST_SIZE_MAX,
        "nestWhiteDefault": NEST_WHITE_DEFAULT,
        "maxUploadBytes": MAX_UPLOAD_BYTES,
    }
