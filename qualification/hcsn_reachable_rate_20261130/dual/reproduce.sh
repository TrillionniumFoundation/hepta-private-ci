#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python_bin="${PYTHON_BIN:-python}"
cd "$here"
"$python_bin" prepare.py
"$python_bin" fetch_data.py
for group in direct rbf attention; do
  for modality in vision speech; do
    "$python_bin" train.py --modality "$modality" --group "$group" --runner "$here/vendor" --speech-dir "$here/data" --vision-zip "$here/data/optdigits.zip" --out "$here/run"
  done
done
"$python_bin" crossed.py --runner "$here/vendor" --speech-dir "$here/data" --vision-zip "$here/data/optdigits.zip" --out "$here/run"
"$python_bin" score.py "$here/run" "$here/results.json"
"$python_bin" check.py
"$python_bin" summarize.py
