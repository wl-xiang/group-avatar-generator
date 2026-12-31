"""核心渲染测试：原脚本逐像素一致性、六层独立取色、圆点独立配色、透明通道与柔焦。"""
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
        "dot": "#FF44AA",
        "center": "#FFEEDD",
        "transparent": False,
        "showLine": True,
        "showDot": True,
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
    assert pixel_at_y(60) == core.hex_to_rgb("#FF44AA")          # 内圈圆点（R≈452，角度 90° 的圆点）
    assert pixel_at_y(512) == core.hex_to_rgb("#FFEEDD")         # 中心圆底
    assert arr[..., 3].min() == 255 and arr[..., 3].max() == 255


def test_dot_color_defaults_to_line_color_for_legacy_configs():
    cfg = core.normalize_config({"line": "#00cc88"})
    assert cfg["dot"] == "#00CC88"
    assert cfg["gradients"]["dot"]["color2"] == "#00CC88"

    legacy = {"showLine": True, "showDot": True, "line": "#00CC88", "size": 512}
    explicit = {**legacy, "dot": "#00CC88"}
    assert np.array_equal(render_array(legacy), render_array(explicit))


def test_dot_color_and_gradient_are_independent_from_hairline():
    base = {
        "size": 512,
        "transparent": True,
        "showLine": True,
        "showDot": True,
        "line": "#00CC88",
        "dot": "#FF44AA",
    }
    solid = render_array(base)
    swapped = render_array({**base, "line": "#FF44AA", "dot": "#00CC88"})
    assert not np.array_equal(solid, swapped)

    # 只改变圆点渐变的辅色，圆点变化而细衬线保持原色。
    graded = render_array({
        **base,
        "gradients": {"dot": {"enabled": True, "color2": "#2200FF", "pattern": "linear", "angle": 90}},
    })
    assert not np.array_equal(solid, graded)
    assert np.array_equal(solid[..., 3], graded[..., 3])

    # 圆点主辅色相同等于单色。
    same = render_array({
        **base,
        "gradients": {"dot": {"enabled": True, "color2": "#FF44AA", "pattern": "radial"}},
    })
    assert np.array_equal(solid, same)


def test_legacy_line_gradient_also_colors_dots_when_dot_gradient_omitted():
    legacy = {
        "size": 512,
        "showLine": True,
        "showDot": True,
        "line": "#F0C84A",
        "gradients": {"line": {"enabled": True, "color2": "#FF00FF", "pattern": "conic", "angle": 60}},
    }
    migrated = {
        **legacy,
        "gradients": {
            **legacy["gradients"],
            "dot": {**legacy["gradients"]["line"]},
        },
    }
    assert core.normalize_config(legacy)["gradients"]["dot"] == core.normalize_config(legacy)["gradients"]["line"]
    assert np.array_equal(render_array(legacy), render_array(migrated))


def test_explicit_dot_color_does_not_inherit_line_gradient_when_dot_gradient_omitted():
    explicit = {
        "size": 512,
        "showLine": True,
        "showDot": True,
        "dot": "#22D3EE",
        "line": "#F0C84A",
        "gradients": {"line": {"enabled": True, "color2": "#FF00FF", "pattern": "conic", "angle": 60}},
    }
    cfg = core.normalize_config(explicit)
    assert cfg["dot"] == "#22D3EE"
    assert cfg["gradients"]["dot"]["enabled"] is False
    assert cfg["gradients"]["dot"]["color2"] == "#22D3EE"
    assert np.array_equal(render_array(explicit), render_array({
        **explicit,
        "gradients": {**explicit["gradients"], "dot": {"enabled": False}},
    }))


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


@pytest.mark.parametrize("size", [48, 128, 256, 512, 1024])
def test_ui_size_options_render_at_requested_dimensions(size):
    image = core.render_avatar({"size": size})
    assert image.size == (size, size)


@pytest.mark.parametrize("size", [16, 48, 100, 300, 777, 1024])
def test_custom_sizes_render_at_requested_dimensions(size):
    image = core.render_avatar({"size": size})
    assert image.size == (size, size)
    arr = np.asarray(image)
    assert arr[size // 2, size // 2, 3] == 255


def test_48_size_keeps_circle_structure_and_antialiases():
    config = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#AA00BB",
        "line": "#00CC88",
        "center": "#FFEEDD",
        "transparent": False,
        "size": 48,
    }
    arr = render_array(config)
    assert arr.shape == (48, 48, 4)
    # 圆外仍是画布背景，圆心仍是中心圆底色。
    assert tuple(int(v) for v in arr[0, 0, :3]) == core.hex_to_rgb("#112233")
    assert tuple(int(v) for v in arr[24, 24, :3]) == core.hex_to_rgb("#FFEEDD")
    # 细衬线（0.1875px）在 48px 下仍参与解析抗锯齿，而不是被丢弃。
    without_line = render_array({**config, "line": config["base"]})
    assert not np.array_equal(arr, without_line)


def test_size_options_exclude_large_and_include_48():
    assert 48 in core.SIZE_OPTIONS
    assert 2048 not in core.SIZE_OPTIONS
    assert 4096 not in core.SIZE_OPTIONS
    assert core.SIZE_OPTIONS == tuple(sorted(core.SIZE_OPTIONS))
    assert core.SIZE_MIN <= 48
    assert core.SIZE_MAX == 1024


