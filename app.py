"""环刻 · 群头像打底工坊 —— Flask 入口。

启动：
    python app.py
    # 或
    flask --app app run --debug

接口：
    GET  /              单页工作台
    GET  /api/health    健康检查
    POST /api/render    按配置渲染并返回 PNG
"""
from __future__ import annotations

import os

from flask import Flask, jsonify, render_template, request, send_file
from werkzeug.exceptions import HTTPException

from avatar_core import ConfigError, client_config, normalize_config, render_png_bytes

MAX_REQUEST_BYTES = 64 * 1024

# 强制所有资源与接口同源，浏览器层面阻止任何 CDN / 在线字体 / 外部脚本请求。
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'self'; "
    "object-src 'none'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "media-src 'none'; "
    "worker-src 'none'"
)


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,
        SEND_FILE_MAX_AGE_DEFAULT=0,
        JSON_SORT_KEYS=False,
    )
    if test_config:
        app.config.update(test_config)

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        return response

    @app.get("/")
    def index():
        return render_template("index.html", client_config=client_config())

    @app.get("/api/health")
    def health():
        return jsonify(status="ok", service="huan-ke-avatar-studio")

    @app.post("/api/render")
    def render():
        payload = request.get_json(silent=True)
        if payload is None:
            return _json_error("请求体必须是合法的 JSON 对象", 400)
        try:
            config = normalize_config(payload)
            png = render_png_bytes(config)
        except ConfigError as exc:
            return _json_error(str(exc), 400)

        from io import BytesIO

        output_size = config["nestSize"] if config["nestWhite"] else config["size"]
        response = send_file(
            BytesIO(png),
            mimetype="image/png",
            as_attachment=True,
            download_name=f"huan-ke-avatar-{output_size}.png",
            max_age=0,
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        if request.path.startswith("/api/"):
            return _json_error(error.description or error.name, error.code or 500)
        return error

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        app.logger.exception("Unhandled error: %s", error)
        if request.path.startswith("/api/"):
            return _json_error("服务器内部错误，请稍后重试", 500)
        return "服务器内部错误", 500

    return app


def _json_error(message: str, status: int):
    return jsonify(error=message), status


app = create_app()


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)