#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
test ! -e output_once
time timeout --signal=KILL 45s python -I qualify_synthetic.py --authorized-once
