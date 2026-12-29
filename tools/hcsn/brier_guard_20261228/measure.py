"""Evaluate both historical panels, saving all predictions and actual replacement rows."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from .guard import evaluate
from ..durable_cell_20261228.intervals import factors
from ..durable_cell_20261228.store import check
from ..online_cell_20261228.replay import SIZES


FIXED = ('unmodified','inside','compact_mix','no_stem','ema')


def read(folder,size,panel):
    meta = json.loads((folder/(size+'.json')).read_bytes())
    check(meta['panel']==sha256(panel.read_bytes()).hexdigest(),'panel')
    with np.load(folder/(size+'.npz'),allow_pickle=False) as z:
        fixed = {k:z[k] for k in (*FIXED,'h','mem','learn','mass','bias')}
    for key,val in fixed.items():
        check(meta['outputs'][key]==sha256(val.tobytes()).hexdigest(),'saved input')
    return meta,fixed


def aggregate(parts):
    names = list(parts[0]['loss'])
    repos = sorted(set(p['repo'] for p in parts))
    result = {}
    for key in names:
        av = []
        for repo in repos:
            av.append(np.mean([p['loss'][key] for p in parts if p['repo']==repo]))
        result[key] = dict(macro=float(np.mean(av)),
                           pooled=sum(p['loss'][key]*p['n'] for p in parts)/sum(p['n'] for p in parts))
    return result


def measure(folder,panel,out,size):
    meta,data = read(folder,size,panel)
    items = json.loads(panel.read_bytes())
    cols = np.column_stack([data[k] for k in FIXED]).astype(float)
    theta = factors(data['mass'],data['bias'])
    p,r = 0,0
    new,events,old,features,tables = [],[],[],[],[]
    for i,s in enumerate(items):
        y = np.array(s['y'][8:])
        n = len(y)
        ix = slice(p,p+n)
        rows = theta[r+7:r+n+7]
        basis = np.stack([data['mem'][i%4],data['learn'][i%4]])
        signals = data['h'][i,7:7+n]@basis.T
        x = np.column_stack((signals,np.ones(n,'<f4')))
        w,t,gaps = evaluate(cols[ix],x,rows,y)
        raw_gap = float(abs(t[:,8].clip(0,1)-cols[ix,1]).max())
        check(raw_gap<2e-5,'initial expression')
        losses = {key:float(np.mean((y-vals)**2)) for key,vals in zip(
            FIXED+('projected','substitution','midpoint'),np.column_stack([cols[ix],t[:,:3]]).T,strict=True)}
        tables.append(dict(repo=s['repo'],workflow=s['workflow'],n=n,loss=losses,
                            adjustments=int(t[:,7].sum()),mean_width=float(np.mean(t[:,4]-t[:,3])),
                            original_max_difference=raw_gap,**gaps))
        new.append(w)
        events.append(t)
        old.append(rows)
        features.append(x)
        p += n
        r += n+7
    check(p==len(cols) and r==len(theta),'coverage')
    weights,a,b,x = map(np.concatenate,[new,events,old,features])
    path = out/(size+'.npz')
    np.savez_compressed(path,weights=weights,features=x,source=b,experts=cols,events=a)
    return dict(size=size,source=meta['parent'],first_drive=meta['pin'],panel=meta['panel'],score_count=p,
        experts=FIXED,artifact_sha256=sha256(path.read_bytes()).hexdigest(),
        adjustments=int(a[:,7].sum()),row_entries_changed=int(np.count_nonzero(b!=weights)),
        changed_flags=int(sum((a[:,0]>=.5)!=(cols[:,1]>=.5))),
        max_initial_error=max(t['original_max_difference'] for t in tables),
        mean_width=float((a[:,4]-a[:,3]).mean()),max_prefix_gap=max(t['max_prefix_gap'] for t in tables),
        max_rounding_sum=max(t['rounding'] for t in tables),max_single_excess=float(a[:,5].max()),
        max_vs_ideal=float(abs(a[:,0]-a[:,9]).max()),
        total_squared_correction=float(a[:,6].sum()),methods=aggregate(tables),streams=tables)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for key in ('replay','panel','out'):
        p.add_argument(key,type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    a.out.mkdir(exist_ok=False,parents=True)
    for size in a.sizes:
        d = measure(a.replay,a.panel,a.out,size)
        (a.out/(size+'.json')).write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
        print(size,d['adjustments'],d['max_prefix_gap'],d['max_rounding_sum'],
              {k:round(v['macro'],7) for k,v in d['methods'].items()},flush=True)
