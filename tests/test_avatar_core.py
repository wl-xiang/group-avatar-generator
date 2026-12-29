"""核心渲染测试：原脚本逐像素一致性、五层独立取色、透明通道与柔焦。"""
from __future__ import annotations

import numpy as np
import pytest

import avatar_core as core
import generate_demo


ORIGINAL_NAMES = {
    "ink-navy": "墨藏青",
    "navy": "藏蓝",
    "deep-navy": "深藏青",
    "ink-black": "黑色",
    "tangerine": "橙色",
    "violet": "紫色",
    "electric-blue": "高饱和蓝",
    "tangerine-reverse": "橙色_反转",
    "violet-reverse": "紫色_反转",
    "blue-reverse": "高饱和蓝_反转",
}


def render_array(config=None, **kwargs):
    return np.asarray(core.render_avatar(config, **kwargs))


@pytest.mark.parametrize("preset", core.PRESETS, ids=lambda p: p["id"])
@pytest.mark.parametrize("transparent", [False, True], ids=["solid", "transparent"])
def test_all_presets_match_original_script_pixel_for_pixel(preset, transparent):
    original = np.asarray(generate_demo.render(ORIGINAL_NAMES[preset["id"]], 512, transparent))
    ours = render_array({**preset["colors"], "transparent": transparent, "size": 512})
    assert ours.shape == original.shape
    assert np.array_equal(ours, original)


def test_default_1024_matches_original_script_exactly():
    original = np.asarray(generate_demo.render("墨藏青", 1024, False))
    ours = render_array()  # 默认配置：墨藏青、不透明、无柔焦
    assert np.array_equal(ours, original)


def test_each_layer_uses_its_own_colour():
    config = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#AA00BB",
        "line": "#00CC88",
        "center": "#FFEEDD",
        "transparent": False,
        "size": 1024,
        "blur": 0,
    }
    arr = render_array(config)

    def pixel_at_y(y, x=512):
        return tuple(int(v) for v in arr[y, x, :3])

    assert pixel_at_y(0, 0) == core.hex_to_rgb("#112233")      # 圆外背景
    assert pixel_at_y(10) == core.hex_to_rgb("#102030")          # 外沿细边（R≈501.5）
    assert pixel_at_y(40) == core.hex_to_rgb("#102030")          # 粗环与细线之间的窄带（R≈471.5）
    assert pixel_at_y(23) == core.hex_to_rgb("#AA00BB")          # 粗环中部（R≈488.5）
    assert pixel_at_y(48) == core.hex_to_rgb("#00CC88")          # 细衬线中部（R≈463.5）
    assert pixel_at_y(512) == core.hex_to_rgb("#FFEEDD")         # 中心圆底
    assert arr[..., 3].min() == 255 and arr[..., 3].max() == 255


def test_transparent_canvas_has_alpha_and_keeps_edge_rgb():
    config = {
        "background": "#FF0000",
        "base": "#102030",
        "ring": "#FFFFFF",
        "line": "#F0C84A",
        "center": "#102030",
        "transparent": True,
        "size": 1024,
        "blur": 0,
    }
    arr = render_array(config)
    alpha = arr[..., 3]

    assert arr[0, 0, 3] == 0            # 圆外全透明
    assert arr[512, 512, 3] == 255      # 圆心不透明
    assert np.any((alpha > 0) & (alpha < 255))  # 边缘存在解析抗锯齿的半透明像素
    # 透明模式下，背景色完全不会参与合成
    assert not np.array_equal(arr[..., :3], np.broadcast_to(np.array(core.hex_to_rgb("#FF0000"), dtype=np.uint8), arr[..., :3].shape))
    # 边缘半透明像素保留圆底本身，不混入黑色
    edge = (alpha > 0) & (alpha < 255)
    assert np.all(arr[edge][:, :3] == np.array(core.hex_to_rgb("#102030"), dtype=np.uint8))


def test_solid_background_matches_transparent_rgb_inside_circle():
    solid = render_array({"background": "#000000", "size": 512})
    trans = render_array({"background": "#000000", "transparent": True, "size": 512})
    opaque = trans[..., 3] == 255
    assert np.array_equal(solid[opaque][:, :3], trans[opaque][:, :3])


