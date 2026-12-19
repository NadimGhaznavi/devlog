#!/usr/bin/env bash
# Install dl with -server HOST or explicitly select container-resources.
set -euo pipefail
exec python3 -IB "$(dirname -- "${BASH_SOURCE[0]}")/deploy.py" install "$@"
