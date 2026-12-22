#!/bin/sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
exec /usr/bin/timeout --signal=KILL 90s /usr/bin/python3 -I -B "$(dirname "$0")/aggregate_local_reconciled.py"
