#!/bin/sh
set -eu
test "$#" -eq 1
exec env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1 /usr/bin/timeout --signal=KILL 35 /usr/bin/nice -n 15 /usr/bin/python3 -I -B /home/qian-qi/wsp0b80-b49-fixed-teacher-g-precheck-v1/run_once.py "$1"
