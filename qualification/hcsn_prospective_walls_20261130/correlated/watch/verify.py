"""Independent reproduction of the 240 labels, individual arms and paired scores."""
from __future__ import annotations
import json
from pathlib import Path
import sys
import numpy as np
from scipy.special import ndtr

def read_trials(path):
    lines=Path(path).read_text().splitlines()
    start=next(i for i,x in enumerate(lines) if x.lower().strip()=="@data")+1
    values=[[np.fromstring(f,sep=",") for f in row.split(":")[:6]]
            for row in lines[start:] if row.strip()]
    data=np.array(values)
    assert data.shape==(40,6,100)
    return data[:,[0,3],:]

def main(train_path, test_path, summary_path, rows_path):
    train,test=map(read_trials,(train_path,test_path))
    summary=json.loads(Path(summary_path).read_text())
    rows=[json.loads(line) for line in Path(rows_path).read_text().splitlines()]
    assert len(rows)==240
    train_scales=np.array([np.std(np.diff(record[:,s:s+12]),axis=-1,ddof=1)
                           for record in train for s in range(0,81,16)])
    floors=np.maximum(.05*np.median(train_scales,axis=0),1e-6)
    np.testing.assert_allclose(floors,summary["floor"],rtol=1e-13)
    max_barrier_error=0.
    max_marginal_error=0.
    for row in rows:
        s=row["start"]
        xy=test[row["record"]]
        past=np.array(xy[:,s:s+12])
        increments=np.diff(past)
        vol=np.maximum(increments.std(axis=1,ddof=1),floors)
        q=(past[:,-1]-past.mean(axis=1))/np.maximum(past.std(axis=1,ddof=1),floors)
        a=np.array([.8,.9])+np.array([.4,.35])*np.tanh(q)
        b=np.clip(2*increments.mean(axis=1)/vol,-.75,.75)
        lower=past[:,-1]-2*a*vol
        future=xy[:,s+12:s+16]
        hits=(future<=lower[:,None]).any(axis=1)
        assert list(hits)==row["channelEvents"] and row["y"]==int(any(hits))
        max_barrier_error=max(max_barrier_error,float(np.max(np.abs(lower-row["threshold"]))))
        marg=ndtr(-a-b)+np.exp(-2*a*b)*ndtr(b-a)
        est=[marg[0],marg[1],1-np.prod(1-marg)]
        max_marginal_error=max(max_marginal_error,max(abs(pred-row["p"][name])
                              for pred,name in zip(est,("accel","gyro","independent"))))
    assert max_barrier_error<1e-12 and max_marginal_error<2e-12
    y=np.array([r["y"] for r in rows])
    rec=np.array([r["record"] for r in rows])
    assert list(np.bincount(rec))==[6]*40 and int(y.sum())==66
    max_metric_delta=0.
    for k,ref in summary["scores"].items():
        p=np.array([r["p"][k] for r in rows])
        brier=np.mean((p-y)**2)
        loss=-np.mean(np.log(np.clip(np.where(y,p,1-p),1e-12,1-1e-12)))
        max_metric_delta=max(max_metric_delta,abs(float(brier)-ref["brier"]),abs(float(loss)-ref["nll"]))
    assert max_metric_delta<1e-8
    s=summary["paired"]["primary"]
    diff=np.array([(r["p"]["independentCal"]-r["y"])**2-(r["p"]["jointCal"]-r["y"])**2 for r in rows]).reshape(40,6).mean(axis=1)
    np.testing.assert_allclose(diff,s["perRecord"],atol=1e-14)
    return {"verified_labels":len(y),"verified_probability_arms":len(summary["scores"]),
            "max_threshold_abs_error":max_barrier_error,"max_single_or_independent_probability_error":max_marginal_error,
            "max_summary_score_abs_error":max_metric_delta,"paired_brier":float(diff.mean())}

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),indent=2))
