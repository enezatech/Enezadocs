#!/bin/sh
set -e

python manage.py migrate --noinput
python manage.py createcachetable
python manage.py ensure_superuser
python manage.py collectstatic --noinput

# Build the search index in the background, only for sites not indexed yet.
# It must never delay startup (a slow embedding model would cause 502s) and a
# failure must not stop the app. Set BUILD_INDEX_ON_START=0 to skip.
if [ "${BUILD_INDEX_ON_START:-1}" = "1" ]; then
    (python manage.py build_docs_index --if-missing \
        || echo "WARNING: build_docs_index failed.") &
fi

exec uvicorn config.asgi:application \
    --host 0.0.0.0 \
    --port "${UVICORN_PORT:-8000}" \
    --workers "${UVICORN_WORKERS:-3}"
