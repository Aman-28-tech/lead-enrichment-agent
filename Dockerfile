# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.13.14 AS uv
FROM python:3.12-slim-bookworm
COPY --from=uv /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/playwright \
    TIKTOKEN_CACHE_DIR=/opt/tokenizer PATH="/app/.venv/bin:$PATH"
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project \
    && playwright install --with-deps --only-shell chromium \
    && python -c "import tiktoken; tiktoken.get_encoding('o200k_base')" \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 crawler \
    && mkdir /app/outputs && chown crawler:crawler /app/outputs
COPY src/ src/
RUN uv sync --locked --no-dev --no-editable
USER crawler
ENTRYPOINT ["lead-enrich"]
