#!/bin/sh
set -eu
task_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$task_dir"
exec /usr/bin/timeout --signal=KILL 20s /usr/bin/python3 -I -S "$task_dir/bound_entry.py"
