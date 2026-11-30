#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for row in '17 direct' '17 steepest' '17 conjugate' '41 steepest' '41 conjugate' '41 direct' '73 conjugate' '73 direct' '73 steepest'
do
    set -- $row
    "${PYTHON:-python}" matched.py "$1" "$2"
done
