#!/usr/bin/env bash
set -euo pipefail
umask 077
compiler=$1
workspace=$2
feed=$3
out=$4
mkdir "$out"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
bash recursive_build.sh "$compiler" "$out/hia"
python3 -B -S recursive_compile.py "$workspace" "$out/driver"
python3 -B -S recursive_check.py "$out/driver" "$out/hia" "$feed" | cmp - recursive_check.json
python3 -B -S recursive_extrema.py "$feed" "$out/hia" "$out/driver" | cmp - recursive_extrema.json
