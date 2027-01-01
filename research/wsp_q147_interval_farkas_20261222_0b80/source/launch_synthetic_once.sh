#!/bin/sh
set -eu
exec env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1 timeout --signal=KILL 25 /usr/bin/python3 -I -B /home/qian-qi/wsp0b80-q147-interval-farkas-v1/run_once.py synthetic "$1"
