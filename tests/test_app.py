"""Flask 接口测试：页面、健康检查、PNG 导出与错误处理。"""
from __future__ import annotations

import io
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import avatar_core as core
from app import MAX_REQUEST_BYTES, create_app

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def app():
    app = create_app({"TESTING": True})
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def test_index_renders_workspace(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "环刻" in html
    assert 'id="avatarCanvas"' in html
    assert 'id="colorPicker"' in html
    assert 'id="glassBlurRange"' in html
    assert 'id="previewFrame"' in html
    assert 'id="zoomOutBtn"' in html
    assert 'id="zoomInBtn"' in html
    assert 'id="zoomFitBtn"' in html
    assert 'class="panel__scrollbar"' in html
    assert 'id="ringCard"' in html
    assert 'id="ringToggle"' in html
    assert 'id="ringGapRange"' in html
    assert 'id="ringGapValue"' in html
    assert 'id="ringWidthRange"' in html
    assert 'id="ringWidthValue"' in html
    assert 'id="ringGeometryNote"' in html
    assert "粗环结构" in html
    assert 'id="ornamentCard"' in html
    assert 'id="lineToggle"' in html
    assert 'id="dotToggle"' in html
    assert 'id="swapOrnamentsBtn"' in html
    assert 'id="ornamentOrder"' in html
    assert 'id="dotDensityRow"' in html
    assert 'id="dotDensityRange"' in html
    assert 'id="dotDensityValue"' in html
    assert 'id="ornamentGapRow"' in html
    assert 'id="ornamentGapRange"' in html
    assert 'id="ornamentGapValue"' in html
    assert 'id="ornamentGapMaxLabel"' in html
    assert 'id="centerGlassCard"' in html
    assert 'id="centerGlassRange"' in html
    assert 'id="centerGlassValue"' in html
    assert "毛玻璃效果" in html
    assert "六个图层彼此独立" in html
    assert "圆点虚线可单独调色" in html
    assert 'id="blurStartRange"' in html
    assert 'id="blurStartValue"' in html
    assert 'id="pickerModeGradient"' in html
    assert 'id="pickerGradientPanel"' in html
    assert 'id="pickerPatterns"' in html
    assert 'id="pickerAngleRange"' in html
    assert 'id="focusPad"' in html
    assert 'id="focusCenterBtn"' in html
    assert 'id="pickerSlots"' in html
    assert 'id="pickerSlotPrimary"' in html
    assert 'id="pickerSlotSecondary"' in html
    assert 'id="pickerHistoryBtn"' in html
    assert 'id="colorHistoryMenu"' in html
    assert 'id="colorHistoryMenuList"' in html
    assert 'id="colorHistoryMenuEmpty"' in html
    assert 'id="colorHistoryMenuCount"' in html
    assert "从图片取色历史中选择" in html
    assert 'id="transparentToggle"' in html
    assert 'role="switch" aria-checked="true" aria-label="透明画布"' in html
    assert 'id="formatLabel">PNG · RGBA<' in html
    assert 'id="sizeOptions"' in html
    assert 'id="customSizeInput"' in html
    assert 'id="sizeCustomRow"' in html
    assert 'id="nestCard"' in html
    assert 'id="nestWhiteToggle"' in html
    assert 'id="nestSizeInput"' in html
    assert 'id="nestSizeAutoBtn"' in html
    assert 'id="nestSizeNote"' in html
    assert "嵌套纯白背景" in html
    assert 'id="configCard"' in html
    assert 'id="exportConfigBtn"' in html
    assert 'id="importConfigBtn"' in html
    assert 'id="importConfigInput"' in html
    assert "导出配置" in html
    assert "导入配置" in html
    assert 'id="colorExtractBtn"' in html
    assert 'id="colorModal"' in html
    assert 'id="colorFileInput"' in html
    assert 'id="colorStageEmpty"' in html
    assert 'id="colorStageImage"' in html
    assert 'id="colorPickBtn"' in html
    assert 'id="colorHistorySelectBtn"' in html
    assert 'id="colorStageZoom"' in html
    assert 'id="colorZoomOut"' in html
    assert 'id="colorZoomIn"' in html
    assert 'id="colorZoomFit"' in html
    assert 'id="colorZoomValue"' in html
    assert 'id="colorCopyBtn"' in html
    assert 'id="colorHistoryList"' in html
    assert 'id="colorHistoryClear"' in html
    assert "app-config" in html
    assert 'id="nestImageBtn"' in html
    assert "生成嵌套图片" in html
    assert 'id="nestModal"' in html
    assert 'id="nestModalDialog"' in html
    assert 'id="nestFileInput"' in html
    assert 'id="nestStageEmpty"' in html
    assert 'id="nestPreviewCanvas"' in html
    assert 'id="nestRatioBadge"' in html
    assert 'id="nestSummary"' in html
    assert 'id="nestSizeOptions"' in html
    assert 'id="nestSizeCustomInput"' in html
    assert 'id="nestBgToggle"' in html
    assert 'id="nestBgSizeInput"' in html
    assert 'id="nestBgAutoBtn"' in html
    assert 'id="nestBgNote"' in html
    assert 'id="nestOutputSize"' in html
    assert 'id="nestExportBtn"' in html
    assert 'id="nest-config"' in html
    assert "static/js/app.js" in html


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_render_returns_png_matching_core(client):
    payload = {
        "background": "#112233",
        "base": "#0A1C46",
        "ring": "#FFFFFF",
        "line": "#00CC88",
        "center": "#F0C84A",
        "transparent": False,
        "blur": 6,
        "size": 512,
    }
    response = client.post("/api/render", json=payload)
    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data[:8] == b"\x89PNG\r\n\x1a\n"
    assert "attachment" in response.headers["Content-Disposition"]

    image = Image.open(io.BytesIO(response.data))
    assert image.size == (512, 512)
    assert image.mode == "RGBA"
    expected = np.asarray(core.render_avatar(payload))
    assert np.array_equal(np.asarray(image), expected)


def test_render_default_config_without_body_fields(client):
    response = client.post("/api/render", json={"size": 512})
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data))
    assert image.size == (512, 512)
    arr = np.asarray(image.convert("RGBA"))
    assert arr[0, 0, 3] == 0          # 默认透明画布
    assert arr[256, 256, 3] == 255
    expected = np.asarray(core.render_avatar({"size": 512}))
    assert np.array_equal(np.asarray(image), expected)


