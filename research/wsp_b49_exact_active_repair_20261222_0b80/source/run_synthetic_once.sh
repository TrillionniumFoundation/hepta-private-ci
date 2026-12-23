#!/bin/bash
set -euo pipefail
test "$#" -eq 1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
printf '%s\n' '{"action":"RELEASE","previous":{}}' | /usr/bin/timeout --signal=KILL 25 /usr/bin/python3 -I -B /home/qian-qi/wsp0b80-b49-shared-head-exact-active-repair-v1/phase_entry.py synthetic "$1"
