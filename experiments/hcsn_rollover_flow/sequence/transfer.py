"""Evaluate the preselected comparisons on unseen modules. No retraining."""
import csv
import io
import json
import tempfile
from pathlib import Path

import numpy as np

from sequence.check import control, TUNED, D
from sequence.replicate import MODULES

MODES = [*TUNED, "attention", "lif"]


def load():
    meta, job, *rows = [json.loads(s) for s in (D / "transfer.jsonl").read_text().splitlines()]
    with tempfile.TemporaryDirectory() as tmp:
        assert meta["source"] == control(Path(tmp)/"rep.py", ["replicate"])
    base = json.loads((D/"main.jsonl").read_text().splitlines()[0])
    assert meta["table"] == base["table"] and meta["data"][:2] == base["data"][:2]
    audit = json.loads((D/"corpus.json").read_text())
    assert list(audit["modules"]) == MODULES and audit["128"] == base["data"]
    assert [r["digest"] for r in audit["modules"].values()] == meta["data"][2:]
    assert all(not r["old_test_repeated"] and r["scored"] == r["digest"][0]//24*24
               for r in audit["modules"].values())
    assert len(meta["data"][2:]) == len(MODULES) == 17
    assert all(n >= 24 for n,_ in meta["data"])
    assert not {a[1] for a in base["data"]}.intersection(a[1] for a in meta["data"][2:])
    assert job["width"] == 128 and job["steps"] == 2400
    assert job["parameters"] == 327936
    fd = [r for r in rows if "checks" in r]
    assert sorted(r["mode"] for r in fd) == sorted(MODES[:-1])
    assert next(r for r in fd if r["mode"]=="attention")["checks"][-1]==[0,0]
    assert sum(n//24*24 for n,_ in meta["data"][2:])==5832
    for row in fd:
        assert len(row["checks"])==11
        for a,b in row["checks"]:
            assert abs(a-b) <= 3.e-6+.015*abs(a)
    runs = {(r["mode"],r["seed"]):r for r in rows if "seed" in r}
    assert len(runs)==48 and len(rows)==55
    for r in runs.values():
        s = r["dev_bpb"]
        assert len(s)==8 and r["at"] in range(300,2401,300) and s[r["at"]//300-1]==min(s)
        assert len(r["files"]) == len(MODULES)
        assert abs(r["test_bpb"]-np.mean(r["files"])) < 1.1e-7
        assert (0 < r["first_ms"] <= r["ms"]) if min(s)<=2.12 else r["first_ms"]==-1
    return [[runs[m,seed] for seed in range(101,172,14)] for m in MODES]


def report():
    runs=load()
    scores=np.array([[r["files"] for r in group] for group in runs])
    assert scores.shape==(8,6,17)
    # Rows are models. Negative differences favor the full HX hybrid.
    diff=scores[[0]]-scores
    d=diff.mean(1)
    signs=1.-2.*((np.arange(1<<17)[:,None]>>np.arange(17))&1)
    p=(abs(signs@d[1:].T)>=abs(d[1:].sum(1))-1.e-12).mean(0)
    idx=np.argsort(p)
    adj=np.zeros(7)
    adj[idx]=np.minimum(1.,np.maximum.accumulate(np.arange(7,0,-1)*p[idx]))
    out=io.StringIO()
    wr=csv.writer(out,lineterminator="\n")
    wr.writerow(["model","mean_bpb","dev_mean","median_ms","hit","first_ms",
                 "hx_minus","hx_file_wins","hx_seed_wins","two_sided","holm"])
    for i,m in enumerate(MODES):
        a=runs[i]
        first=[r["first_ms"] for r in a if r["first_ms"]>0]
        wr.writerow([m,round(float(scores[i].mean()),7),
                     round(float(np.mean([min(r["dev_bpb"]) for r in a])),7),
                     round(float(np.median([r["ms"] for r in a])),3),len(first),
                     round(float(np.median(first)),3) if first else "",
                     round(float(d[i].mean()),7),int(sum(d[i]<0)),
                     int(sum(diff[i].mean(1)<0)),p[i-1] if i else "",adj[i-1] if i else ""])
    return out.getvalue()


if __name__=="__main__":
    import sys
    out=report()
    if "--print" in sys.argv:
        print(out, end="")
    else:
        assert out==(D/"transfer.csv").read_text()
        print("Verified 48 runs with 17 module means each, 76 active directions plus one inactive control, 7 paired comparisons.")