def test_render_accepts_ornament_options(client):
    payload = {"size": 256, "showLine": True, "showDot": True, "swapOrnaments": True}
    response = client.post("/api/render", json=payload)
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data)).convert("RGBA")
    expected = core.render_avatar(payload)
    assert np.array_equal(np.asarray(image), np.asarray(expected))
    # 对调与默认顺序确实产生不同渲染结果。
    default_order = core.render_avatar({**payload, "swapOrnaments": False})
    assert not np.array_equal(np.asarray(expected), np.asarray(default_order))


def test_render_accepts_dot_density_and_blur_start(client):
    payload = {"size": 256, "showDot": True, "dotCount": 48, "blur": 6, "blurStart": 30}
    response = client.post("/api/render", json=payload)
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data)).convert("RGBA")
    expected = core.render_avatar(payload)
    assert np.array_equal(np.asarray(image), np.asarray(expected))

    sparse = np.asarray(core.render_avatar({**payload, "dotCount": 24}))
    dense = np.asarray(core.render_avatar({**payload, "dotCount": 180}))
    assert not np.array_equal(sparse, dense)

    full_blur = np.asarray(core.render_avatar({**payload, "blurStart": 0}))
    shifted_blur = np.asarray(core.render_avatar({**payload, "blurStart": 60}))
    assert not np.array_equal(full_blur, shifted_blur)


