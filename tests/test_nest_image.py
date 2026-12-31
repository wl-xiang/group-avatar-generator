"""自定义头像嵌套图片核心逻辑测试：比例检测、居中裁切、缩放、纯白背景与 PNG 导出。"""
from __future__ import annotations

import io

import numpy as np
import pytest
from PIL import Image

import nest_image as nest


def encode(image: Image.Image, fmt: str = "PNG", **save_kwargs) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format=fmt, **save_kwargs)
    return buf.getvalue()


def rgba_array(image: Image.Image) -> np.ndarray:
    return np.asarray(image.convert("RGBA"))


def striped_horizontal(width: int = 100, height: int = 60) -> Image.Image:
    """左右各 20px 红/蓝，中间 60px 纯绿；居中裁切后应只剩绿色。"""
    image = Image.new("RGBA", (width, height), (0, 255, 0, 255))
    image.paste((255, 0, 0, 255), (0, 0, 20, height))
    image.paste((0, 0, 255, 255), (width - 20, 0, width, height))
    return image


def striped_vertical(width: int = 60, height: int = 100) -> Image.Image:
    """上下各 20px 红/蓝，中间 60px 纯绿；居中裁切后应只剩绿色。"""
    image = Image.new("RGBA", (width, height), (0, 255, 0, 255))
    image.paste((255, 0, 0, 255), (0, 0, width, 20))
    image.paste((0, 0, 255, 255), (0, height - 20, width, height))
    return image


def quadrant_image(size: int = 64) -> Image.Image:
    half = size // 2
    image = Image.new("RGBA", (size, size), (0, 0, 0, 255))
    image.paste((255, 0, 0, 255), (0, 0, half, half))
    image.paste((0, 255, 0, 255), (half, 0, size, half))
    image.paste((0, 0, 255, 255), (0, half, half, size))
    image.paste((255, 255, 0, 255), (half, half, size, size))
    return image


# ---------------------------------------------------------------------------
# 参数校验
# ---------------------------------------------------------------------------
def test_normalize_defaults_use_two_times_nest_size():
    cfg = nest.normalize_nest_config({})
    assert cfg == {"size": 512, "nestWhite": True, "nestSize": 1024}
    assert nest.normalize_nest_config(None) == cfg


def test_normalize_accepts_form_strings_and_auto_nest_size():
    cfg = nest.normalize_nest_config({"size": "256", "nestWhite": "false", "nestSize": "auto"})
    assert cfg == {"size": 256, "nestWhite": False, "nestSize": 512}

    for sentinel in (None, "", "auto", "null", "none"):
        auto = nest.normalize_nest_config({"size": 128, "nestSize": sentinel})
        assert auto["nestSize"] == 256

    custom = nest.normalize_nest_config({"size": "64", "nestWhite": "true", "nestSize": "600"})
    assert custom == {"size": 64, "nestWhite": True, "nestSize": 600}


@pytest.mark.parametrize(
    "raw",
    [
        {"size": 15},
        {"size": 1025},
        {"size": "abc"},
        {"size": True},
        {"size": 12.5},
        {"nestWhite": "maybe"},
        {"nestWhite": 1},
        {"nestSize": 63, "size": 64},
        {"nestSize": 4097},
        {"nestSize": "big"},
        {"nestSize": True},
        {"unknown": 1},
    ],
)
def test_normalize_rejects_invalid_values(raw):
    with pytest.raises(nest.NestImageError):
        nest.normalize_nest_config(raw)


# ---------------------------------------------------------------------------
# 比例检测与居中裁切
# ---------------------------------------------------------------------------
def test_detect_square_crop_only_crops_non_square():
    square = nest.detect_square_crop(512, 512)
    assert square["isSquare"] is True
    assert square["cropSide"] == 512
    assert square["cropBox"] == (0, 0, 512, 512)

    landscape = nest.detect_square_crop(100, 60)
    assert landscape["isSquare"] is False
    assert landscape["cropSide"] == 60
    assert landscape["cropBox"] == (20, 0, 80, 60)

    portrait = nest.detect_square_crop(60, 100)
    assert portrait["cropBox"] == (0, 20, 60, 80)


