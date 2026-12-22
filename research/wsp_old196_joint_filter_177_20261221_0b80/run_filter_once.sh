#!/bin/sh
set -eu
exec /usr/bin/timeout --signal=KILL 65 /usr/bin/python3 -I -B "$(dirname "$0")/run_once.py" "$1"
