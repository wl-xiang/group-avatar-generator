"""Flask 接口测试：页面、健康检查、PNG 导出与错误处理。"""
from __future__ import annotations

import io
import json

import numpy as np
import pytest
from PIL import Image

import avatar_core as core
from app import MAX_REQUEST_BYTES, create_app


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
    assert "app-config" in html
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
    expected = np.asarray(core.render_avatar({"size": 512}))
    assert np.array_equal(np.asarray(image), expected)


def test_render_transparent_png(client):
    response = client.post("/api/render", json={"size": 512, "transparent": True})
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data)).convert("RGBA")
    arr = np.asarray(image)
    assert arr[0, 0, 3] == 0
    assert arr[256, 256, 3] == 255


@pytest.mark.parametrize("size", [128, 256])
def test_render_small_sizes(client, size):
    response = client.post("/api/render", json={"size": size, "transparent": False})
    assert response.status_code == 200
    image = Image.open(io.BytesIO(response.data))
    assert image.size == (size, size)
    assert f"huan-ke-avatar-{size}.png" in response.headers["Content-Disposition"]


@pytest.mark.parametrize(
    "body",
    [
        {"base": "#12"},
        {"size": 64},
        {"size": 99999},
        {"blur": 100},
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


def test_render_only_accepts_post(client):
    response = client.get("/api/render")
    assert response.status_code == 405
    assert "error" in response.get_json()


def test_security_headers_present(client):
    response = client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"