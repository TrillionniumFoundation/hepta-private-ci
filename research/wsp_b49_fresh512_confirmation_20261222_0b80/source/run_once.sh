#!/bin/sh
set -eu
umask 077
[ "$#" -eq 1 ] || exit 64
cd /home/qian-qi/wsp0b80-b49-fresh512-confirmation-v1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
exec /usr/bin/timeout --signal=KILL 1200 /usr/bin/python3 -I -B /home/qian-qi/wsp0b80-b49-fresh512-confirmation-v1/fresh512_run.py "$1"
