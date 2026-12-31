# syntax=docker/dockerfile:1
# 基础镜像参数化：仓库默认使用官方镜像，本地网络受限时可在 .env 覆盖：
#   PYTHON_IMAGE=docker.m.daocloud.io/library/python:3.13-slim
# 或直接执行：
#   docker build --build-arg PYTHON_IMAGE=docker.m.daocloud.io/library/python:3.13-slim -t group-avatar-generator .
ARG PYTHON_IMAGE=python:3.13-slim

FROM ${PYTHON_IMAGE}

ARG APP_UID=10001
ARG APP_GID=10001

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOST=0.0.0.0 \
    PORT=5000 \
    FLASK_DEBUG=0

WORKDIR /app

# 先安装依赖，利用镜像层缓存；仅依赖 requirements.txt，代码改动不会重复装包。
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN groupadd --gid "${APP_GID}" appgroup \
    && useradd --uid "${APP_UID}" --gid appgroup --create-home --shell /usr/sbin/nologin appuser

COPY --chown=appuser:appgroup app.py avatar_core.py nest_image.py generate_demo.py ./
COPY --chown=appuser:appgroup templates ./templates
COPY --chown=appuser:appgroup static ./static

USER appuser

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '5000') + '/api/health', timeout=3).read()"]

CMD ["python", "app.py"]
