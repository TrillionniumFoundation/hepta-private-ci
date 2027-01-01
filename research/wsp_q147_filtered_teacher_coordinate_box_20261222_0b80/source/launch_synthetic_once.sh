#!/bin/sh
set -eu
test "$#" -eq 1
exec env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1 /usr/bin/timeout --signal=KILL 25 /usr/bin/nice -n 15 /usr/bin/python3 -I -B /home/qian-qi/wsp0b80-q147-filtered-teacher-box-lp-v3/run_synthetic_once.py "$1"
