#!/bin/sh
set -eu
test "$#" = 1
cd /home/qian-qi/wsp0b80-development177-global-hinge-action-gate-v1
exec /usr/bin/timeout --signal=KILL 240 /usr/bin/python3 -I -B run_actual_once.py "$1"
