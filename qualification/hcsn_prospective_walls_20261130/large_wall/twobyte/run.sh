#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MALLOC_ARENA_MAX=2
for n in 172032 688128 8388608
do
    "${PYTHON:-python}" train.py "${WIKI_DATA:-../../data/wiki_raw_parquet}" "$n"
done
