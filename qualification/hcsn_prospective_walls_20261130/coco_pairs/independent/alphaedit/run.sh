#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for seed in 17 41 73
do
    "${PYTHON:-python}" study.py "$seed" --deploy
    "${PYTHON:-python}" study.py "$seed"
done
