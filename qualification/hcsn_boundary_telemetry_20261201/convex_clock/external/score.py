"""Evaluate frozen first-passage and hazard parameters on metadata-locked new recordings."""
import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from study import CELL,logsurv,parts,simplex,score_rows


def design(x,kind):
    gap=x[:,0]
    if kind=="native":
        uv,idx=np.unique(gap/2,return_inverse=True)
        e=np.array([CELL.equity(a)/CELL.boundary for a in uv])[idx]
        l=np.array([(CELL.amortized+CELL.terminal-CELL.bond(a))/CELL.boundary for a in uv])[idx]
    else:
        e,l=gap,gap**2
    return np.column_stack([e,l,x[:,1],x[:,2],x[:,7],x[:,8]])


def main(root,fit,panel):
    original=json.loads(fit.read_bytes());c=json.loads((panel/"census.json").read_bytes())
    assert c["frozen_fit_sha"]==hashlib.sha256(fit.read_bytes()).hexdigest()
    train=[]
    for n in ("train","prospective16"):
        p=root/"coherent-path"/(n+"-paths.json.gz")
        assert hashlib.sha256(p.read_bytes()).hexdigest()==original["allen"]["hashes"][p.name]
        data=json.load(gzip.open(p));train.extend(np.array(data[k]["rows"]) for k in sorted(data))
    train=np.concatenate(train)
    cohort=[];obs=[];ident=[]
    for item in c["ordered"]:
        donor=str(item["donor"])
        file=panel/"rows"/(donor+".json.gz")
        if not file.exists():
            cohort.append(dict(donor=donor,status="unavailable"));continue
        data=json.load(gzip.open(file))
        rows=np.array(data["rows"])
        cohort.append({k:v for k,v in data.items() if k!="rows"} | dict(n=len(rows),donor=donor))
        if len(rows):
            obs.append(rows);ident.extend([donor]*len(rows))
    x=np.concatenate(obs);ids=np.array(ident)
    t=x[:,3]/20;hits=x[:,4].astype(bool)
    results={}
    for kind in ("constant","plain","native"):
        p=original["allen"]["results"][kind]
        if kind=="constant":
            a=np.ones((len(x),1))
        else:
            baseline=design(train,kind)
            a=simplex(np.clip((design(x,kind)-baseline.mean(0))/np.maximum(baseline.std(0),1e-6),-4,4))
        w=np.array(p["weights"])
        u,b=a@w[:a.shape[1]],a@w[a.shape[1]:]
        logloss=parts(t,hits,u,b)[0]+hits*np.log(20.)
        prob=-np.expm1(logsurv(1.,u,b)[0])
        results[kind+"_time"]=score_rows(logloss,prob,hits,ids)
        z=a@np.array(p["hazard_weights"])
        exposure=np.clip(t[:,None]-np.arange(4)/4,0,.25)
        bucket=np.minimum(3,np.ceil(t*4).astype(int)-1)
        nll=(exposure*np.exp(z)).sum(1)-hits*z[np.arange(len(x)),bucket]+hits*np.log(20.)
        q=-np.expm1(-.25*np.exp(z).sum(1))
        results[kind+"_hazard"]=score_rows(nll,q,hits,ids)
    rng=np.random.default_rng(38188)
    summaries={k:[np.mean([r['nll'] for r in rows]),np.mean([r['brier'] for r in rows]),
                         sum(r['expected'] for r in rows),sum(r['events'] for r in rows)] for k,rows in results.items()}
    contrasts={}
    for c2 in ("plain_time","native_hazard"):
        diff=np.array([r['nll'] for r in results['native_time']])-np.array([r['nll'] for r in results[c2]])
        b=diff[rng.integers(len(diff),size=(30000,len(diff)))].mean(1)
        contrasts[c2]=dict(diff=float(diff.mean()),individual=np.quantile(b,[.025,.975]).tolist(),
                           family=np.quantile(b,[.0125,.9875]).tolist())
    return dict(cohort=cohort,n_windows=len(x),n_donors=len(set(ids)),n_raw_bytes=sum(k.get('source',{}).get('bytes',0) for k in cohort),
        measures=["NLL per ms","Brier","expected","observed"],by_donor=results,summaries=summaries,paired=contrasts)

if __name__=="__main__":
    a=argparse.ArgumentParser()
    for k in ("root","fit","panel"):a.add_argument(k,type=Path)
    out=main(**vars(a.parse_args()))
    print(json.dumps(out,indent=2,allow_nan=False))
