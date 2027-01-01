#!/bin/sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
exec /usr/bin/timeout --signal=KILL 10s python3 -I -B "$(dirname "$0")/robust_checks.py"