@pytest.mark.parametrize("transparent", [False, True], ids=["solid", "transparent"])
def test_blur_changes_interior_but_keeps_silhouette_and_background(transparent):
    base_config = {"background": "#101820", "transparent": transparent, "size": 512}
    crisp = render_array({**base_config, "blur": 0})
    soft = render_array({**base_config, "blur": 12})

    assert soft.shape == crisp.shape
    assert np.array_equal(soft[..., 3], crisp[..., 3])       # 外轮廓与透明通道不受影响
    assert np.array_equal(soft[0, 0], crisp[0, 0])           # 圆外区域保持清晰
    assert not np.array_equal(soft[..., :3], crisp[..., :3]) # 圆内确实被柔化
    # 像素随机始终对称（几何与柔焦核都是中心对称）
    assert np.array_equal(soft, soft[:, ::-1, :])
    assert np.array_equal(soft, soft[::-1, :, :])


def test_blur_scales_with_output_size():
    small = core.render_avatar({"size": 512, "blur": 10}).tobytes()
    large = core.render_avatar({"size": 1024, "blur": 10}).tobytes()
    assert len(small) != len(large)
    assert core.render_avatar({"size": 512, "blur": 10}).size == (512, 512)


@pytest.mark.parametrize("size", [128, 256, 512, 1024, 2048, 4096])
def test_ui_size_options_render_at_requested_dimensions(size):
    image = core.render_avatar({"size": size})
    assert image.size == (size, size)


def test_smallest_size_keeps_layers_and_antialiases_hairline():
    config = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#AA00BB",
        "line": "#00CC88",
        "center": "#FFEEDD",
        "size": 128,
    }
    arr = render_array(config)
    # 圆心仍为中心圆底，圆外仍为画布背景；粗环在 128 下仍保留纯色像素。
    assert tuple(arr[0, 0, :3]) == core.hex_to_rgb("#112233")
    assert tuple(arr[64, 64, :3]) == core.hex_to_rgb("#FFEEDD")
    colors = {tuple(int(v) for v in pixel) for pixel in arr[..., :3].reshape(-1, 3)}
    assert core.hex_to_rgb("#AA00BB") in colors
    # 4px 细线缩到 128 只有 0.5px，会参与解析抗锯齿混色。
    without_line = render_array({**config, "line": config["base"]})
    assert not np.array_equal(arr, without_line)
    line_band = np.argwhere(np.any(arr[..., :3] != without_line[..., :3], axis=-1))
    assert len(line_band) > 150


def test_preset_helper_and_default_config():
    cfg = core.preset_to_config("ink-navy")
    assert cfg["base"] == "#05132E"
    assert cfg["ring"] == "#FFFFFF"
    assert cfg["line"] == "#F0C84A"
    assert cfg["transparent"] is False
    assert cfg["blur"] == 0
    with pytest.raises(core.ConfigError):
        core.preset_to_config("does-not-exist")


@pytest.mark.parametrize(
    "payload, message_part",
    [
        ({"base": "navy"}, "base"),
        ({"base": "#12345"}, "base"),
        ({"base": 123}, "base"),
        ({"transparent": "yes"}, "transparent"),
        ({"blur": True}, "blur"),
        ({"blur": -1}, "blur"),
        ({"blur": 33}, "blur"),
        ({"blur": float("nan")}, "blur"),
        ({"size": 64}, "size"),
        ({"size": 5000}, "size"),
        ({"size": 1024.5}, "size"),
        ({"size": True}, "size"),
        ({"color": "#FFFFFF"}, "未知配置项"),
        ("not-a-dict", "JSON 对象"),
    ],
)
def test_invalid_config_is_rejected(payload, message_part):
    with pytest.raises(core.ConfigError) as excinfo:
        core.normalize_config(payload)
    assert message_part in str(excinfo.value)


def test_partial_config_is_filled_with_defaults():
    cfg = core.normalize_config({"line": "#00ff00"})
    assert cfg["line"] == "#00FF00"
    assert cfg["base"] == core.DEFAULT_CONFIG["base"]
    assert cfg["transparent"] is False
    assert cfg["size"] == 1024
    assert cfg["blur"] == 0.0


def test_client_config_exposes_presets_and_geometry():
    data = core.client_config()
    assert len(data["presets"]) == 10
    assert data["default"]["base"] == "#05132E"
    assert data["geometry"]["R_EDGE"] == core.R_EDGE
    assert data["limits"]["sizeOptions"] == [128, 256, 512, 1024, 2048, 4096]
    assert data["limits"]["sizeMin"] == 128
    # 返回的是副本，外部修改不会污染模块内部表
    data["presets"][0]["colors"]["base"] = "#000000"
    assert core.PRESETS[0]["colors"]["base"] == "#05132E"