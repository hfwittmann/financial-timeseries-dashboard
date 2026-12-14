# Backend: FastAPI app and the daily 09:00 pipeline run, both under supervisord.
# The code is inside the image; settings (PYTHONPATH) come from the environment at runtime, never
# from a .env file.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

COPY --from=ghcr.io/astral-sh/uv:0.13.9@sha256:d3b601f0c7b118bc1753febf7c41cc80981df678445e0254284eecf84db79a7d /uv /usr/local/bin/uv

# Debian packages that have a security fix are upgraded at build time (#40): a new base image may
# take weeks, and server-infra's image scan counts what the image holds. CACHE_BUST is new on every
# CI run, so the build cache never keeps an old upgrade.
ARG CACHE_BUST
RUN echo "upgrade ${CACHE_BUST:-local}" \
 && apt-get update \
 && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends supervisor \
 && rm -rf /var/lib/apt/lists/*

# pip is removed after the install: the app installs with uv, nothing runs pip on the server, and its
# own bundled copies of msgpack, urllib3 and setuptools are older than the app's (#40).
COPY pyproject.toml uv.lock /requirements/
RUN cd /requirements \
 && uv export --frozen --no-dev --no-emit-project --no-hashes -o requirements.txt \
 && uv pip install --system --no-cache -r requirements.txt \
 && uv pip uninstall --system pip

COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY kedro-backend /app

# data/ is a volume on the server; the empty folders here seed a new volume with the right owner.
# logs/ and /tmp are tmpfs, because the root filesystem is read-only. HOME=/tmp gives yfinance
# a writable cache folder.
RUN useradd --system --uid 10001 --no-create-home app \
 && mkdir -p /app/data/01_raw /app/data/02_intermediate /app/data/06_models /app/data/09_predictor /app/logs \
 && chown -R app:app /app/data /app/logs
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1
USER app
WORKDIR /app

EXPOSE 8000
CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]
