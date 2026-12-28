"""Independent reconstruction of paired discrete integrator statistics."""
import io
import csv
import json
import tempfile
import sys
from hashlib import sha256
from pathlib import Path

import numpy as np

from implicit.cell import TABLE
from sequence.check import D,control


def report():
    out=io.StringIO()
    w=csv.writer(out,lineterminator="\n")
    w.writerow(["step","substituted","dev","test","ms_median","workspace_MiB","paired_worse_after_switch"])
    meta,job,*rows=map(json.loads,(D/"root.jsonl").read_text().splitlines())
    with tempfile.TemporaryDirectory() as temp:
        assert meta["source"]==control(Path(temp)/"root.py",["root"])
    assert meta["table"]==sha256(TABLE.astype("<f8").tobytes()).hexdigest()
    assert meta["data"]==json.loads((D/"quote.jsonl").read_text().splitlines()[0])["data"]
    assert job["width"]==128 and job["steps"]==1200 and job["parameters"]==327936
    assert len(rows)==10
    for mode in ("explicit","implicit"):
        tests=[r["checks"] for r in rows if r["mode"]==mode and "checks" in r]
        assert len(tests)==1 and len(tests[0])==11
        for a,b in tests[0]:
            assert abs(a-b)<=3.e-6+.015*abs(a)
        runs=sorted((r for r in rows if r["mode"]==mode and "seed" in r),key=lambda r:r["seed"])
        assert [r["seed"] for r in runs]==[919,933,947,961]
        for r in runs:
            assert len(r["dev_bpb"])==8 and len(r["files"])==17
            assert min(r["dev_bpb"])==r["dev_bpb"][r["at"]//150-1]
            assert abs(min(r["dev_bpb"])-r["switches"][0][0])<=1.e-7
            assert abs(np.mean(r["files"])-r["test_bpb"])<=1.1e-7
            assert abs(r["test_bpb"]-r["switches"][0][1])<=1.e-7 and r["ms"]>0
        loss=np.array([r["switches"] for r in runs])
        assert loss.shape==(4,2,2) and 0<loss.min()<=loss.max()<6
        for j,v in enumerate(loss.mean(0)):
            w.writerow([mode,j,*np.round(v,7),
                round(np.median([r["ms"] for r in runs]),3) if j==0 else "",
                round(runs[0]["bytes"]/2**20,3) if j==0 else "",
                int(sum(loss[:,1,1]>loss[:,0,1])) if j else ""])
    return out.getvalue()


if __name__=="__main__":
    value=report()
    if "--print" in sys.argv:
        print(value,end="")
    else:
        assert value==(D/"root.csv").read_text()
        print("Verified explicit and implicit midpoint training, 8 paired fits, 22 directions.")
