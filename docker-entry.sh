#!/bin/bash
set -euo pipefail
cd /app
exec python3 -u intg-manager/driver.py "$@"
