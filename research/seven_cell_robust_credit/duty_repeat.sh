#!/usr/bin/env bash
# Follow SHARP_HOST.md to obtain the same $CREDIT and $FEED folders.
set -euo pipefail
umask 077
compiler=$1
credit=$2
feed=$3
out=$4
mkdir "$out"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
bash duty_build.sh "$compiler" "$out/kernel"
python3 -B -S duty_test.py "$credit" "$out/kernel" | cmp - duty_test.json
python3 -B -S duty_live.py "$credit" "$out/kernel" "$feed" "$out/logs" | cmp - duty_live.json
python3 -B -S duty_verify.py "$feed" "$out/logs" "$out/check" | cmp - duty_verify.json
cmp "$out/check" duty_rows.json
