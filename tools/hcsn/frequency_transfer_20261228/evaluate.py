"""Apply the locked two-event rule and symmetric timing controls to new repositories."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from ..durable_cell_20261228.intervals import gated, factors, NativeAffine, native_rows
from ..durable_cell_20261228.review import controls
from ..durable_cell_20261228.store import check
from ..online_cell_20261228.controller import basic,propose
from ..online_cell_20261228.replay import SIZES
from .protocol import select,REPOS


PRIMARY = ('parent','live','always','compact_live','compact_gated',
           'no_stem_live','ema','constant')


def stream(obs,h,mem,learn,parent,core):
    # h[t] is the hidden state immediately after obs[t], predicting obs[t+1].
    # No future label is used to select the current state or readout.
    y = obs[:-1]
    gold = obs[8:]
    p,w,b,mass = propose(y,h,mem,learn)
    q,z,u,v = controls(y)
    first = np.arange(len(gold))//2*2
    src = first+7
    candidate = np.sum(h[7:]*w[src],axis=1)+b[src]
    frozen = np.sum(q[src]*v[src,:6],axis=1)+np.sum(z[7:]*v[src,6:],axis=1)
    compact_parent = z[7:].mean(axis=1)
    six = np.sum(q[src]*u[src],axis=1)
    def clip(a):
        return np.asarray(a,dtype=float).clip(0,1)
    def rule(base,new):
        return gated(gold,clip(base),clip(new),2)
    base = parent[7:]
    pred = dict(gated=rule(base,candidate),parent=base,live=p['inside'][7:],always=candidate,
                compact_live=p['compact_mix'][7:],compact_gated=rule(compact_parent,frozen),
                no_stem_live=p['no_stem'][7:],ema=p['ema'][7:],constant=p['constant'][7:],
                compact_always=frozen,no_stem_always=six,compact_same_parent=rule(base,frozen))
    # Native paths must use only the three most recently published scalar coefficients.
    directions = np.stack((mem,learn))
    pair = core.linear(h[None],directions,np.zeros(2,'<f4'))[0]
    coeff = factors(mass,b)
    compact = native_rows(core,pair[7:],coeff[src,:2],coeff[src,2])[0]
    pred['hia_gated'] = rule(base,compact)
    pred['hia_always'] = compact
    check(all(v.shape==gold.shape and np.isfinite(v).all() for v in pred.values()),'forecasts')
    # Direct prefix re-execution at every write boundary on the saved representation.
    # Hidden trajectory causality is checked independently on the underlying model.
    for t in range(7,len(y),2):
        _,w0,b0,_ = propose(y[:t+1],h[:t+1],mem,learn)
        check(np.max(abs(w0[-1]-w[t]))<1.e-6 and abs(b0[-1]-b[t])<1.e-6,'future leakage')
    return {k:clip(v) for k,v in pred.items()},coeff[np.arange(7,len(y),2)]


def results(rows,keys):
    repos = sorted({r['repo'] for r in rows})
    repo = {k:np.array([np.mean([r['metrics'][k]['brier'] for r in rows if r['repo']==s])
                        for s in repos]) for k in keys}
    summary = {}
    for k,v in repo.items():
        d = repo['gated']-v
        measures = [r['metrics'][k] for r in rows]
        rest = [float(np.delete(d,i).mean()) for i in range(len(d))] if len(d)>1 else []
        ok = (len(d)>=6 and np.mean(d)<0 and sum(d< -1.e-10)>len(d)/2 and max(rest)<0)
        summary[k] = dict(brier=float(v.mean()),wins=int(sum(d< -1.e-10)),losses=int(sum(d>1.e-10)),
                          largest_loo=max(rest,default=None),better=bool(ok),
                          **{name:sum(r[name] for r in measures) for name in ('false_alarms','missed','hits')})
    return dict(repositories=len(repos),streams=len(rows),observations=sum(r['n'] for r in rows),
                by_method=summary,passes=all(summary[k]['better'] for k in PRIMARY))


def assess(folder,panel,panel_hash,size,native,dest):
    m = json.loads((folder/(size+'.json')).read_bytes())
    check(m['panel']==panel_hash and m['size']==size,'wrong input')
    with np.load(folder/(size+'.npz'),allow_pickle=False) as f:
        data = {k:f[k] for k in ('h','mem','learn','base','inside')}
    for k,z in data.items():
        check(sha256(z.tobytes()).hexdigest()==m['outputs'][k],'identity')
    rows,events,weights = [],[],[]
    native.reset()
    for i,s in enumerate(panel):
        obs = np.array(s['y'])
        lane = i%4
        n = len(obs)-1
        h = data['h'][i,:n]
        forecasts,coef = stream(obs,h,data['mem'][lane],data['learn'][lane],
                                   data['base'][i,:n,lane],native)
        truth = obs[8:]
        metrics = {k:dict(brier=float(np.mean((p-truth)**2)),hits=int(sum((p<.5)&(truth==0))),
                          false_alarms=int(sum((p<.5)&(truth==1))),missed=int(sum((p>=.5)&(truth==0))))
                   for k,p in forecasts.items()}
        rows.append(dict(repo=s['repo'],workflow=s['workflow'],n=len(truth),
                         variable=len(set(obs))==2,metrics=metrics))
        events.append(forecasts)
        weights.append(coef)
    fields = {k:np.concatenate([p[k] for p in events]) for k in events[0]}
    np.testing.assert_allclose(fields['live'],data['inside'],atol=2.e-6,rtol=0)
    codes = np.concatenate(weights)
    path = dest/(size+'.npz')
    np.savez_compressed(path,coefficients=codes,**fields)
    def compare(k):
        p,q = fields[k],fields['hia_'+k]
        return dict(max_diff=float(abs(p-q).max()),flips=int(sum((p>=.5)!=(q>=.5))))
    return dict(size=size,panel=panel_hash,parent=m['parent'],drive=m['pin'],
                measured_sha256=sha256(path.read_bytes()).hexdigest(),prefixes=len(codes),
                native=dict(rows=native.rows,products=native.macs,
                            always=compare('always'),gated=compare('gated')),
                all=results(rows,fields),variable=results([r for r in rows if r['variable']],fields),
                streams=rows)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for k in ('raw','panel','replay','dest'):
        p.add_argument(k,type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    records = json.loads(a.raw.read_bytes())
    panel = json.loads(a.panel.read_bytes())
    check(tuple(records)==REPOS and select(records)==panel,'wrong sampling')
    a.dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        core = NativeAffine(tmp)
        for size in a.sizes:
            r = assess(a.replay,panel,sha256(a.panel.read_bytes()).hexdigest(),size,core,a.dest)
            (a.dest/(size+'.json')).write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
            print(size,r['all']['passes'],r['native'],flush=True)
