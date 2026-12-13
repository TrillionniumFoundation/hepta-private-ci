"""Check data identity within each context, token budgets and recorded training runs."""
import csv
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from sequence.check import control, D
from sequence.scale import SHAPES


def summarize():
    out = io.StringIO()
    wr = csv.writer(out, lineterminator="\n")
    wr.writerow(["steps","length","batch","width","parameters","model","mean_test_bpb",
                 "sd_test_bpb","median_train_ms","allocated_MiB","seeds"])
    table = json.loads((D/"main.jsonl").read_text().splitlines()[0])["table"]
    datasets = {}
    nfd = 0
    for shape,(t,d) in sorted(SHAPES.items()):
        meta, job, *logs = map(json.loads,(D/(shape+".jsonl")).read_text().splitlines())
        with tempfile.TemporaryDirectory() as tmp:
            assert control(Path(tmp)/"v.py", [shape]) == meta["source"]
        assert datasets.setdefault(t,meta["data"]) == meta["data"]
        audit = json.loads((D/"corpus.json").read_text())
        assert meta["data"] == audit[str(t)] and meta["python"] == audit["python"]
        assert meta["table"] == table
        b = 3072//t
        k = 2*d*256 + 16*d*d
        assert job["width"]==d and job["steps"]==800 and job["parameters"]==k
        assert job["train_rows"]==meta["data"][0][0]
        for idx,key in enumerate(["dev_rows","test_rows"],1):
            assert job[key] == meta["data"][idx][0]//b*b
        expected = ["hx","leak","lif","relative","hx_attn","leak_attn"]
        tests = [r for r in logs if "checks" in r]
        assert sorted(set(expected)-{"lif"}) == sorted(x["mode"] for x in tests)
        for a in tests:
            assert len(a["checks"]) == k//(d*256)
            for x,y in a["checks"]:
                assert abs(x-y) <= 3e-6+.015*abs(x)
                nfd += 1
        assert len(logs)==23
        for m in expected:
            runs = [r for r in logs if "seed" in r and r["mode"]==m]
            assert sorted(r["seed"] for r in runs)==[307,321,335]
            for r in runs:
                assert len(r["dev_bpb"])==4 and r["at"] in (200,400,600,800)
                assert r["dev_bpb"][r["at"]//200-1]==min(r["dev_bpb"])
                assert 0<r["test_bpb"]<10 and 0<r["ms"]<1e6
            loss = [r["test_bpb"] for r in runs]
            wr.writerow([800,t,b,d,k,m,round(float(np.mean(loss)),6),
                         round(float(np.std(loss,ddof=1)),6),
                         round(float(np.median([r["ms"] for r in runs])),3),
                         round(runs[0]["bytes"]/2**20,2),len(runs)])
    assert nfd==280
    return out.getvalue()


if __name__=="__main__":
    if "--print" in sys.argv:
        print(summarize(),end="")
    else:
        assert summarize()==(D/"sizes.csv").read_text()
        print("Verified four shapes, 72 training runs and 280 directional comparisons.")
