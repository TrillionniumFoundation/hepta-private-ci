"""Reconstruct the retention comparison from release counts and held-out Brier losses."""
import csv
import io
import json
import tempfile
from pathlib import Path
import sys
import numpy as np
from sequence.check import control,D
from sequence.quote_check import identity

GAINS=[1.,.3,.1,.05,.03,.02,.015,.01,.007,.005,.003,.001]


def load(tag):
    meta,job,test,*rows=map(json.loads,(D/(tag+".jsonl")).read_text().splitlines())
    assert meta["data"]==json.loads((D/"quote.jsonl").read_text().splitlines()[0])["data"]
    assert meta["table"]==identity()
    with tempfile.TemporaryDirectory() as tmp:
        assert meta["source"]==control(Path(tmp)/"test.py",[tag])
    assert len(rows)==6 and job["parameters"]==327936 and job["steps"]==2400
    assert job["dev_rows"]==1200 and sum(n//24*24 for n,_ in meta["data"][2:])==5832
    assert test["mode"]=="osc" and len(test["checks"])==11
    for a,b in test["checks"]:
        assert abs(a-b)<=3.e-6+.015*abs(a)
    start={"retain":607,"resample":709,"slots":811}[tag]
    assert [r["seed"] for r in rows]==list(range(start,start+84,14))
    for r in rows:
        assert r["mode"]=="osc" and len(r["files"])==17
        assert min(r["dev_bpb"])==r["dev_bpb"][r["at"]//300-1]
        assert abs(r["test_bpb"]-np.mean(r["files"]))<1.1e-7
        mem=r["memory"]
        if tag=="retain":
            assert len(r["curve"])==12 and np.argmin(r["curve"])==r["gain_index"]
            assert len(mem)==3
        else:
            assert len(mem)==(9 if tag=="slots" else 5)
            assert all(0<=e["sign_error"]<=93312 for e in mem)
        for e in mem:
            assert 0<=e["active"]<=93312 and 0<=e["different"]<=93312
            score=np.array(e["loss"])
            assert score.shape==((1,6) if tag=="slots" else (3,6)) and np.min(score)>=0 and np.max(score)<=1
        a=np.array([v["loss"] for v in mem])
        if tag=="slots":
            for z in a.reshape(3,3,6):
                assert np.all(z[:,-1]==z[0,-1])
                assert np.array_equal(z[1,:2],z[2,:2])
            continue
        assert (a[:,:,-1]==a[0,:,-1]).all()
        assert (a[-1,:,:2]==a[-2,:,:2]).all()
        if tag=="resample":
            assert (a[:2,:,:2]==a[0,:,:2]).all()
            assert (a[2:,:,:2]==a[2,:,:2]).all()
    return rows


def report():
    s=io.StringIO()
    w=csv.writer(s,lineterminator="\n")
    w.writerow("run,write,lag,active,two_read_disagreement,sign_error,immediate,sign,two_read,crossing,second,prior,seeds_beating_prior,seeds_beating_sign".split(","))
    prior=None
    for tag,labels in [("retain",["free","scaled","scaled_4"]),
                       ("resample",["free","zero_64","median_8","median_64","median_64_4"])]:
        rows=load(tag)
        for j,label in enumerate(labels):
            v=[r["memory"][j] for r in rows]
            scores=np.array([r["loss"] for r in v])
            if prior is None:
                prior=scores[0,:,-1]
            assert (scores[:,:,-1]==prior).all()
            freq=lambda k:round(float(np.mean([r[k] for r in v]))/93312,8)
            for i,lag in enumerate([0,15,127]):
                q=scores[:,i,:]
                w.writerow([tag,label,lag,freq("active"),freq("different"),
                            freq("sign_error") if tag=="resample" else "",
                            *np.round(np.mean(q,0),7),sum(q[:,2]<q[:,5]),sum(q[:,2]<q[:,1])])
    rows=load("slots")
    for j in range(9):
        label=["free","median_64","median_64_4"][j%3]
        i=j//3
        v=[r["memory"][j] for r in rows]
        q=np.array([r["loss"][0] for r in v])
        assert np.all(q[:,-1]==prior[i])
        freq=lambda k:round(float(np.mean([r[k] for r in v]))/93312,8)
        w.writerow(["slots",label,[0,15,127][i],freq("active"),freq("different"),freq("sign_error"),
                    *np.round(np.mean(q,0),7),sum(q[:,2]<q[:,5]),sum(q[:,2]<q[:,1])])
    return s.getvalue()


if __name__=="__main__":
    r=report()
    if "--print" in sys.argv:
        print(r,end="")
    else:
        assert (D/"memory.csv").read_text()==r
        print("Checked retention, 18 training runs, 33 gradients and 3 release queries.")
