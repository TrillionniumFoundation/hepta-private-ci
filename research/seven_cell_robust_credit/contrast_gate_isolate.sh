#!/usr/bin/env bash
set -euo pipefail
umask 077
kernel="$(realpath "$1")"
mkdir "$2"
cp contrast_gate.py contrast_gate_kernel.json contrast_gate_cells.hepta quarter_bare.py sense_prepare.py "$2/"
for label in retention coverage; do
  for wave in 0 1 2; do
    cp "group_credit_${label}${wave}.json" "group_complete_${label}${wave}.json" "$2/"
  done
done
cd "$2"
python3 -B -S contrast_gate.py "$kernel"
