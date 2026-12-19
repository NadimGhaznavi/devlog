#!/bin/sh
# The publisher runs this in a separate copy of the tagged checkout.
set -eu
cd "$(dirname "$0")/.."
unset PYTHONPATH PYTHONHOME DEVLOG_TEST_DB_SOCKET DEVLOG_TEST_DB_PASSWORD DEVLOG_TEST_DB_USER
venv=$(mktemp -d)
trap 'rm -rf -- "$venv"' EXIT
python3.13 -m venv "$venv"
"$venv/bin/python" -m pip install --only-binary=:all: --require-hashes -r deploy/container/test-requirements.txt
"$venv/bin/python" -m pip check
"$venv/bin/python" -B -m pytest -q -p no:cacheprovider
