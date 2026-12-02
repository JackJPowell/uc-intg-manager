FROM node:22-bookworm-slim AS ui-build

WORKDIR /build/ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci
COPY ui/ ./
RUN npm run build

FROM python:3.14-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /usr/local/bin/

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project \
    && /opt/venv/bin/python -c "import ucapi, ucapi_framework, unfurled"
RUN mkdir /config

COPY . .
COPY --from=ui-build /build/intg-manager/static/app ./intg-manager/static/app

# Network configuration
ENV UC_DISABLE_MDNS_PUBLISH="false"
ENV UC_MDNS_LOCAL_HOSTNAME=""
ENV UC_INTEGRATION_INTERFACE="0.0.0.0"
ENV UC_INTEGRATION_HTTP_PORT="9090"

# Configuration path
ENV UC_CONFIG_HOME="/config"

LABEL org.opencontainers.image.source="https://github.com/JackJPowell/uc-intg-manager"

CMD ["/opt/venv/bin/python", "-u", "intg-manager/driver.py"]
