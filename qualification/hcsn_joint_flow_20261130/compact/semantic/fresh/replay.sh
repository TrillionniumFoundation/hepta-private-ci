#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
# Set PYTHON to a Python environment with PyTorch, SciPy and scikit-learn.
py="${PYTHON:-python}"
compact="${1:-$(cd "$here/../.." && pwd)}"
semantic="${2:-$compact/semantic}"
data=$(mktemp -d)
trap 'rm -rf "$data"' EXIT
mkdir -p "$data/working"
ln -s "$here/train_dev.npz" "$data/working/train_dev.npz"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for panel in previous cache_disjoint novel_full; do
  "$py" "$here/replicate.py" score "$panel" "$data" "$compact" --semantic "$semantic"
  "$py" "$here/replicate.py" evaluate "$panel" "$data" "$compact" --semantic "$semantic"
done
"$py" "$here/control.py" score "$compact" --semantic "$semantic"
"$py" "$here/control.py" evaluate "$compact" --semantic "$semantic"
"$py" "$here/verify.py"
"$py" "$here/novelty.py" --semantic "$semantic"
