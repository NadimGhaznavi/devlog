#!/usr/bin/env bash
# Upgrade the native role or verify the selected container resources.
set -euo pipefail
exec python3 -IB "$(dirname -- "${BASH_SOURCE[0]}")/deploy.py" upgrade "$@"
