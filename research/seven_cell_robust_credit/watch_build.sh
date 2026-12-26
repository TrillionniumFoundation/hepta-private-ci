#!/usr/bin/env bash
set -euo pipefail
tandem=$1
solvency=$2
work=$3
mkdir "$work"
set -euo pipefail
(
cd "$tandem"
echo "ebd2ac9798fddc86c34bcdce4619f11b17beb35eeda607a96176ad5170f0e06c  tandem_cells.o" | sha256sum -c -
)
(
cd "$solvency"
echo "acb6f74aee661be000f65ae10ff056ad5966d90bc2ee67a9570fb748269d1803  solvency_cells.o" | sha256sum -c -
)
g++ -std=c++20 -O3 -Wall -Wextra -Werror watch_client.cpp "$tandem/tandem_cells.o" "$solvency/solvency_cells.o" -o "$work/watch_client"
python3 -B watch_check.py "$work/watch_client" | cmp - watch_checks.json