def test_one_to_one_source_is_not_cropped_and_matches_original():
    source = quadrant_image(64)
    result, meta = nest.render_nested_image(
        encode(source), {"size": 64, "nestWhite": False}
    )
    assert result.size == (64, 64)
    assert meta["isSquare"] is True
    assert meta["cropped"] is False
    assert meta["outputSize"] == 64
    assert np.array_equal(rgba_array(result), rgba_array(source))


def test_landscape_source_is_center_cropped_then_resized():
    source = striped_horizontal(100, 60)
    result, meta = nest.render_nested_image(
        encode(source), {"size": 60, "nestWhite": False}
    )
    assert result.size == (60, 60)
    assert meta["cropped"] is True
    assert meta["cropSide"] == 60
    assert meta["sourceWidth"] == 100 and meta["sourceHeight"] == 60
    arr = rgba_array(result)
    assert np.all(arr[..., 0] == 0)
    assert np.all(arr[..., 1] == 255)
    assert np.all(arr[..., 2] == 0)
    assert np.all(arr[..., 3] == 255)


def test_portrait_source_is_center_cropped_then_resized():
    source = striped_vertical(60, 100)
    result, meta = nest.render_nested_image(
        encode(source), {"size": 60, "nestWhite": False}
    )
    assert result.size == (60, 60)
    assert meta["cropped"] is True
    assert meta["cropSide"] == 60
    assert np.all(rgba_array(result)[..., 1] == 255)
    assert np.all(rgba_array(result)[..., 0] == 0)
    assert np.all(rgba_array(result)[..., 2] == 0)


def test_resize_changes_output_dimensions():
    source = Image.new("RGBA", (160, 120), (255, 128, 0, 255))
    result, meta = nest.render_nested_image(
        encode(source), {"size": 32, "nestWhite": False}
    )
    arr = rgba_array(result)
    assert result.size == (32, 32)
    assert meta["cropped"] is True
    assert np.all(arr[..., :3] == np.array([255, 128, 0]))
    assert np.all(arr[..., 3] == 255)


def test_large_image_downscaled_to_small_avatar_with_default_white_nest():
    source = Image.new("RGBA", (1600, 1200), (12, 34, 56, 255))
    png, meta = nest.render_nested_png(
        encode(source), {"size": 128, "nestWhite": True, "nestSize": "auto"}
    )
    image = Image.open(io.BytesIO(png))
    assert image.format == "PNG"
    assert image.size == (256, 256)
    assert meta["size"] == 128
    assert meta["outputSize"] == 256
    assert meta["cropped"] is True
    arr = rgba_array(image)
    # 四角纯白，中心 128×128 为头像颜色，偏移 64。
    assert tuple(arr[0, 0]) == (255, 255, 255, 255)
    assert tuple(arr[63, 63]) == (255, 255, 255, 255)
    assert tuple(arr[64, 64]) == (12, 34, 56, 255)
    assert tuple(arr[191, 191]) == (12, 34, 56, 255)
    assert tuple(arr[192, 192]) == (255, 255, 255, 255)
    assert np.all(arr[..., 3] == 255)


# ---------------------------------------------------------------------------
# 纯白背景嵌套
# ---------------------------------------------------------------------------
def test_nest_white_default_size_is_double_and_centered():
    source = Image.new("RGBA", (40, 40), (10, 20, 30, 255))
    result, meta = nest.render_nested_image(
        encode(source), {"size": 32, "nestWhite": True}
    )
    arr = rgba_array(result)
    assert result.size == (64, 64)
    assert meta["nestSize"] == 64
    # offset = (64 - 32) // 2 = 16
    assert tuple(arr[0, 0]) == (255, 255, 255, 255)
    assert tuple(arr[15, 15]) == (255, 255, 255, 255)
    assert tuple(arr[16, 16]) == (10, 20, 30, 255)
    assert tuple(arr[47, 47]) == (10, 20, 30, 255)
    assert tuple(arr[48, 48]) == (255, 255, 255, 255)
    assert np.all(arr[..., 3] == 255)