@pytest.mark.parametrize("size,nest_size", [(48, 96), (128, 256), (512, 1024), (256, 300)])
def test_nest_white_defaults_to_double_and_centers_avatar(size, nest_size):
    # 默认白底边长 = 2 × 头像尺寸；自定义白底尺寸则按指定值输出。
    payload = {"size": size, "nestWhite": True}
    if nest_size != size * 2:
        payload["nestSize"] = nest_size
    cfg = core.normalize_config(payload)
    assert cfg["nestSize"] == nest_size

    image = core.render_avatar(payload)
    assert image.size == (nest_size, nest_size)
    arr = np.asarray(image)
    assert image.mode == "RGBA"
    assert arr[..., 3].min() == 255          # 白底不透明
    assert tuple(int(v) for v in arr[0, 0]) == (255, 255, 255, 255)
    assert tuple(int(v) for v in arr[-1, -1]) == (255, 255, 255, 255)

    # 头像居中：不透明像素与原头像逐像素一致，圆外透明像素透出纯白底。
    avatar = np.asarray(core.render_avatar({"size": size, "nestWhite": False}))
    left = (nest_size - size) // 2
    top = (nest_size - size) // 2
    region = arr[top:top + size, left:left + size]
    opaque = avatar[..., 3] == 255
    transparent = avatar[..., 3] == 0
    assert opaque.any() and transparent.any()
    assert np.array_equal(region[opaque][:, :3], avatar[opaque][:, :3])
    assert np.all(region[transparent][:, :3] == 255)


def test_nest_white_with_solid_avatar_background_and_alpha_corners():
    payload = {
        "size": 128,
        "nestWhite": True,
        "nestSize": 256,
        "transparent": False,
        "background": "#112233",
        "base": "#102030",
        "center": "#FFEEDD",
    }
    arr = render_array(payload)
    assert tuple(int(v) for v in arr[0, 0]) == (255, 255, 255, 255)
    # 头像自身的正方形背景位于中心 [64, 192)，其角落是背景色而不是白色。
    assert tuple(int(v) for v in arr[65, 65, :3]) == core.hex_to_rgb("#112233")
    # 正方形外紧邻的一圈保持纯白。
    assert tuple(int(v) for v in arr[63, 63, :3]) == (255, 255, 255)
    assert tuple(int(v) for v in arr[192, 64, :3]) == (255, 255, 255)
    assert tuple(int(v) for v in arr[128, 128, :3]) == core.hex_to_rgb("#FFEEDD")


def test_nest_white_disabled_keeps_avatar_size_unchanged():
    default = core.normalize_config({"size": 256})
    assert default["nestWhite"] is False
    assert core.render_avatar({"size": 256}).size == (256, 256)
    # 关闭时 nestSize 只是校验与保存，不影响输出尺寸。
    image = core.render_avatar({"size": 256, "nestWhite": False, "nestSize": 777})
    assert image.size == (256, 256)
    assert np.array_equal(np.asarray(image), np.asarray(core.render_avatar({"size": 256})))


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


def test_ring_can_be_hidden_and_inner_ornaments_expand_outward():
    base_config = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#AA00BB",
        "line": "#00CC88",
        "dot": "#FF44AA",
        "center": "#FFEEDD",
        "transparent": False,
        "showRing": True,
        "showLine": True,
        "showDot": True,
        "size": 1024,
    }
    ring_on = render_array(base_config)
    ring_off = render_array({**base_config, "showRing": False})

    assert np.array_equal(ring_on[..., 3], ring_off[..., 3])  # 透明轮廓不变
    # 粗环中部（R≈488.5）：显示时为环色，隐藏后露出圆底。
    assert tuple(int(v) for v in ring_on[23, 512, :3]) == core.hex_to_rgb("#AA00BB")
    assert tuple(int(v) for v in ring_off[23, 512, :3]) == core.hex_to_rgb("#102030")
    # 粗环显示时：外圈细衬线 R≈463.5，内圈圆点 R≈451.5。
    assert tuple(int(v) for v in ring_on[48, 512, :3]) == core.hex_to_rgb("#00CC88")
    assert tuple(int(v) for v in ring_on[60, 512, :3]) == core.hex_to_rgb("#FF44AA")
    # 粗环隐藏时：细衬线外沿贴到原粗环外沿 R500（中心 R497.5），圆点内退一个节距到 R485.5。
    assert tuple(int(v) for v in ring_off[14, 512, :3]) == core.hex_to_rgb("#00CC88")
    assert tuple(int(v) for v in ring_off[26, 512, :3]) == core.hex_to_rgb("#FF44AA")

    cfg_off = core.normalize_config({**base_config, "showRing": False})
    assert core.ornament_slots(cfg_off) == {"line": 497.5, "dot": 485.5}
    assert core.ornament_slots({**cfg_off, "swapOrnaments": True}) == {"line": 485.5, "dot": 497.5}
    assert core.ornament_slots({**cfg_off, "showLine": False}) == {"line": None, "dot": 497.5}
    assert core.ornament_slots({**cfg_off, "showDot": False}) == {"line": 497.5, "dot": None}
    assert core.ornament_slots({**cfg_off, "showLine": False, "showDot": False}) == {"line": None, "dot": None}


