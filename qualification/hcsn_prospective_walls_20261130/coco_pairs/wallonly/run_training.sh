#!/bin/sh
set -eu
cd "$(dirname "$0")"
export MALLOC_ARENA_MAX=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for row in 'full 17' 'no_put 17' 'constant 17' 'no_put 41' 'constant 41' 'full 41' 'constant 73' 'full 73' 'no_put 73'
do
    set -- $row
    if [ ! -s "working/$1-$2/seal.json" ]; then
        "${PYTHON:-python}" train.py "$1" "$2"
    fi
done