def test_render_accepts_ring_options_and_hidden_expansion(client):
    payload = {
        "size": 256,
        "showRing": True,
        "showLine": True,
        "showDot": True,
        "ringWidth": 22,
        "ringGap": 16,
    }
    response = client.post("/api/render", json=payload)
    assert response.status_code == 200
    visible = np.asarray(Image.open(io.BytesIO(response.data)).convert("RGBA"))
    assert np.array_equal(visible, np.asarray(core.render_avatar(payload)))

    hidden_payload = {**payload, "showRing": False}
    hidden_resp = client.post("/api/render", json=hidden_payload)
    assert hidden_resp.status_code == 200
    hidden = np.asarray(Image.open(io.BytesIO(hidden_resp.data)).convert("RGBA"))
    assert np.array_equal(hidden, np.asarray(core.render_avatar(hidden_payload)))
    assert not np.array_equal(visible, hidden)

    moved_payload = {**payload, "ringGap": 6, "ringWidth": 10}
    moved_resp = client.post("/api/render", json=moved_payload)
    assert moved_resp.status_code == 200
    moved = np.asarray(Image.open(io.BytesIO(moved_resp.data)).convert("RGBA"))
    assert np.array_equal(moved, np.asarray(core.render_avatar(moved_payload)))
    assert not np.array_equal(visible, moved)


def test_render_accepts_center_glass(client):
    payload = {
        "size": 256,
        "centerGlass": 12,
        "gradients": {
            "center": {"enabled": True, "color2": "#FF44AA", "pattern": "rays", "angle": 30},
        },
    }
    response = client.post("/api/render", json=payload)
    assert response.status_code == 200
    arr = np.asarray(Image.open(io.BytesIO(response.data)).convert("RGBA"))
    assert np.array_equal(arr, np.asarray(core.render_avatar(payload)))
    clear = np.asarray(core.render_avatar({**payload, "centerGlass": 0}))
    assert not np.array_equal(arr, clear)
    # 只影响中心圆底内部，外圈与透明度保持不变。
    assert np.array_equal(arr[..., 3], clear[..., 3])
    yy, xx = np.mgrid[0:256, 0:256]
    outside_center = np.hypot(xx + 0.5 - 128, yy + 0.5 - 128) > 120
    assert np.array_equal(arr[outside_center], clear[outside_center])


def test_render_accepts_ornament_gap_and_new_patterns(client):
    payload = {"size": 256, "showLine": True, "showDot": True, "ornamentGap": 10}
    response = client.post("/api/render", json=payload)
    assert response.status_code == 200
    arr = np.asarray(Image.open(io.BytesIO(response.data)).convert("RGBA"))
    assert np.array_equal(arr, np.asarray(core.render_avatar(payload)))
    auto = np.asarray(core.render_avatar({"size": 256, "showLine": True, "showDot": True}))
    assert not np.array_equal(arr, auto)

    gradient_payload = {
        "size": 256,
        "gradients": {
            "center": {
                "enabled": True,
                "color2": "#FF44AA",
                "pattern": "ripple",
                "focusX": 0.4,
                "focusY": 0.45,
            },
        },
    }
    gradient_response = client.post("/api/render", json=gradient_payload)
    assert gradient_response.status_code == 200
    gradient_arr = np.asarray(Image.open(io.BytesIO(gradient_response.data)).convert("RGBA"))
    assert np.array_equal(gradient_arr, np.asarray(core.render_avatar(gradient_payload)))


def test_render_accepts_gradient_options(client):
    payload = {
        "size": 256,
        "transparent": False,
        "background": "#FF3366",
        "base": "#102030",
        "ring": "#FFFFFF",
        "line": "#F0C84A",
        "center": "#102030",
        "gradients": {
            "background": {"enabled": True, "color2": "#221166", "pattern": "stripe", "angle": 45},
            "base": {"enabled": True, "color2": "#00D4FF", "pattern": "radial", "focusX": 0.25, "focusY": 0.3},
            "line": {"enabled": True, "color2": "#FF0088", "pattern": "conic", "angle": 120},
        },
    }
    # 先验证拒绝未知花纹，再把正确花纹发往渲染接口。
    bad = client.post("/api/render", json=payload)
    assert bad.status_code == 400
    assert "pattern" in bad.get_json()["error"]

    payload["gradients"]["background"]["pattern"] = "rays"
    response = client.post("/api/render", json=payload)
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data)).convert("RGBA")
    assert np.array_equal(np.asarray(image), np.asarray(core.render_avatar(payload)))

    changed = {**payload, "gradients": {**payload["gradients"], "base": {
        "enabled": True, "color2": "#00D4FF", "pattern": "linear", "angle": 0,
    }}}
    other = Image.open(io.BytesIO(client.post("/api/render", json=changed).data)).convert("RGBA")
    assert not np.array_equal(np.asarray(image), np.asarray(other))


