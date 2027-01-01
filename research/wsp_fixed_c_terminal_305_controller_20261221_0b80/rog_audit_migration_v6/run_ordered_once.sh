#!/bin/sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
exec /usr/bin/timeout --signal=KILL 1260s /usr/bin/python3 -I -B "$(dirname "$0")/run_ordered_once.py"
