# Frontend: the Streamlit dashboard. It finds the backend through HOST (for example
# dax-backend:8000), set in the environment at runtime, never from a .env file.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

COPY --from=ghcr.io/astral-sh/uv:0.13.9@sha256:d3b601f0c7b118bc1753febf7c41cc80981df678445e0254284eecf84db79a7d /uv /usr/local/bin/uv

# Debian packages that have a security fix are upgraded at build time (#40): a new base image may
# take weeks, and server-infra's image scan counts what the image holds. CACHE_BUST is new on every
# CI run, so the build cache never keeps an old upgrade.
ARG CACHE_BUST
RUN echo "upgrade ${CACHE_BUST:-local}" \
 && apt-get update \
 && apt-get upgrade -y \
 && rm -rf /var/lib/apt/lists/*

# pip is removed after the install: the app installs with uv, nothing runs pip on the server, and its
# own bundled copies of msgpack, urllib3 and setuptools are older than the app's (#40).
COPY pyproject.toml uv.lock /requirements/
RUN cd /requirements \
 && uv export --frozen --no-dev --no-emit-project --no-hashes -o requirements.txt \
 && uv pip install --system --no-cache -r requirements.txt \
 && uv pip uninstall --system pip

COPY app /app

# The root filesystem is read-only on the server; HOME=/tmp (a tmpfs) takes Streamlit's files.
RUN useradd --system --uid 10001 --no-create-home app
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1
USER app
WORKDIR /app

EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", \
     "--server.headless=true", "--server.fileWatcherType=none", "--browser.gatherUsageStats=false"]
