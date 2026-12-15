"""Create source metadata before running the qualification. Never overwrite an existing freeze."""
import datetime as dt
from hashlib import sha256
import json
from pathlib import Path
here=Path(__file__).resolve().parent
original={"RESULT.json":"1765a0756ab56d7f4e2b71db9e384f40e6679180e797f62750be108a070c846b",
          "SOURCE_MANIFEST.json":"2ac11115442042969941212357cba069881ee84e843e67900b56cd7db51841c5"}
def digest(path): return sha256(path.read_bytes()).hexdigest()
sources=["PROTOCOL.md","freeze.py","enclosures.py","design.py","bands.py","qualify.py"]
for k in sources[1:]: compile((here/k).read_text(),k,"exec")
for k,v in original.items():
    if digest(here.parent/"hx_direct_gain_edit"/k)!=v: raise ValueError(k)
meta={"schema":"hepta.hx.reachability.frozen.v1","created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
      "command":"OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B reachability/qualify.py --output reachability/run001",
      "original_sha256":original,"source_sha256":{k:digest(here/k) for k in sources}}
with (here/"SOURCE_MANIFEST.json").open("x") as f:
    json.dump(meta,f,indent=2)
    f.write("\n")
print(digest(here/"SOURCE_MANIFEST.json"))
