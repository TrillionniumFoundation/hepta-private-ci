#!/bin/sh
# Only reviewed metadata stages. This launcher is never a scientific cloud fallback.
set -eu
exec /usr/bin/timeout --signal=KILL 90s python3 "$(dirname "$0")/controller_bound_entry.py" "$@"
