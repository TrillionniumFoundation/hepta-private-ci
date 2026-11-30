"""Predict held interspike intervals using only the first four observed events."""
import json
from pathlib import Path
import numpy as np
from scipy.optimize import nnls

HERE=Path(__file__).parent
FAMILIES={'exponential':[.15,.3,.5,.65,.8,.93],'power':[.12,.25,.5,.85,1.25,2.0]}
RIDGE=[0.,.02,.08,.25,1.,4.]


def prepare(rows):
    return [dict(donor=int(r['donor']),sweep=r['sweep'],specimen=r['specimen'],
                 intervals=np.diff(r['events_relative_bin'])*5.) for r in rows
            if r['status']=='scored' and r['events']>=5]


def predict(intervals,method,shape=None,penalty=None):
    y=intervals[:3]
    if method=='mean':return np.full(len(intervals)-3,np.mean(y))
    if method=='last':return np.full(len(intervals)-3,y[-1])
    k=np.arange(len(intervals))
    feature=shape**k if method=='exponential' else (1+k)**(-shape)
    X=np.c_[feature,1-feature]
    # A physiologically positive interval is sufficient here; only latency sums are observed.
    A=np.vstack([X[:3],np.sqrt(penalty)*np.array([1,-1])])
    b=np.r_[y-2.5,0.]
    coeff,_=nnls(A,b)
    return X[3:]@(coeff+2.5)


def evaluate(rows,method,shape=None,penalty=None):
    out=[]
    for r in rows:
        isi=r['intervals']
        values=predict(isi,method,shape,penalty);delta=values-isi[3:]
        out.append(dict(donor=r['donor'],specimen=r['specimen'],sweep=r['sweep'],
            prefix_ms=isi[:3].tolist(),target_ms=isi[3:].tolist(),prediction_ms=values.tolist(),
            mae=float(abs(delta).mean()),cumulative_mae=float(abs(np.cumsum(delta)).mean())))
    return out


def donor_average(rows,key):
    return {donor:float(np.mean([r[key] for r in rows if r['donor']==donor]))
            for donor in sorted(set(r['donor'] for r in rows))}


def train(tr,dev,method):
    grid=[]
    for shape in FAMILIES[method]:
        for ridge in RIDGE:
            train_score=np.mean(list(donor_average(evaluate(tr,method,shape,ridge),'mae').values()))
            grid.append(dict(shape=shape,ridge=ridge,train_mae=train_score))
    best=sorted(grid,key=lambda x:x['train_mae'])[:3]
    for b in best:
        rows=evaluate(dev,method,b['shape'],b['ridge'])
        b['dev_mae']=np.mean(list(donor_average(rows,'mae').values()))
    return min(best,key=lambda x:x['dev_mae']),grid


if __name__=='__main__':
    spl=json.loads((HERE/'donor-split.json').read_text())
    dev_rows=prepare(json.loads((HERE/'dev-plateaus.json').read_text())['rows'])
    train_rows=[r for r in dev_rows if spl[str(r['donor'])]=='train']
    internal_rows=[r for r in dev_rows if spl[str(r['donor'])]=='dev']
    external=prepare(json.loads((HERE.parent/'allen.json').read_text())['rows'])
    selected={};rankings={};preds={}
    for meth in ('mean','last','exponential','power'):
        if meth in FAMILIES:
            params,rankings[meth]=train(train_rows,internal_rows,meth);selected[meth]=params
        else:params=dict(shape=None,ridge=None)
        preds[meth]=evaluate(external,meth,params['shape'],params['ridge'])
    summary={}
    for meth,rows in preds.items():
        summary[meth]={k:float(np.mean(list(donor_average(rows,k).values()))) for k in ('mae','cumulative_mae')}
    rng=np.random.default_rng(62417);diffs={}
    for meth in ['mean','last','power']:
        exp=list(donor_average(preds['exponential'],'mae').values())
        compare=list(donor_average(preds[meth],'mae').values())
        gaps=np.array(exp)-np.array(compare)
        draws=np.mean(rng.choice(gaps,(10000,len(gaps)),replace=True),axis=1)
        diffs['exponential_minus_'+meth]=dict(mean=float(gaps.mean()),ci_95=np.quantile(draws,[.025,.975]).tolist())
    print(json.dumps(dict(subsets={k:dict(sweeps=len(v),donors=len(set(r['donor']for r in v)),
                              future_intervals=sum(len(r['intervals'])-3 for r in v))
                      for k,v in [('train',train_rows),('dev',internal_rows),('external',external)]},
                      selected=selected,grid=rankings,metrics=summary,paired=diffs,predictions=preds),indent=2))