def test_ring_hidden_expansion_uses_configured_ring_outer_radius_with_original_floor():
    # 隐藏粗环且配置很窄时，外圈槽位仍不低于原细衬线位 R464，不会反而向内缩。
    narrow = core.normalize_config({"showRing": False, "showLine": True, "showDot": False, "ringGap": 0, "ringWidth": 4})
    assert core.ring_radii(narrow) == (462.0, 466.0)
    assert core.ornament_slots(narrow)["line"] == core.ORNAMENT_OUTER_MID
    # 配置较宽粗环并隐藏后，装饰外沿贴到该粗环外沿。
    wide = core.normalize_config({"showRing": False, "showLine": True, "showDot": True, "ringGap": 8, "ringWidth": 34})
    assert core.ring_radii(wide) == (470.0, 504.0)
    assert core.ornament_slots(wide) == {"line": 501.5, "dot": 489.5}


def test_ornament_gap_moves_pair_and_overrides_hidden_expansion():
    cfg = core.normalize_config({"showRing": True, "showLine": True, "showDot": True, "ornamentGap": 8})
    assert cfg["ornamentGap"] == 8.0
    assert core.ornament_slots(cfg) == {"line": 470.0, "dot": 458.0}
    assert core.ornament_slots({**cfg, "swapOrnaments": True}) == {"line": 458.0, "dot": 470.0}
    assert core.ornament_slots({**cfg, "showLine": False}) == {"line": None, "dot": 470.0}
    assert core.ornament_slots({**cfg, "showDot": False}) == {"line": 470.0, "dot": None}
    # 显式指定 ornamentGap 后，即使粗环隐藏也不再自动外延，仍按指定距 Logo 边缘放置。
    hidden = core.normalize_config({"showRing": False, "showLine": True, "showDot": True, "ornamentGap": 8})
    assert core.ornament_slots(hidden) == {"line": 470.0, "dot": 458.0}
    # null 表示恢复自动规则，与省略字段一致。
    auto = core.normalize_config({"showRing": False, "showLine": True, "showDot": True, "ornamentGap": None})
    assert auto["ornamentGap"] is None
    assert core.ornament_slots(auto) == {"line": 497.5, "dot": 485.5}


def test_ornament_gap_render_changes_ring_pixels_and_default_stays_identical():
    base = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#AA00BB",
        "line": "#00CC88",
        "dot": "#FF44AA",
        "center": "#FFEEDD",
        "transparent": False,
        "showRing": True,
        "showLine": True,
        "showDot": True,
        "size": 1024,
    }
    default_arr = render_array(base)
    auto_arr = render_array({**base, "ornamentGap": None})
    assert np.array_equal(default_arr, auto_arr)
    moved_arr = render_array({**base, "ornamentGap": 10})
    assert not np.array_equal(default_arr, moved_arr)
    # 默认细衬线在 R≈463.5 处为线色；外移到距 Logo 10 px（中心 R472）后该半径附近让位给环距留白。
    assert tuple(int(v) for v in default_arr[48, 512, :3]) == core.hex_to_rgb("#00CC88")
    assert tuple(int(v) for v in moved_arr[48, 512, :3]) == core.hex_to_rgb("#102030")
    assert tuple(int(v) for v in moved_arr[39, 512, :3]) == core.hex_to_rgb("#00CC88")  # R≈472.5


def test_ring_gap_and_width_move_ring_radii():
    base_config = {
        "background": "#112233",
        "base": "#102030",
        "ring": "#AA00BB",
        "line": "#00CC88",
        "dot": "#FF44AA",
        "center": "#FFEEDD",
        "transparent": False,
        "showRing": True,
        "showLine": False,
        "showDot": False,
        "size": 1024,
    }
    cfg = core.normalize_config({**base_config, "ringGap": 10, "ringWidth": 8})
    assert cfg["ringGap"] == 10.0 and cfg["ringWidth"] == 8.0
    assert core.ring_radii(cfg) == (472.0, 480.0)
    arr = render_array({**base_config, "ringGap": 10, "ringWidth": 8})

    assert tuple(int(v) for v in arr[36, 512, :3]) == core.hex_to_rgb("#AA00BB")  # R≈475.5 环内
    assert tuple(int(v) for v in arr[30, 512, :3]) == core.hex_to_rgb("#102030")  # R≈481.5 环外
    assert tuple(int(v) for v in arr[45, 512, :3]) == core.hex_to_rgb("#102030")  # R≈466.5 环距留白
    assert tuple(int(v) for v in arr[60, 512, :3]) == core.hex_to_rgb("#FFEEDD")  # R≈451.5 中心圆底


def test_ring_width_min_equals_hairline_and_band_sum_is_enforced():
    assert core.RING_WIDTH_MIN == core.ORNAMENT_THICKNESS == 4
    assert core.RING_WIDTH_DEFAULT == 22 and core.RING_GAP_DEFAULT == 16
    assert core.ring_radii(core.DEFAULT_CONFIG) == (core.R_RING_IN, core.R_RING_OUT)
    # 最小粗细等于细衬线宽度，合法；环距 0 + 环宽 42 占满可用径向带宽，合法。
    assert core.normalize_config({"ringWidth": 4})["ringWidth"] == 4.0
    max_cfg = core.normalize_config({"ringWidth": 42, "ringGap": 0})
    assert core.ring_radii(max_cfg) == (core.R_GOLD_IN, core.R_EDGE)
    assert core.normalize_config({"ringWidth": 4, "ringGap": 38})["ringGap"] == 38.0

    thin = render_array({
        "background": "#112233", "base": "#102030", "ring": "#AA00BB", "center": "#FFEEDD",
        "transparent": False, "showRing": True, "showLine": False, "showDot": False,
        "size": 1024, "ringGap": 0, "ringWidth": 4,
    })
    assert tuple(int(v) for v in thin[48, 512, :3]) == core.hex_to_rgb("#AA00BB")  # R≈463.5
    assert tuple(int(v) for v in thin[52, 512, :3]) == core.hex_to_rgb("#FFEEDD")  # R≈459.5 进入中心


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
    assert cfg["dot"] == "#F0C84A"
    assert cfg["transparent"] is True
    assert cfg["showRing"] is True
    assert cfg["showLine"] is True
    assert cfg["showDot"] is False
    assert cfg["swapOrnaments"] is False
    assert cfg["dotCount"] == core.DOT_COUNT
    assert cfg["ringWidth"] == core.RING_WIDTH_DEFAULT
    assert cfg["ringGap"] == core.RING_GAP_DEFAULT
    assert cfg["ornamentGap"] is None
    assert cfg["blur"] == 0
    assert cfg["blurStart"] == 0.0
    assert cfg["nestWhite"] is False
    assert cfg["nestSize"] is None
    with pytest.raises(core.ConfigError):
        core.preset_to_config("does-not-exist")


