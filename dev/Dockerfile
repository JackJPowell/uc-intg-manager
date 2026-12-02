# Development Dockerfile with nodemon for auto-reload
FROM python:3.14-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /usr/local/bin/

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Install nodemon for auto-reload on file changes
RUN apt-get update && apt-get install -y --no-install-recommends npm && npm install -g nodemon && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-install-project \
    && /opt/venv/bin/python -c "import ucapi, ucapi_framework, unfurled"

COPY . .

# TODO: Update the path if you rename the intg-manager folder
CMD ["/opt/venv/bin/python", "-u", "intg-manager/driver.py"]
