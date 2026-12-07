#!/bin/bash
# Entrypoint script for production backend

set -e

echo "Running database migrations..."
python -m alembic upgrade head

echo "Starting application..."
exec "$@"
