#!/usr/bin/env bash
# Run in a fresh extraction. All writes, including in-place replay, stay in this extraction.
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
test -z "${PYTHONOPTIMIZE:-}"
repo=$(git rev-parse --show-toplevel)
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
git -C "$repo" archive HEAD research/cell-r10 research/cell-r11 | tar -xf - -C "$stage"
cd "$stage/research/cell-r11"
python3 - <<'PY'
import csv, gzip, json, hashlib
from pathlib import Path
s=Path('scope')
t=json.loads((s/'totals.json').read_bytes())
for path in ['current.tsv','data/heads.csv.gz']:
    assert hashlib.sha256((s/path).read_bytes()).hexdigest()==t['digests'][path]
d=json.loads((s/'data/summary.json').read_bytes())
refs={name.removeprefix('refs/heads/'):h for h,name in map(str.split,(s/'current.tsv').read_text().splitlines())}
assert d['heads_total']==len(refs)==6882
assert d['main_sha']==refs['main']
with gzip.open(s/'data/bindings.csv.gz','rt')as f:rows=list(csv.DictReader(f))
assert sorted(r['branch'] for r in rows)==sorted(k for k in refs if 'hia' not in k.lower())
assert [[sum(int(bool(r[a] and r[b])) for r in rows) for b in d['keys']] for a in d['keys']]==d['coexist']
assert t['union']['objects']==91772
print('refs and bindings OK',len(rows))
PY
python3 ../cell-r10/verify_format.py
for script in blind/checkfreeze.py ownership/check.py scale/verify.py lazy1/verify.py recursion/verify.py recursion/route/check.py prediction2/check.py prediction2/dominance.py; do
  echo "$script"
  (cd "../cell-r10/$(dirname "$script")" && python3 "$(basename "$script")")
done
(cd proof && python3 check.py)
(cd retention11 && python3 verify.py)
(cd cloud && python3 verify.py && python3 verify_credit.py)
python3 edge_ablation/replay.py --base ../cell-r10 > "$stage/edge.json"
cmp edge_ablation/result.json "$stage/edge.json"
(cd circuit && sha256sum -c DESIGN.sha256 && sha256sum -c SECOND.sha256 && sha256sum -c HOLD.sha256
  sha256sum *.csv *.target > "$stage/results"
  for prog in analyze.py prior.py adapt.py credit.py; do
    python3 "$prog" route hour49 hour97 hour193
  done
  sha256sum -c "$stage/results")
(cd native_stream && python3 run.py)
(cd evolution && sha256sum -c DESIGN.sha256 && sha256sum -c followup.sha256
  sha256sum *.csv > "$stage/compare"
  python3 evolve.py && python3 followup.py && python3 check.py
  sha256sum -c "$stage/compare")
(cd credit_ceiling && python3 verify.py --full)
(cd role_ablation && python3 run.py --jobs 3 && python3 controls.py && python3 fuse.py && python3 equal.py)
(cd async_guard && python3 run.py)
(cd nomination && python3 run.py)
(cd forecast && python3 verify.py)
(cd scope/second && python3 compare.py)
(cd schedule && python3 verify.py)
(cd feedback && python3 verify.py)
(cd scale11 && python3 report.py && python3 factor.py --read)
echo 'Replay OK'
