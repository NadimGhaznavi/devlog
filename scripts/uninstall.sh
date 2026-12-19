#!/usr/bin/env bash
# Remove the selected role's resources. Container decommission also revokes credentials.
set -euo pipefail
exec python3 -IB "$(dirname -- "${BASH_SOURCE[0]}")/deploy.py" uninstall "$@"
