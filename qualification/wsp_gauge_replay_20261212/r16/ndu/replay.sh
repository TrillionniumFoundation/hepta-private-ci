#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
# No labels from the later partitions enter the two fitting steps.
python -B freeze.py
python -B dual.py
python -B score.py
python -B dual_runs.py
python -B effects.py
python -B capacity.py
python -B oracle.py
python -B conflict.py
python -B gate_witness.py
python -B parent_surgery.py
python -B frontier.py
python -B odd_pair.py
python -B sparse_curve.py
python -B retention.py
python -B twin.py
python -B archive_tx.py
python -B audit.py
python -B proof.py
# Additional hours use two separately invoked phases. See the README.
