#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python_bin="${PYTHON:-python}"
for seed in 71 137 263; do
  for family in direct bp hybrid; do
    rates=(0)
    if [[ "$family" != direct ]]; then rates=(.0003 .003); fi
    for rate in "${rates[@]}"; do
      "$python_bin" native_compare.py fit --data native_data --out compare_outputs --seed "$seed" --family "$family" --rate "$rate"
    done
  done
done
"$python_bin" native_compare.py score --data native_data --out compare_outputs
