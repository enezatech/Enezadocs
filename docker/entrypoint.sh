#!/bin/sh
set -e

python manage.py migrate --noinput
python manage.py createcachetable
python manage.py ensure_superuser
python manage.py collectstatic --noinput

# Rebuild the search index on start so MCP/web search works after a deploy.
# Non-fatal: a slow or failing source must not keep the app from starting.
# Set BUILD_INDEX_ON_START=0 to skip.
if [ "${BUILD_INDEX_ON_START:-1}" = "1" ]; then
    python manage.py build_docs_index || echo "WARNING: build_docs_index failed; continuing startup."
fi

exec uvicorn config.asgi:application \
    --host 0.0.0.0 \
    --port "${UVICORN_PORT:-8000}" \
    --workers "${UVICORN_WORKERS:-3}"
