"""Check the interventions, selected validation edits, driven and post-drive crossing counts."""
import csv
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from sequence.bank import NAMES
from sequence.check import D, control
from sequence.intervene import GAINS, LABELS
from sequence.quote_check import identity
from sequence.quote import KAPPA, CENTER, GAIN
from moving.kernel import Moving


def onset():
    a, _, _, dr = Moving(kappa=KAPPA).channels(CENTER)
    k = 1 + .25*a/(1+a)
    slope = -GAIN*dr
    dt, eps = .45, .0135
    roots = []
    for subdiv in (1, 4, np.inf):
        rho = (k + eps/dt - eps*k/subdiv)/slope
        roots.append(float(rho))
        # Check the complex pair, not only the determinant test.
        for gain in (.6, 1.):
            j=np.array([[-dt*(k-gain*slope),dt],[-eps*gain*slope,-eps]])
            w=np.linalg.eigvals(j)
            stable = np.max(w.real)<0 if np.isinf(subdiv) else np.max(abs(1+w/subdiv))<1
            assert stable==(gain<rho)
    assert roots[0]<1<roots[1]<roots[2]
    return roots


def load(bank):
    tag=("intervene","bank","midpoint")[bank]
    modes=NAMES if bank else ["quote", "residual_quote"]
    start=503 if bank else 401
    meta,job,*rows=map(json.loads,(D/(tag+".jsonl")).read_text().splitlines())
    assert meta["table"]==identity()
    assert meta["data"]==json.loads((D/"quote.jsonl").read_text().splitlines()[0])["data"]
    with tempfile.TemporaryDirectory() as tmp:
        assert meta["source"]==control(Path(tmp)/"trial.py",[tag])
    assert (job["steps"],job["width"],job["parameters"])==(2400,128,327936)
    assert len(rows)==len(modes)*7
    checks=[r for r in rows if "checks" in r]
    assert sorted(r["mode"] for r in checks)==sorted(modes)
    for r in checks:
        assert len(r["checks"])==11
        for a,b in r["checks"]:
            assert abs(a-b)<=3.e-6+.015*abs(a)
    for mode in modes:
        trials=sorted((r for r in rows if "seed" in r and r["mode"]==mode),key=lambda r:r["seed"])
        assert [r["seed"] for r in trials]==list(range(start,start+84,14))
        for r in trials:
            assert 0<r["ms"]<1.e6 and len(r["files"])==17
            assert abs(np.mean(r["files"])-r["test_bpb"])<1.1e-7
            assert len(r["dev_bpb"])==8 and r["at"] in range(300,2401,300)
            assert r["dev_bpb"][r["at"]//300-1]==min(r["dev_bpb"])
            f=r["switches"]
            assert len(f)==(2 if bank else len(LABELS))
            assert all(0<value<20 for pair in f for value in pair)
            assert abs(f[0][0]-min(r["dev_bpb"]))<1.e-7 and abs(f[0][1]-r["test_bpb"])<1.e-7
            if not bank:
                assert f[r["choice"]][0]==min(f[i][0] for i in GAINS)
                assert r["choice"] in GAINS
            assert len(r["release"])==2
            for rec in r["release"]:
                assert len(rec)==(24 if bank else 12)
                assert sum(rec[::12])==52224
                for st in np.array(rec).reshape(-1,12):
                    n,down,below,many,early,late,firing,few,unstable,coexist,err,rest=st
                    assert np.min(st)>=0 and n>0 and err==0
                    assert 3*many<=down<=below<=128*n and many<=n
                    assert 3*firing+few<=late<=2048*n and firing+few<=n
                    assert coexist<=firing<=unstable+coexist<=n and rest<=n
            for t in (0,12) if bank else (0,):
                assert r["release"][0][t:t+4]==r["release"][1][t:t+4]
            if bank:
                assert all(rec[0]==6528 and rec[12]==45696 for rec in r["release"])
                assert r["release"][0][8]==(6528 if bank==1 and mode.startswith("osc") else 0)
                assert r["release"][1][8]==0
        yield mode,trials


def summary(task):
    s=io.StringIO()
    wr=csv.writer(s,lineterminator="\n")
    if task=="activity":
        wr.writerow("model,coordinates,substeps,units,driven_down,driven_below,driven_repeat,early_down,late_down,late_repeat,late_one_two,linearly_unstable,stable_repeat,nonfinite,near_rest".split(","))
    elif task=="edit":
        wr.writerow("model,switch,val,test,test_minus_intact,better_seeds".split(","))
    else:
        wr.writerow("model,test_bpb,test_sd,dev_bpb,ms,dt,rho".split(","))
    for bank in (0,1,2):
        for m,rows in load(bank):
            if bank==2:
                m="mid_"+m
            if task=="activity":
                z=np.array([r["release"] for r in rows]).sum(0).reshape(2,-1,12)
                for j,k in enumerate([1,4]):
                    for name,v in zip(["locked","free"] if bank else ["all"],z[j]):
                        wr.writerow([m,name,k,*v])
            elif task=="edit":
                scores=np.array([r["switches"] for r in rows])
                names=["intact","exchange"] if bank else LABELS+["val_selected"]
                if not bank:
                    choice=np.array([r["switches"][r["choice"]] for r in rows])
                    scores=np.concatenate((scores,choice[:,None,:]),axis=1)
                for name,v in zip(names,scores.transpose(1,0,2)):
                    diff=v[:,1]-scores[:,0,1]
                    wr.writerow([m,name,*np.round(v.mean(0),7),round(diff.mean(),7),sum(diff<0)])
            else:
                mod=lambda k:np.array([r[k] for r in rows])
                wr.writerow([m,*np.round([mod("test_bpb").mean(),mod("test_bpb").std(ddof=1),
                    mod("dev_bpb").min(1).mean(),np.median(mod("ms")),mod("dt").mean(),
                    mod("rho").mean()],7)])
    return s.getvalue()


if __name__=="__main__":
    print("Onset at dt=.45, base, quarter and continuous",onset())
    for name in ("activity","edit","models"):
        src=summary(name)
        path=D/("release_"+name+".csv")
        if "--write" in sys.argv:
            path.write_text(src)
        else:
            assert path.read_text()==src
    print("Verified 60 models, 110 directions, validation edits and two release step sizes.")
