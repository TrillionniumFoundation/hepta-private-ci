#!/bin/sh
set -eu
export PYTHONDONTWRITEBYTECODE=1
exec /usr/bin/timeout --signal=KILL 35 /usr/bin/python3 -I -B "$(dirname "$0")/run_once.py" "$1"
