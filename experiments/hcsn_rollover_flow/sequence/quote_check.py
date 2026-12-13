"""Check the second file-level experiment and the endogenous quote identity."""
import csv
import io
import json
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

import numpy as np

from sequence.check import D, control
from sequence.quote import NAMES, CENTER, KAPPA, GAIN
from moving.kernel import Moving
from flow.kernel import GRID, coeff


def identity():
    model = Moving(kappa=KAPPA)
    b = model.b
    s = np.linspace(-2, 2, 101)
    # Contract-valued reference vs cancellation-free neural operator.
    q = model.values(b*np.exp(CENTER+s), 1.)[4]
    baseline = model.values(b*np.exp(CENTER),1.)[4]
    np.testing.assert_allclose((q-baseline)/(baseline-model.B), np.expm1(s),
                               atol=1e-12, rtol=1e-12)
    a,r,ax,rx = model.channels(GRID)
    k = coeff(1+.25*a/(1+a),.25*ax/(1+a)**2)
    return sha256(np.c_[k,coeff(GAIN*r/1.5,GAIN*rx/1.5)].astype("<f4").tobytes()).hexdigest()


def report():
    meta,job,*rows = map(json.loads,(D/"quote.jsonl").read_text().splitlines())
    assert meta["table"] == identity()
    assert meta["data"] == json.loads((D/"transfer.jsonl").read_text().splitlines()[0])["data"]
    with tempfile.TemporaryDirectory() as tmp:
        assert meta["source"] == control(Path(tmp)/"candidate.py", ["quote"])
    assert job["steps"] == 2400 and job["parameters"] == 327936 and job["width"]==128
    assert job["train_rows"]==12852 and job["dev_rows"]==1200
    assert job["first_test_file_rows"]==meta["data"][2][0]//24*24
    assert sum(n//24*24 for n,_ in meta["data"][2:])==5832
    grad = [r for r in rows if "checks" in r]
    assert sorted(e["mode"] for e in grad) == sorted(NAMES)
    for g in grad:
        assert len(g["checks"])==11
        for a,b in g["checks"]:
            assert abs(a-b) <= 3.e-6+.015*abs(a)
    runs = {(r["mode"],r["seed"]):r for r in rows if "seed" in r}
    assert len(runs)==36 and len(rows)==42
    arrays = [[runs[m,j] for j in range(211,282,14)] for m in NAMES]
    for r in runs.values():
        assert len(r["files"])==17 and abs(np.mean(r["files"])-r["test_bpb"])<1.1e-7
        assert len(r["dev_bpb"])==8 and 0<r["ms"]<1.e6
        assert (0 < r["first_ms"] <= r["ms"]) if min(r["dev_bpb"])<=2.12 else r["first_ms"]==-1
        assert r["at"] in range(300,2401,300)
        assert min(r["dev_bpb"]) == r["dev_bpb"][r["at"]//300-1]
    scores = np.asarray([[r["files"] for r in a] for a in arrays])
    diff = scores[0]-scores
    signs = 1.-2.*((np.arange(1<<17)[:,None]>>np.arange(17))&1)
    diff_by_file = diff[1:].mean(1)
    p = (abs(signs@diff_by_file.T) >= abs(diff_by_file.sum(1))-1e-12).mean(0)
    ids = np.argsort(p)
    adj = p.copy()
    adj[ids] = np.minimum(1.,np.maximum.accumulate(p[ids]*np.arange(5,0,-1)))
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow("model,test_bpb,dev_bpb,ms,rho,dt,quote_file_wins,quote_seed_wins,p_holm".split(","))
    for i,(name,entries) in enumerate(zip(NAMES,arrays)):
        avg = lambda k: np.mean([r[k] for r in entries])
        vals=[scores[i].mean(), np.mean([min(r["dev_bpb"]) for r in entries]),
              np.median([r["ms"] for r in entries]), avg("rho"), avg("dt")]
        writer.writerow([name, *[round(float(u),7) for u in vals], int(sum(diff[i].mean(0)<0)),
                         int(sum(diff[i].mean(1)<0)),adj[i-1] if i else ""])
    return out.getvalue()


if __name__=="__main__":
    if "--print" in sys.argv:
        print(report(), end="")
    else:
        assert report() == (D/"quote.csv").read_text()
        print("Verified endogenous quotes, 36 runs and 66 directional checks.")
