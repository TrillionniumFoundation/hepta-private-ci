#!/bin/bash
set -euo pipefail
test "$#" -eq 1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
exec /usr/bin/timeout --signal=TERM --kill-after=5 180 /usr/bin/python3 -I -B /home/qian-qi/wsp0b80-b49-matched-dual-gradient-v1/run_real_once.py "$1"
