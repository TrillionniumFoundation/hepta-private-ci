#!/bin/sh
set -eu
cd "$(dirname "$0")"
python -B paired.py
python -B controls.py
python -B audit.py