@pytest.mark.parametrize(
    "payload, message_part",
    [
        ({"base": "navy"}, "base"),
        ({"base": "#12345"}, "base"),
        ({"base": 123}, "base"),
        ({"dot": "cyan"}, "dot"),
        ({"dot": "#12345"}, "dot"),
        ({"transparent": "yes"}, "transparent"),
        ({"showRing": "yes"}, "showRing"),
        ({"showRing": 1}, "showRing"),
        ({"showLine": "false"}, "showLine"),
        ({"showDot": 1}, "showDot"),
        ({"swapOrnaments": "true"}, "swapOrnaments"),
        ({"ringWidth": 3}, "ringWidth"),
        ({"ringWidth": 43}, "ringWidth"),
        ({"ringWidth": True}, "ringWidth"),
        ({"ringWidth": "22"}, "ringWidth"),
        ({"ringWidth": float("inf")}, "ringWidth"),
        ({"ringGap": -1}, "ringGap"),
        ({"ringGap": 39}, "ringGap"),
        ({"ringGap": "16"}, "ringGap"),
        ({"ringGap": float("nan")}, "ringGap"),
        ({"ringWidth": 30, "ringGap": 20}, "之和"),
        ({"ornamentGap": -0.5}, "ornamentGap"),
        ({"ornamentGap": 40}, "ornamentGap"),
        ({"ornamentGap": "6"}, "ornamentGap"),
        ({"ornamentGap": True}, "ornamentGap"),
        ({"ornamentGap": float("nan")}, "ornamentGap"),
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
        ({"gradients": "yes"}, "gradients"),
        ({"gradients": {"glow": {"enabled": True}}}, "未知图层"),
        ({"gradients": {"base": "red"}}, "gradients.base"),
        ({"gradients": {"base": {"unknown": 1}}}, "未知配置项"),
        ({"gradients": {"base": {"enabled": "yes"}}}, "gradients.base.enabled"),
        ({"gradients": {"base": {"color2": "red"}}}, "gradients.base.color2"),
        ({"gradients": {"base": {"pattern": "diamond"}}}, "gradients.base.pattern"),
        ({"gradients": {"base": {"angle": -1}}}, "gradients.base.angle"),
        ({"gradients": {"base": {"angle": 361}}}, "gradients.base.angle"),
        ({"gradients": {"base": {"angle": "90"}}}, "gradients.base.angle"),
        ({"gradients": {"base": {"angle": True}}}, "gradients.base.angle"),
        ({"gradients": {"base": {"angle": float("nan")}}}, "gradients.base.angle"),
        ({"gradients": {"base": {"focusX": -0.1}}}, "gradients.base.focusX"),
        ({"gradients": {"base": {"focusY": 1.01}}}, "gradients.base.focusY"),
        ({"gradients": {"base": {"focusX": "0.5"}}}, "gradients.base.focusX"),
        ({"nestWhite": "yes"}, "nestWhite"),
        ({"nestWhite": 1}, "nestWhite"),
        ({"nestSize": 512}, "nestSize"),
        ({"nestSize": 4097}, "nestSize"),
        ({"nestSize": 1024.5}, "nestSize"),
        ({"nestSize": "2048"}, "nestSize"),
        ({"nestSize": True}, "nestSize"),
        ({"size": 16, "nestSize": 8}, "nestSize"),
        ({"size": 8}, "size"),
        ({"size": 1025}, "size"),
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
    assert cfg["dot"] == "#00FF00"
    assert cfg["base"] == core.DEFAULT_CONFIG["base"]
    assert cfg["transparent"] is True
    assert cfg["showRing"] is True
    assert cfg["showLine"] is True
    assert cfg["showDot"] is False
    assert cfg["swapOrnaments"] is False
    assert cfg["dotCount"] == 72
    assert cfg["ringWidth"] == 22.0
    assert cfg["ringGap"] == 16.0
    assert cfg["size"] == 1024
    assert cfg["nestWhite"] is False
    assert cfg["nestSize"] == 2048
    assert cfg["blur"] == 0.0
    assert cfg["blurStart"] == 0.0
    assert cfg["centerGlass"] == 0.0
    assert set(cfg["gradients"]) == set(core.COLOR_KEYS)
    assert all(entry["enabled"] is False for entry in cfg["gradients"].values())


def test_partial_gradient_config_is_filled_with_defaults():
    cfg = core.normalize_config({
        "gradients": {
            "base": {"enabled": True, "color2": "#123456", "pattern": "radial", "angle": 45, "focusX": 0.25},
        },
    })
    assert cfg["gradients"]["base"] == {
        "enabled": True,
        "color2": "#123456",
        "pattern": "radial",
        "angle": 45.0,
        "focusX": 0.25,
        "focusY": 0.5,
    }
    assert cfg["gradients"]["ring"] == {
        "enabled": False,
        "color2": core.DEFAULT_CONFIG["ring"],
        "pattern": "linear",
        "angle": 135.0,
        "focusX": 0.5,
        "focusY": 0.5,
    }


def test_client_config_exposes_presets_and_geometry():
    data = core.client_config()
    assert len(data["presets"]) == 10
    assert data["default"]["base"] == "#05132E"
    assert data["default"]["dot"] == data["default"]["line"]
    assert [layer["key"] for layer in data["layers"]] == ["background", "base", "ring", "line", "dot", "center"]
    assert data["default"]["transparent"] is True
    assert data["default"]["showRing"] is True
    assert data["default"]["ringWidth"] == 22.0
    assert data["default"]["ringGap"] == 16.0
    assert data["default"]["ornamentGap"] is None
    assert data["default"]["nestWhite"] is False
    assert data["default"]["nestSize"] is None
    assert data["default"]["showLine"] is True
    assert data["default"]["showDot"] is False
    assert data["default"]["swapOrnaments"] is False
    assert data["default"]["dotCount"] == 72
    assert data["default"]["blurStart"] == 0.0
    assert set(data["default"]["gradients"]) == set(core.COLOR_KEYS)
    assert all(entry["enabled"] is False for entry in data["default"]["gradients"].values())
    assert all(
        data["default"]["gradients"][key]["color2"] == data["default"][key]
        for key in core.COLOR_KEYS
    )
    assert [item["id"] for item in data["gradientPatterns"]] == [
        "linear", "radial", "conic", "rays", "ripple", "river", "tornado", "clouds",
    ]
    rays_meta = next(item for item in data["gradientPatterns"] if item["id"] == "rays")
    assert rays_meta["name"] == "放射纹"
    assert rays_meta["usesAngle"] is True
    assert not any(item["name"] == "斜纹" for item in data["gradientPatterns"])
    assert all("name" in item and "desc" in item for item in data["gradientPatterns"])
    assert [item["usesAngle"] for item in data["gradientPatterns"]] == [
        True, False, True, True, False, True, True, False,
    ]
    assert data["geometry"]["R_EDGE"] == core.R_EDGE
    assert data["geometry"]["ORNAMENT_OUTER_MID"] == core.ORNAMENT_OUTER_MID
    assert data["geometry"]["ORNAMENT_INNER_MID"] == core.ORNAMENT_INNER_MID
    assert data["geometry"]["ORNAMENT_LOGO_GAP_DEFAULT"] == core.ORNAMENT_LOGO_GAP_DEFAULT
    assert data["geometry"]["ORNAMENT_GAP_MIN"] == core.ORNAMENT_GAP_MIN
    assert data["geometry"]["ORNAMENT_GAP_MAX"] == core.ORNAMENT_GAP_MAX
    assert data["geometry"]["RIPPLE_PERIOD"] == core.RIPPLE_PERIOD
    assert data["geometry"]["RIVER_WIDTH"] == core.RIVER_WIDTH
    assert data["geometry"]["TORNADO_ARMS"] == core.TORNADO_ARMS
    assert data["geometry"]["TORNADO_PITCH"] == core.TORNADO_PITCH
    assert data["geometry"]["DOT_COUNT"] == core.DOT_COUNT
    assert data["geometry"]["BLUR_START_FEATHER"] == core.BLUR_START_FEATHER
    assert data["geometry"]["RAY_COUNT"] == core.RAY_COUNT
    assert data["geometry"]["CENTER_GLASS_MIN"] == core.CENTER_GLASS_MIN
    assert data["geometry"]["CENTER_GLASS_MAX"] == core.CENTER_GLASS_MAX
    assert data["geometry"]["RING_WIDTH_DEFAULT"] == 22
    assert data["geometry"]["RING_GAP_DEFAULT"] == 16
    assert data["geometry"]["RADIAL_BAND"] == 42
    assert data["limits"]["ringWidthMin"] == 4
    assert data["limits"]["ringWidthMax"] == 42
    assert data["limits"]["ringGapMin"] == 0
    assert data["limits"]["ringGapMax"] == 38
    assert data["limits"]["ringBand"] == 42
    assert data["limits"]["ornamentGapMin"] == 0
    assert data["limits"]["ornamentGapMax"] == 39.5
    assert data["limits"]["ornamentGapDefault"] == 2
    assert data["limits"]["sizeOptions"] == [48, 128, 256, 512, 1024]
    assert data["limits"]["nestSizeMax"] == core.NEST_SIZE_MAX
    assert data["limits"]["nestSizeFactor"] == 2
    assert data["limits"]["nestSizeMin"] == core.SIZE_MIN
    assert data["limits"]["dotCountMin"] == 24
    assert data["limits"]["dotCountMax"] == 180
    assert data["limits"]["blurStartMin"] == 0
    assert data["limits"]["blurStartMax"] == 180
    assert data["limits"]["gradientAngleMin"] == 0
    assert data["limits"]["gradientAngleMax"] == 360
    assert data["limits"]["gradientFocusMin"] == 0
    assert data["limits"]["gradientFocusMax"] == 1
    assert data["limits"]["rayCount"] == core.RAY_COUNT
    assert data["limits"]["centerGlassMin"] == core.CENTER_GLASS_MIN
    assert data["limits"]["centerGlassMax"] == core.CENTER_GLASS_MAX
    assert data["limits"]["sizeMin"] == 16
    assert data["limits"]["sizeMax"] == 1024
    # 返回的是副本，外部修改不会污染模块内部表
    data["presets"][0]["colors"]["base"] = "#000000"
    data["default"]["gradients"]["base"]["enabled"] = True
    assert core.PRESETS[0]["colors"]["base"] == "#05132E"
    assert core.DEFAULT_CONFIG["gradients"]["base"]["enabled"] is False


def test_default_and_preset_gradients_are_disabled_and_follow_colors():
    cfg = core.preset_to_config("ink-navy")
    assert all(entry["enabled"] is False for entry in cfg["gradients"].values())
    assert cfg["gradients"]["base"]["color2"] == cfg["base"]
    assert cfg["gradients"]["ring"]["color2"] == cfg["ring"]
    for preset in core.PRESETS:
        assert set(preset["gradients"]) == set(core.COLOR_KEYS)
        for key in core.COLOR_KEYS:
            assert preset["gradients"][key]["enabled"] is False
            assert preset["gradients"][key]["color2"] == preset["colors"][key]


def _gradient_config(pattern, *, angle=90.0, fx=0.5, fy=0.5, color2="#000000"):
    return {
        "background": "#000000",
        "base": "#FFFFFF",
        "ring": "#FFFFFF",
        "line": "#000000",
        "center": "#000000",
        "transparent": True,
        "showLine": False,
        "showDot": False,
        "size": 512,
        "gradients": {
            "base": {
                "enabled": True,
                "color2": color2,
                "pattern": pattern,
                "angle": angle,
                "focusX": fx,
                "focusY": fy,
            },
        },
    }


def _band_sample(arr, canvas_angle_deg, size=512, radius=235):
    """采样圆底环带（半径 470/1024）上的像素；角度沿用 Canvas 约定（0° 向右、90° 向下）。"""
    angle = np.deg2rad(canvas_angle_deg)
    x = int(round(size / 2 + radius * np.cos(angle)))
    y = int(round(size / 2 + radius * np.sin(angle)))
    return tuple(int(v) for v in arr[y, x, :3])


@pytest.mark.parametrize("layer", core.COLOR_KEYS)
def test_each_layer_supports_two_color_gradient(layer):
    solid_config = {
        "size": 512,
        "transparent": False if layer == "background" else True,
        "showLine": True,
        "showDot": layer == "dot",
    }
    solid = render_array(solid_config)
    gradient = render_array({
        **solid_config,
        "gradients": {layer: {"enabled": True, "color2": "#FF00FF"}},
    })
    diff = np.any(gradient[..., :3] != solid[..., :3], axis=-1)
    assert int(diff.sum()) > 100
    assert np.array_equal(gradient[..., 3], solid[..., 3])  # 渐变不改变轮廓 alpha


def test_gradient_with_same_primary_and_secondary_matches_solid():
    solid = render_array({"size": 512, "transparent": False})
    same = render_array({
        "size": 512,
        "transparent": False,
        "gradients": {
            "background": {"enabled": True, "color2": "#000000", "pattern": "radial"},
            "base": {"enabled": True, "color2": "#05132E", "pattern": "linear"},
            "ring": {"enabled": True, "color2": "#FFFFFF", "pattern": "conic"},
            "line": {"enabled": True, "color2": "#F0C84A", "pattern": "rays"},
            "dot": {"enabled": True, "color2": "#F0C84A", "pattern": "linear"},
            "center": {"enabled": True, "color2": "#05132E", "pattern": "radial"},
        },
    })
    assert np.array_equal(same, solid)


def test_linear_gradient_direction_and_highlight_position():
    # 90° 指向右：右侧/左侧为辅色黑，上下为高亮主色白；0° 指向下则相反（上下辅色、左右主色）。
    angle_90 = render_array(_gradient_config("linear", angle=90))
    right, down, left, up = (
        _band_sample(angle_90, 0)[0],
        _band_sample(angle_90, 90)[0],
        _band_sample(angle_90, 180)[0],
        _band_sample(angle_90, 270)[0],
    )
    assert right < 50 and left < 50
    assert down > 220 and up > 220

    angle_0 = render_array(_gradient_config("linear", angle=0))
    right0, down0, left0, up0 = (
        _band_sample(angle_0, 0)[0],
        _band_sample(angle_0, 90)[0],
        _band_sample(angle_0, 180)[0],
        _band_sample(angle_0, 270)[0],
    )
    assert right0 > 220 and left0 > 220
    assert down0 < 50 and up0 < 50

    # 高亮位置从中心左移到 X=20% 后，左侧环带变亮、右侧变暗。
    shifted = render_array(_gradient_config("linear", angle=90, fx=0.2, fy=0.5))
    assert _band_sample(shifted, 180)[0] > 180
    assert _band_sample(shifted, 0)[0] < 60
    assert not np.array_equal(shifted, angle_90)


def test_radial_gradient_centers_on_highlight_position():
    centered = render_array(_gradient_config("radial", fx=0.5, fy=0.5))
    samples = [_band_sample(centered, deg)[0] for deg in range(0, 360, 45)]
    assert max(samples) - min(samples) <= 3  # 高亮居中时整个圆底环带等亮

    shifted = render_array(_gradient_config("radial", fx=0.25, fy=0.5))
    near_left = _band_sample(shifted, 180)[0]
    far_right = _band_sample(shifted, 0)[0]
    assert near_left > 180
    assert far_right < 70
    assert near_left - far_right > 130


def test_conic_gradient_rotates_with_direction_and_focus():
    c90 = render_array(_gradient_config("conic", angle=90))
    assert _band_sample(c90, 0)[0] > 240 and _band_sample(c90, 180)[0] < 20
    mid_up = _band_sample(c90, 270)[0]
    mid_down = _band_sample(c90, 90)[0]
    assert 100 <= mid_up <= 155 and 100 <= mid_down <= 155

    c0 = render_array(_gradient_config("conic", angle=0))
    assert _band_sample(c0, 270)[0] > 240 and _band_sample(c0, 90)[0] < 20
    assert not np.array_equal(c0, c90)

    shifted = render_array(_gradient_config("conic", angle=90, fx=0.25, fy=0.3))
    assert not np.array_equal(shifted, c90)


def test_rays_gradient_repeats_around_focus():
    arr = render_array(_gradient_config("rays", angle=0))
    profile = [_band_sample(arr, deg)[0] for deg in range(0, 360, 3)]
    assert max(profile) > 230
    assert min(profile) < 80
    # 12 条放射光束：整圈环带应出现多次明暗交替，而不是单调渐变。
    peaks = sum(1 for i in range(1, len(profile) - 1) if profile[i] > profile[i - 1] + 12 and profile[i] >= profile[i + 1] + 12)
    valleys = sum(1 for i in range(1, len(profile) - 1) if profile[i] < profile[i - 1] - 12 and profile[i] <= profile[i + 1] - 12)
    assert peaks >= 6 and valleys >= 6
    # 方向角 0° 向上的主色光束位于正上方（Canvas 270°），相邻谷值在 15° 偏移处。
    assert _band_sample(arr, 270)[0] > 220
    assert _band_sample(arr, 285)[0] < 40
    # 方向角 15°（顺时针）时主色光束转到正上方偏右 15°（Canvas 285°）。
    rotated = render_array(_gradient_config("rays", angle=15))
    assert not np.array_equal(arr, rotated)
    assert _band_sample(rotated, 285)[0] > 220
    assert _band_sample(rotated, 300)[0] < 40

    def center_rays(angle=0, fx=0.5, fy=0.5):
        return {
            "size": 512,
            "transparent": True,
            "showRing": False,
            "showLine": False,
            "showDot": False,
            "center": "#FFFFFF",
            "gradients": {
                "center": {
                    "enabled": True,
                    "color2": "#000000",
                    "pattern": "rays",
                    "angle": angle,
                    "focusX": fx,
                    "focusY": fy,
                },
            },
        }

    def polar(img, radius, deg):
        rad = np.deg2rad(deg)
        x = int(round(256 + radius * np.cos(rad)))
        y = int(round(256 + radius * np.sin(rad)))
        return int(img[y, x, 0])

    # 光束从高亮位置向外辐射：同一角度上、不同半径处的明暗相位一致。
    center = render_array(center_rays())
    for radius in (60, 150):
        assert polar(center, radius, 270) > 220
        assert polar(center, radius, 285) < 40
    # 方向角旋转光束，高亮位置改变放射原点。
    assert polar(render_array(center_rays(angle=90)), 150, 0) > 220
    shifted = render_array(center_rays(angle=0, fx=0.3, fy=0.4))
    assert not np.array_equal(center, shifted)
    assert not np.array_equal(arr, render_array(_gradient_config("linear", angle=0)))


def test_legacy_stripes_pattern_migrates_to_rays():
    cfg = core.normalize_config({
        "gradients": {"center": {"enabled": True, "color2": "#FF44AA", "pattern": "stripes", "angle": 40}},
    })
    assert cfg["gradients"]["center"]["pattern"] == "rays"
    legacy = {
        "size": 256,
        "gradients": {"center": {"enabled": True, "color2": "#FF44AA", "pattern": "stripes", "angle": 40}},
    }
    migrated = {
        "size": 256,
        "gradients": {"center": {**legacy["gradients"]["center"], "pattern": "rays"}},
    }
    assert np.array_equal(render_array(legacy), render_array(migrated))


def test_center_glass_softens_only_center_pattern():
    base = {
        "size": 512,
        "transparent": True,
        "showRing": True,
        "showLine": True,
        "showDot": True,
        "dotCount": 48,
        "gradients": {
            "center": {"enabled": True, "color2": "#FF44AA", "pattern": "rays", "angle": 0},
        },
    }
    clear = render_array({**base, "centerGlass": 0})
    glass = render_array({**base, "centerGlass": 16})
    assert clear.shape == glass.shape
    assert np.array_equal(clear[..., 3], glass[..., 3])
    assert not np.array_equal(clear, glass)

    yy, xx = np.mgrid[0:512, 0:512]
    radius = np.hypot(xx + 0.5 - 256, yy + 0.5 - 256)
    inside = radius < 225  # 中心圆底内部（462/1024*512 ≈ 231，留出抗锯齿边界）
    outside = radius > 235
    assert np.any(clear[inside][:, :3] != glass[inside][:, :3])
    assert np.array_equal(clear[outside], glass[outside])

    # 柔化后中心区域的局部对比度应明显下降（毛玻璃观感）。
    def local_contrast(img):
        band = img[inside][:, 0].astype(float)
        return float(np.std(band))

    assert local_contrast(glass) < local_contrast(clear) * 0.8

    # 纯色中心没有花纹可柔化，毛玻璃不改变结果（与旧渲染逐像素一致）。
    solid_base = {**base, "gradients": {}}
    assert np.array_equal(
        render_array({**solid_base, "centerGlass": 0}),
        render_array({**solid_base, "centerGlass": 24}),
    )

    strong = render_array({**base, "centerGlass": 32})
    assert local_contrast(strong) < local_contrast(glass)

    # 与全局圆内柔焦叠加时仍能正常工作。
    blurred = render_array({**base, "centerGlass": 12, "blur": 6, "blurStart": 30})
    assert blurred.shape == (512, 512, 4)


@pytest.mark.parametrize("pattern", ["rays", "ripple", "river", "tornado", "clouds"])
def test_new_gradient_patterns_render_distinct_textures(pattern):
    arr = render_array(_gradient_config(pattern, angle=90))
    linear = render_array(_gradient_config("linear", angle=90))
    solid = render_array({**_gradient_config(pattern), "gradients": {}})
    assert np.array_equal(arr[..., 3], linear[..., 3])  # 花纹不改变轮廓 alpha
    diff = np.any(arr[..., :3] != linear[..., :3], axis=-1)
    assert int(diff.sum()) > 800
    assert not np.array_equal(arr, solid)
    # 同一花纹换方向角/高亮位置应产生可观察变化（无方向角的花纹换角度不变、换焦点会变）。
    focused = render_array(_gradient_config(pattern, angle=90, fx=0.25, fy=0.35))
    assert not np.array_equal(arr, focused)
    rotated = render_array(_gradient_config(pattern, angle=20))
    if pattern in ("rays", "river", "tornado"):
        assert not np.array_equal(arr, rotated)
    else:
        assert np.array_equal(arr, rotated)
    # 图案应包含双色渐变的中间过渡，而不是简单二值化条纹。
    band = arr[..., :3].reshape(-1, 3)
    midtones = np.count_nonzero((band[:, 0] > 40) & (band[:, 0] < 215))
    assert midtones > 500


def test_ripple_and_tornado_are_radially_textured():
    def center_pattern(pattern, angle=90):
        return {
            "size": 512,
            "transparent": True,
            "showRing": False,
            "showLine": False,
            "showDot": False,
            "center": "#FFFFFF",
            "gradients": {
                "center": {
                    "enabled": True,
                    "color2": "#000000",
                    "pattern": pattern,
                    "angle": angle,
                    "focusX": 0.5,
                    "focusY": 0.5,
                },
            },
        }

    def polar(arr, radius, deg):
        rad = np.deg2rad(deg)
        x = int(round(256 + radius * np.cos(rad)))
        y = int(round(256 + radius * np.sin(rad)))
        return int(arr[y, x, 0])

    ripple = render_array(center_pattern("ripple"))
    profile = [ripple[256 + r, 256, 0] for r in range(6, 222, 4)]
    # 从中心向外应出现多次明暗交替，并且同一半径不同角度基本一致。
    diffs = np.diff(np.asarray(profile, dtype=int))
    assert np.count_nonzero(diffs > 8) >= 2 and np.count_nonzero(diffs < -8) >= 2
    same_ring = [polar(ripple, 150, deg) for deg in (0, 90, 180, 270)]
    # 像素中心取整会带来约 1px 的径向偏差，水波纹较陡处允许 ≤ 12 的色阶误差。
    assert max(same_ring) - min(same_ring) <= 12

    tornado = render_array(center_pattern("tornado", angle=90))
    ring = [polar(tornado, 150, deg) for deg in range(0, 360, 5)]
    assert max(ring) > 230 and min(ring) < 30
    # 螺旋纹理绕中心多圈，环带上应多次穿越中灰阈值（峰谷成对出现）。
    crossings = sum(
        1
        for i in range(len(ring))
        if (ring[i] - 128) * (ring[(i + 1) % len(ring)] - 128) < 0
    )
    assert crossings >= 4


def test_gradient_works_with_hairline_dots_blur_and_other_sizes():
    config = {
        "size": 1024,
        "showLine": True,
        "showDot": True,
        "dotCount": 48,
        "blur": 8,
        "blurStart": 24,
        "gradients": {
            "line": {"enabled": True, "color2": "#FF00FF", "pattern": "conic", "angle": 60, "focusX": 0.5, "focusY": 0.5},
            "ring": {"enabled": True, "color2": "#00FFFF", "pattern": "rays", "angle": 0},
            "center": {"enabled": True, "color2": "#00FF88", "pattern": "radial", "focusX": 0.3, "focusY": 0.7},
        },
    }
    gradient = render_array(config)
    solid = render_array({**config, "gradients": {}})
    assert gradient.shape == (1024, 1024, 4)
    assert not np.array_equal(gradient, solid)
    assert np.array_equal(gradient[..., 3], solid[..., 3])

    small = core.render_avatar({**config, "size": 128})
    assert small.size == (128, 128)


def test_max_size_gradient_render_completes_with_smooth_variation():
    image = core.render_avatar({
        "size": 1024,
        "transparent": True,
        "gradients": {
            "base": {"enabled": True, "color2": "#1E4AA8", "pattern": "radial", "focusX": 0.3, "focusY": 0.3},
        },
    })
    assert image.size == (1024, 1024)
    arr = np.asarray(image)
    top = arr[42, 512, :3]
    right = arr[512, 985, :3]
    assert not np.array_equal(top, right)