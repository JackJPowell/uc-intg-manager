#!/bin/bash
set -euo pipefail
cd /app
exec /opt/venv/bin/python -u intg-manager/driver.py "$@"
