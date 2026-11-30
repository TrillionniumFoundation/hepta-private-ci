#!/bin/sh
set -eu
cd "$(dirname "$0")"
export MALLOC_ARENA_MAX=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
while [ ! -f working/no_put-73/seal.json ]
do
    sleep 15
done
PYTHON_EXE=${PYTHON:-python}
"$PYTHON_EXE" seal.py
"$PYTHON_EXE" package.py
"$PYTHON_EXE" evaluate.py
"$PYTHON_EXE" intervene.py
"$PYTHON_EXE" summarize.py
