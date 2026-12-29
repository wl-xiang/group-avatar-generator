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


def test_default_1024_matches_original_script_transparent():
    # 默认配置：墨藏青、透明画布开启、细衬线显示、圆点虚线关闭、无柔焦。
    original = np.asarray(generate_demo.render("墨藏青", 1024, True))
    ours = render_array()
    assert core.DEFAULT_CONFIG["transparent"] is True
    assert np.array_equal(ours, original)


def test_solid_1024_matches_original_script_explicitly():
    original = np.asarray(generate_demo.render("墨藏青", 1024, False))
    ours = render_array({"transparent": False})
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
        "transparent": False,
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


def _ornament_counts(arr):
    """统计半径 464 / 452 两个槽位带内与细线同色的精确像素数。"""
    yy, xx = np.mgrid[0:1024, 0:1024]
    radius = np.hypot(xx + 0.5 - 512, yy + 0.5 - 512)
    line_rgb = np.array(core.hex_to_rgb("#00CC88"), dtype=np.uint8)
    match = np.all(arr[..., :3] == line_rgb, axis=-1)
    outer = int((match & (np.abs(radius - core.ORNAMENT_OUTER_MID) <= 3)).sum())
    inner = int((match & (np.abs(radius - core.ORNAMENT_INNER_MID) <= 3)).sum())
    return outer, inner


def test_dot_circle_toggles_and_expands_to_hairline_slot_when_alone():
    base_config = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#AA00BB",
        "line": "#00CC88",
        "center": "#FFEEDD",
        "transparent": True,
        "size": 1024,
    }
    line_only = render_array({**base_config, "showLine": True, "showDot": False})
    dot_only = render_array({**base_config, "showLine": False, "showDot": True})
    both = render_array({**base_config, "showLine": True, "showDot": True, "swapOrnaments": False})
    both_swapped = render_array({**base_config, "showLine": True, "showDot": True, "swapOrnaments": True})
    none = render_array({**base_config, "showLine": False, "showDot": False})

    line_outer, line_inner = _ornament_counts(line_only)
    dot_outer, dot_inner = _ornament_counts(dot_only)
    both_outer, both_inner = _ornament_counts(both)
    swapped_outer, swapped_inner = _ornament_counts(both_swapped)
    none_outer, none_inner = _ornament_counts(none)

    # 细衬线单独显示：占据外圈原位（R 464），内圈为空。
    assert line_outer > 5000 and line_inner == 0
    # 圆点单独显示：自动外撑到细衬线原外圈位（R 464），内圈没有残留。
    assert dot_outer > 0 and dot_inner == 0
    assert dot_outer < line_outer  # 圆点是离散点阵，不是整圈实线
    # 两者同时显示：默认外圈细衬线 + 内圈圆点。
    assert both_outer == line_outer and both_inner > 0
    # 对调后：外圈变为圆点，内圈变为实线。
    assert swapped_outer > 0 and swapped_outer < line_outer
    assert swapped_inner > both_inner
    # 两项都关闭：两个槽位都没有细线色像素。
    assert none_outer == 0 and none_inner == 0


def test_dot_ring_render_is_resolution_independent_and_blur_safe():
    config = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#AA00BB",
        "line": "#00CC88",
        "center": "#FFEEDD",
        "transparent": True,
        "showLine": False,
        "showDot": True,
        "size": 512,
    }
    crisp = render_array(config)
    soft = render_array({**config, "blur": 10})

    # 512 下外圈槽位（1024 基准 R464 → 实际 R232）仍能看到圆点色。
    yy, xx = np.mgrid[0:512, 0:512]
    radius = np.hypot(xx + 0.5 - 256, yy + 0.5 - 256)
    line_rgb = np.array(core.hex_to_rgb("#00CC88"), dtype=np.float64)
    band = np.abs(radius - core.ORNAMENT_OUTER_MID / 2) <= 3
    assert np.any(np.all(np.abs(crisp[..., :3] - line_rgb) <= 2, axis=-1) & band)
    # 柔焦只改变圆内 RGB，不改变透明轮廓。
    assert np.array_equal(crisp[..., 3], soft[..., 3])
    assert not np.array_equal(crisp[..., :3], soft[..., :3])


def test_dot_density_changes_dot_count():
    base_config = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#AA00BB",
        "line": "#00CC88",
        "center": "#FFEEDD",
        "transparent": True,
        "size": 1024,
        "showLine": False,
        "showDot": True,
    }
    counts = []
    for dot_count in (24, 72, 180):
        arr = render_array({**base_config, "dotCount": dot_count})
        outer, inner = _ornament_counts(arr)
        assert inner == 0
        counts.append(outer)
    assert counts[0] < counts[1] < counts[2]
    # 180 点相对 24 点应有明显更多的细线色像素。
    assert counts[2] > counts[0] * 3
    # 密度不影响细衬线实线（开关仍然有效）。
    line_only = render_array({**base_config, "showLine": True, "showDot": False})
    assert _ornament_counts(line_only)[0] > 5000