def test_render_accepts_independent_dot_color_and_gradient(client):
    base_payload = {
        "size": 256,
        "showLine": True,
        "showDot": True,
        "line": "#F0C84A",
        "dot": "#22D3EE",
    }
    response = client.post("/api/render", json=base_payload)
    assert response.status_code == 200
    image = np.asarray(Image.open(io.BytesIO(response.data)).convert("RGBA"))
    assert np.array_equal(image, np.asarray(core.render_avatar(base_payload)))

    # 单独修改圆点颜色或只给圆点开启渐变，导出结果都应变化。
    recolored = np.asarray(core.render_avatar({**base_payload, "dot": "#FF44AA"}))
    assert not np.array_equal(image, recolored)
    graded_payload = {
        **base_payload,
        "gradients": {"dot": {"enabled": True, "color2": "#2200FF", "pattern": "rays", "angle": 60}},
    }
    graded_response = client.post("/api/render", json=graded_payload)
    assert graded_response.status_code == 200
    graded = np.asarray(Image.open(io.BytesIO(graded_response.data)).convert("RGBA"))
    assert np.array_equal(graded, np.asarray(core.render_avatar(graded_payload)))
    assert not np.array_equal(image, graded)

    # 旧请求只传 line 与 gradients.line 时，圆点仍跟随细衬线颜色和渐变。
    legacy = {
        "size": 256,
        "showLine": True,
        "showDot": True,
        "line": "#00CC88",
        "gradients": {"line": {"enabled": True, "color2": "#FF0088", "pattern": "conic", "angle": 90}},
    }
    legacy_response = client.post("/api/render", json=legacy)
    assert legacy_response.status_code == 200
    legacy_arr = np.asarray(Image.open(io.BytesIO(legacy_response.data)).convert("RGBA"))
    expected = np.asarray(core.render_avatar({**legacy, "dot": "#00CC88", "gradients": {
        **legacy["gradients"],
        "dot": {**legacy["gradients"]["line"]},
    }}))
    assert np.array_equal(legacy_arr, expected)


def test_render_transparent_png(client):
    response = client.post("/api/render", json={"size": 512, "transparent": True})
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data)).convert("RGBA")
    arr = np.asarray(image)
    assert arr[0, 0, 3] == 0
    assert arr[256, 256, 3] == 255


@pytest.mark.parametrize("size", [48, 128, 256])
def test_render_small_sizes(client, size):
    response = client.post("/api/render", json={"size": size, "transparent": False})
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data))
    assert image.size == (size, size)
    assert f"huan-ke-avatar-{size}.png" in response.headers["Content-Disposition"]


def test_render_custom_size(client):
    for size in (16, 64, 300, 777, 1024):
        response = client.post("/api/render", json={"size": size})
        assert response.status_code == 200
        image = Image.open(io.BytesIO(response.data))
        assert image.size == (size, size)
        assert f"huan-ke-avatar-{size}.png" in response.headers["Content-Disposition"]


def test_render_nest_white_default_and_custom(client):
    payload = {"size": 128, "nestWhite": True}
    response = client.post("/api/render", json=payload)
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data))
    assert image.size == (256, 256)  # 默认 2 × 头像尺寸
    assert "huan-ke-avatar-256.png" in response.headers["Content-Disposition"]
    arr = np.asarray(image.convert("RGBA"))
    assert tuple(int(v) for v in arr[0, 0]) == (255, 255, 255, 255)
    assert arr[..., 3].min() == 255
    expected = np.asarray(core.render_avatar(payload))
    assert np.array_equal(arr, expected)

    custom = {"size": 64, "nestWhite": True, "nestSize": 300}
    custom_response = client.post("/api/render", json=custom)
    assert custom_response.status_code == 200
    custom_image = Image.open(io.BytesIO(custom_response.data))
    assert custom_image.size == (300, 300)
    assert "huan-ke-avatar-300.png" in custom_response.headers["Content-Disposition"]
    custom_arr = np.asarray(custom_image.convert("RGBA"))
    assert tuple(int(v) for v in custom_arr[0, 0]) == (255, 255, 255, 255)
    assert np.array_equal(custom_arr, np.asarray(core.render_avatar(custom)))


