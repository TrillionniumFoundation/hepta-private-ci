#!/bin/sh
set -eu
exec /usr/bin/timeout --signal=KILL 60s /usr/bin/python3 -I -B /home/qian-qi/wsp0b80-fixedc-q64-saved-output-review-v2-20261221/q64_entry.py
