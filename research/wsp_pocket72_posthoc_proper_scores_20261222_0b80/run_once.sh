#!/bin/sh
set -eu
export PYTHONDONTWRITEBYTECODE=1
exec timeout --signal=KILL 5s python3 -I -B "$(dirname "$0")/run_once.py" "$1"