def test_render_supports_48_and_rejects_removed_large_options(client):
    assert client.post("/api/render", json={"size": 48}).status_code == 200
    for size in (2048, 4096, 8, 1025):
        response = client.post("/api/render", json={"size": size})
        assert response.status_code == 400
        assert "size" in response.get_json()["error"]


@pytest.mark.parametrize(
    "body",
    [
        {"base": "#12"},
        {"dot": "red"},
        {"size": 8},
        {"size": 1025},
        {"size": 99999},
        {"nestWhite": "yes"},
        {"nestSize": 64},
        {"nestSize": 4097},
        {"nestSize": "2048"},
        {"nestSize": True},
        {"blur": 100},
        {"blurStart": -1},
        {"blurStart": 181},
        {"dotCount": 23},
        {"dotCount": 181},
        {"dotCount": 72.5},
        {"showRing": "yes"},
        {"ringWidth": 3},
        {"ringWidth": 43},
        {"ringWidth": True},
        {"ringGap": -1},
        {"ringGap": 39},
        {"ringWidth": 30, "ringGap": 20},
        {"ornamentGap": -0.5},
        {"ornamentGap": 40},
        {"ornamentGap": "10"},
        {"ornamentGap": True},
        {"centerGlass": -1},
        {"centerGlass": 33},
        {"centerGlass": "8"},
        {"centerGlass": True},
        {"gradients": "rainbow"},
        {"gradients": {"glow": {"enabled": True}}},
        {"gradients": {"base": {"pattern": "diamond"}}},
        {"gradients": {"base": {"angle": 361}}},
        {"gradients": {"base": {"focusX": -0.1}}},
        {"gradients": {"base": {"color2": "red"}}},
        {"gradients": {"dot": {"enabled": "yes"}}},
        {"transparent": "true"},
        {"unknown": 1},
    ],
)
def test_render_rejects_invalid_config(client, body):
    response = client.post("/api/render", json=body)
    assert response.status_code == 400
    data = response.get_json()
    assert "error" in data and data["error"]


def test_render_rejects_non_json_and_malformed_json(client):
    response = client.post("/api/render", data="base=#fff", content_type="text/plain")
    assert response.status_code == 400
    assert response.get_json()["error"]

    response = client.post("/api/render", data="{bad json", content_type="application/json")
    assert response.status_code == 400
    assert response.get_json()["error"]


def test_render_rejects_non_object_json(client):
    response = client.post("/api/render", data="[1, 2, 3]", content_type="application/json")
    assert response.status_code == 400
    assert "JSON 对象" in response.get_json()["error"]


def test_render_rejects_oversized_body(client):
    payload = json.dumps({"padding": "x" * (MAX_REQUEST_BYTES + 1024)})
    response = client.post("/api/render", data=payload, content_type="application/json")
    assert response.status_code == 413
    assert response.get_json()["error"]


def test_unknown_api_route_returns_json_404(client):
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert "error" in response.get_json()


def _png_upload(image: Image.Image, filename: str = "avatar.png"):
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    buf.seek(0)
    return buf, filename


