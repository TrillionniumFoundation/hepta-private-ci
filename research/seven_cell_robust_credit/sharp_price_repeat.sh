#!/usr/bin/env bash
# After sharp_repeat.sh. The last argument is the name of a fresh output file.
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0 MKL_NUM_THREADS=1
repeat=$1
path=$2
sharp=$3
order=$4
python3 -B sharp_order.py "$repeat" "$sharp/tape" "$sharp/orders" "$order" | cmp - sharp_order.json
node sharp_price.cjs | cmp - sharp_price_raw.json
python3 -B sharp_price.py "$order" "$sharp/tape" "$sharp/fees" "$path" | cmp - sharp_price.json