def test_nest_white_custom_size_centers_avatar():
    source = Image.new("RGBA", (32, 32), (200, 100, 50, 255))
    result, meta = nest.render_nested_image(
        encode(source), {"size": 32, "nestWhite": True, "nestSize": 100}
    )
    arr = rgba_array(result)
    assert result.size == (100, 100)
    assert meta["nestSize"] == 100
    # offset = (100 - 32) // 2 = 34
    assert tuple(arr[33, 33]) == (255, 255, 255, 255)
    assert tuple(arr[34, 34]) == (200, 100, 50, 255)
    assert tuple(arr[65, 65]) == (200, 100, 50, 255)
    assert tuple(arr[66, 66]) == (255, 255, 255, 255)
    assert np.all(arr[..., 3] == 255)


def test_transparent_avatar_preserves_alpha_without_nest():
    source = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    source.paste((255, 0, 0, 255), (10, 10, 30, 30))
    result, _ = nest.render_nested_image(encode(source), {"size": 40, "nestWhite": False})
    arr = rgba_array(result)
    assert result.mode == "RGBA"
    assert arr[0, 0, 3] == 0
    assert arr[20, 20, 3] == 255
    assert tuple(arr[20, 20, :3]) == (255, 0, 0)


def test_transparent_avatar_is_composited_on_opaque_white():
    source = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    source.paste((255, 0, 0, 255), (10, 10, 30, 30))
    result, _ = nest.render_nested_image(
        encode(source), {"size": 40, "nestWhite": True}
    )
    arr = rgba_array(result)
    assert result.size == (80, 80)
    # 头像区域内的透明四角也应合成成纯白，而不是保留 alpha。
    assert tuple(arr[0, 0]) == (255, 255, 255, 255)
    assert tuple(arr[20, 20]) == (255, 255, 255, 255)
    assert tuple(arr[40, 40]) == (255, 0, 0, 255)
    assert np.all(arr[..., 3] == 255)


# ---------------------------------------------------------------------------
# 格式、EXIF 与错误处理
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP", "GIF", "BMP"])
def test_supported_image_formats_can_be_processed(fmt):
    source = Image.new("RGBA" if fmt == "PNG" else "RGB", (80, 40), (30, 144, 255))
    result, meta = nest.render_nested_image(
        encode(source, fmt), {"size": 24, "nestWhite": False}
    )
    assert result.size == (24, 24)
    assert meta["cropped"] is True


def test_exif_orientation_is_applied_before_ratio_detection():
    source = Image.new("RGB", (80, 40), (40, 200, 90))
    exif = Image.Exif()
    exif[0x0112] = 6  # 顺时针旋转 90° 后显示为 40 × 80
    data = encode(source, "JPEG", exif=exif)
    result, meta = nest.render_nested_image(
        data, {"size": 40, "nestWhite": False}
    )
    assert meta["sourceWidth"] == 40
    assert meta["sourceHeight"] == 80
    assert meta["cropped"] is True
    assert meta["cropSide"] == 40
    assert result.size == (40, 40)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"not an image at all",
        b"<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10'></svg>",
    ],
)
def test_invalid_upload_payloads_are_rejected(data):
    with pytest.raises(nest.NestImageError):
        nest.render_nested_image(data, {"size": 32})


def test_oversized_payload_is_rejected():
    with pytest.raises(nest.NestImageError):
        nest.render_nested_image(b"x" * (nest.MAX_UPLOAD_BYTES + 1), {"size": 32})


def test_client_config_exposes_limits():
    cfg = nest.nest_client_config()
    assert cfg["sizeOptions"] == [48, 128, 256, 512, 1024]
    assert cfg["sizeMin"] == 16 and cfg["sizeMax"] == 1024
    assert cfg["nestSizeFactor"] == 2 and cfg["nestSizeMax"] == 4096
    assert cfg["nestWhiteDefault"] is True
    assert cfg["maxUploadBytes"] == 25 * 1024 * 1024