def test_nest_image_endpoint_crops_resizes_and_nests_white(client):
    source = Image.new("RGBA", (120, 80), (0, 200, 100, 255))
    buf, name = _png_upload(source)
    response = client.post(
        "/api/nest-image",
        data={
            "image": (buf, name),
            "size": "64",
            "nestWhite": "true",
            "nestSize": "auto",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.headers["X-Nest-Output-Size"] == "128"
    assert response.headers["X-Nest-Avatar-Size"] == "64"
    assert response.headers["X-Nest-Cropped"] == "1"
    image = Image.open(io.BytesIO(response.data)).convert("RGBA")
    assert image.size == (128, 128)
    arr = np.asarray(image)
    assert tuple(arr[0, 0]) == (255, 255, 255, 255)
    assert tuple(arr[32, 32]) == (0, 200, 100, 255)
    assert tuple(arr[95, 95]) == (0, 200, 100, 255)
    assert tuple(arr[96, 96]) == (255, 255, 255, 255)
    assert np.all(arr[..., 3] == 255)


def test_nest_image_endpoint_without_white_keeps_avatar_size(client):
    source = Image.new("RGBA", (64, 64), (10, 20, 30, 255))
    buf, name = _png_upload(source, "square.png")
    response = client.post(
        "/api/nest-image",
        data={"image": (buf, name), "size": "48", "nestWhite": "false"},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert response.headers["X-Nest-Cropped"] == "0"
    image = Image.open(io.BytesIO(response.data))
    assert image.size == (48, 48)


def test_nest_image_endpoint_supports_custom_white_size(client):
    source = Image.new("RGBA", (40, 40), (200, 30, 30, 255))
    buf, name = _png_upload(source)
    response = client.post(
        "/api/nest-image",
        data={
            "image": (buf, name),
            "size": "40",
            "nestWhite": "true",
            "nestSize": "120",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data))
    assert image.size == (120, 120)


def test_nest_image_endpoint_rejects_missing_image_and_bad_params(client):
    response = client.post("/api/nest-image", data={}, content_type="multipart/form-data")
    assert response.status_code == 400
    assert "image" in response.get_json()["error"]

    good = io.BytesIO()
    Image.new("RGB", (20, 20), (1, 2, 3)).save(good, format="PNG")
    good.seek(0)
    response = client.post(
        "/api/nest-image",
        data={"image": (good, "a.png"), "size": "99999"},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert "size" in response.get_json()["error"]

    bad = io.BytesIO(b"not an image")
    response = client.post(
        "/api/nest-image",
        data={"image": (bad, "broken.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert response.get_json()["error"]


def test_nest_image_only_accepts_post(client):
    response = client.get("/api/nest-image")
    assert response.status_code == 405
    assert "error" in response.get_json()


def test_render_only_accepts_post(client):
    response = client.get("/api/render")
    assert response.status_code == 405
    assert "error" in response.get_json()


def test_security_headers_present(client):
    response = client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    csp = response.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "script-src 'self' 'unsafe-inline'" in csp
    assert "style-src 'self' 'unsafe-inline'" in csp
    assert "connect-src 'self'" in csp
    assert "object-src 'none'" in csp
    assert "*" not in csp
    assert "https:" not in csp and "http:" not in csp


class _AssetCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs: list[str] = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("src", "href") and value:
                self.refs.append(value)


def test_offline_no_external_cdn_or_online_assets(client):
    """页面、CSS、JS 与服务端都不应引用任何在线/CDN 资源。"""
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    parser = _AssetCollector()
    parser.feed(html)
    assert parser.refs
    assert not [ref for ref in parser.refs if re.match(r"^(?:https?:)?//", ref)]

    local_assets = [ref for ref in parser.refs if ref.startswith("/static/")]
    assert "/static/css/style.css" in local_assets
    assert any(ref.endswith("/js/app.js") for ref in local_assets)
    for asset in local_assets:
        assert client.get(asset).status_code == 200

    allowed_xml_ns = {"http://www.w3.org/2000/svg"}
    for relative in (
        "static/css/style.css",
        "static/js/app.js",
        "static/js/avatar.js",
        "static/js/color.js",
        "static/js/color-history-menu.js",
        "static/js/eyedropper.js",
        "static/js/nest-image.js",
        "static/js/image-color-history.js",
        "static/favicon.svg",
    ):
        text = (ROOT / relative).read_text(encoding="utf-8")
        urls = set(re.findall(r"https?://[^\s\"'<>)]+", text))
        assert urls <= allowed_xml_ns, f"{relative} 含外部资源：{sorted(urls - allowed_xml_ns)}"
        assert "@import" not in text, f"{relative} 不应使用 @import"

    css = (ROOT / "static/css/style.css").read_text(encoding="utf-8")
    for raw_url in re.findall(r"url\(([^)]+)\)", css):
        assert not re.match(r"^(?:https?:)?//", raw_url.strip(" \"'"))
    for js_name in (
        "app.js",
        "avatar.js",
        "color.js",
        "color-history-menu.js",
        "eyedropper.js",
        "image-color-history.js",
    ):
        js = (ROOT / "static/js" / js_name).read_text(encoding="utf-8")
        for target in re.findall(r"fetch\(\s*['\"]([^'\"]+)", js):
            assert target.startswith("/"), f"{js_name} fetch 了外部地址：{target}"