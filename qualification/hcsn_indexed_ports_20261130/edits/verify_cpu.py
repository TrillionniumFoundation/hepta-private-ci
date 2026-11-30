"""Verify compressed CPU evidence and report paired outcomes from the artifact."""
import gzip
import hashlib
import json
import sys
from pathlib import Path
import numpy as np

root=Path(__file__).parent
receipt=json.loads((root/"cpu_receipt.json").read_text())
compressed=(root/"cpu_results.json.gz").read_bytes()
assert hashlib.sha256(compressed).hexdigest()==receipt["compressed_sha256"]
raw=gzip.decompress(compressed)
assert hashlib.sha256(raw).hexdigest()==receipt["json_sha256"]
data=json.loads(raw)
for name,v in data.items():
    fits=v["trials"]
    assert len(fits)==24
    assert len({(r["seed"],tuple(r["old_classes"])) for r in fits})==24
    print(name,len(fits),v["n_test"])
    for method in fits[0]["models"]["prices"]:
        if method in ("parent","joint","solver_max_absolute"):
            continue
        pairs=[(r["models"]["prices"][method],r["models"]["prices"]["joint"]) for r in fits]
        old=np.array([p["old"]-b["old"] for p,b in pairs])
        new=np.array([p["new"]-b["new"] for p,b in pairs])
        time_ratio=np.array([b["fit_ms"]/p["fit_ms"] for p,b in pairs])
        print(method,"mean_new_old",*[np.mean([p[k] for p,b in pairs]) for k in ("new","old")],
              "within_1pp_both",sum((new>=-.01)&(old>=-.01)),
              "median_joint_over_candidate_ms",np.median(time_ratio))
    if name=="digits_subset":
        assert all(r["models"]["prices"]["direct"]["correct_sha256"]==
                   r["models"]["prices"]["iterative"]["correct_sha256"] for r in fits)
    else:
        assert all(r["models"]["prices"]["lda"]["transport_error"]<1e-10 for r in fits)
