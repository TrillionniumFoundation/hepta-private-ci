#!/bin/sh
set -eu
cd /home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1
exec /usr/bin/timeout --signal=KILL 90s /usr/bin/python3 -B ./export_once.py