def test_blur_start_moves_blur_boundary_inward():
    base_config = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#FFFFFF",
        "line": "#00CC88",
        "center": "#FFEEDD",
        "transparent": False,
        "size": 512,
        "blur": 8,
    }
    crisp = render_array({**base_config, "blur": 0, "blurStart": 0})
    full = render_array({**base_config, "blurStart": 0})
    shifted = render_array({**base_config, "blurStart": 40})
    deeper = render_array({**base_config, "blurStart": 80})
    single_slot = core.render_avatar({**base_config, "blur": 0, "blurStart": 80})

    assert np.array_equal(single_slot.tobytes(), core.render_avatar({**base_config, "blur": 0, "blurStart": 0}).tobytes())
    assert np.array_equal(shifted[..., 3], crisp[..., 3])   # 透明轮廓不受影响
    assert np.array_equal(full[..., 3], crisp[..., 3])

    yy, xx = np.mgrid[0:512, 0:512]
    radius = np.hypot(xx + 0.5 - 256, yy + 0.5 - 256) / 0.5  # 换算到 1024 基准半径

    # 柔焦起始点内移到 40px：外圈 478–498 完全保持清晰，默认从圆周开始则会模糊。
    outer_band = (radius >= 478) & (radius <= 498)
    assert np.array_equal(shifted[outer_band][:, :3], crisp[outer_band][:, :3])
    assert not np.array_equal(full[outer_band][:, :3], crisp[outer_band][:, :3])

    # 起始圈以内（细线附近的 448–462 环带）与从圆周开始的全柔焦结果一致；
    # 继续内移到 80px 后，外围 434 以外保持清晰，40px 与 80px 在过渡区存在明确差异。
    inner_band = (radius >= 448) & (radius <= 462)
    assert np.array_equal(shifted[inner_band][:, :3], full[inner_band][:, :3])
    assert not np.array_equal(shifted[inner_band][:, :3], crisp[inner_band][:, :3])
    deep_band = (radius >= 434) & (radius <= 450)
    assert np.array_equal(deeper[deep_band][:, :3], crisp[deep_band][:, :3])
    assert not np.array_equal(deeper[deep_band][:, :3], shifted[deep_band][:, :3])
    assert np.array_equal(deeper, deeper[:, ::-1, :])


def test_preset_helper_and_default_config():
    cfg = core.preset_to_config("ink-navy")
    assert cfg["base"] == "#05132E"
    assert cfg["ring"] == "#FFFFFF"
    assert cfg["line"] == "#F0C84A"
    assert cfg["transparent"] is True
    assert cfg["showLine"] is True
    assert cfg["showDot"] is False
    assert cfg["swapOrnaments"] is False
    assert cfg["dotCount"] == core.DOT_COUNT
    assert cfg["blur"] == 0
    assert cfg["blurStart"] == 0.0
    with pytest.raises(core.ConfigError):
        core.preset_to_config("does-not-exist")


@pytest.mark.parametrize(
    "payload, message_part",
    [
        ({"base": "navy"}, "base"),
        ({"base": "#12345"}, "base"),
        ({"base": 123}, "base"),
        ({"transparent": "yes"}, "transparent"),
        ({"showLine": "false"}, "showLine"),
        ({"showDot": 1}, "showDot"),
        ({"swapOrnaments": "true"}, "swapOrnaments"),
        ({"dotCount": 23}, "dotCount"),
        ({"dotCount": 181}, "dotCount"),
        ({"dotCount": 72.5}, "dotCount"),
        ({"dotCount": True}, "dotCount"),
        ({"blur": True}, "blur"),
        ({"blur": -1}, "blur"),
        ({"blur": 33}, "blur"),
        ({"blur": float("nan")}, "blur"),
        ({"blurStart": -1}, "blurStart"),
        ({"blurStart": 181}, "blurStart"),
        ({"blurStart": "10"}, "blurStart"),
        ({"blurStart": True}, "blurStart"),
        ({"blurStart": float("inf")}, "blurStart"),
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
    assert cfg["transparent"] is True
    assert cfg["showLine"] is True
    assert cfg["showDot"] is False
    assert cfg["swapOrnaments"] is False
    assert cfg["dotCount"] == 72
    assert cfg["size"] == 1024
    assert cfg["blur"] == 0.0
    assert cfg["blurStart"] == 0.0


def test_client_config_exposes_presets_and_geometry():
    data = core.client_config()
    assert len(data["presets"]) == 10
    assert data["default"]["base"] == "#05132E"
    assert data["default"]["transparent"] is True
    assert data["default"]["showLine"] is True
    assert data["default"]["showDot"] is False
    assert data["default"]["swapOrnaments"] is False
    assert data["default"]["dotCount"] == 72
    assert data["default"]["blurStart"] == 0.0
    assert data["geometry"]["R_EDGE"] == core.R_EDGE
    assert data["geometry"]["ORNAMENT_OUTER_MID"] == core.ORNAMENT_OUTER_MID
    assert data["geometry"]["ORNAMENT_INNER_MID"] == core.ORNAMENT_INNER_MID
    assert data["geometry"]["DOT_COUNT"] == core.DOT_COUNT
    assert data["geometry"]["BLUR_START_FEATHER"] == core.BLUR_START_FEATHER
    assert data["limits"]["sizeOptions"] == [128, 256, 512, 1024, 2048, 4096]
    assert data["limits"]["dotCountMin"] == 24
    assert data["limits"]["dotCountMax"] == 180
    assert data["limits"]["blurStartMin"] == 0
    assert data["limits"]["blurStartMax"] == 180
    assert data["limits"]["sizeMin"] == 128
    # 返回的是副本，外部修改不会污染模块内部表
    data["presets"][0]["colors"]["base"] = "#000000"
    assert core.PRESETS[0]["colors"]["base"] == "#05132E"