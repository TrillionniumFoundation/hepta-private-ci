"""Observe a cue or stop. Price thresholds use only the frozen training law."""
from pathlib import Path
import json
import time
import numpy as np
import hashlib

from forward_opt import Paid,MODES,CAP,require,solve,flags
from resource_opt import aggregate

BACKBONES=('phase','plain','joined')
OBJECTIVES=('fixed','neutral','forward')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(out,report):
    with out.open('x') as f:
        print(json.dumps(report,allow_nan=False,sort_keys=True,indent=2),file=f)


def training(root,receipt):
    item=json.loads(receipt.read_bytes())
    require(digest(root/'training.npz')==item['training'] and
          digest(root/'gates.json')==item['gates'],'training identity')
    data=np.load(root/'training.npz',allow_pickle=False)
    _,idx,counts=np.unique(data['person'],return_inverse=True,return_counts=True)
    return data,1./(len(counts)*counts[idx])


def conditional(q,w,f,g,j,fee,risk,code):
    pick=f==j
    return Paid(q[pick],w[pick]/w[pick].sum(),f[pick],g[pick],'feedback',fee,risk,code)


def price_effect(q,w,f,g,fee,risk,rules):
    # Conditional gaps computed on each original training subpopulation.
    detail=[]
    for j in (0,1):
        lo=[]
        hi=[]
        for code in (0,3):
            p=conditional(q,w,f,g,j,fee,risk,code)
            x=rules[code]
            gap,_,v=p.support(x)
            lo.append(v)
            hi.append(v+gap)
        detail.append([float(lo[1]-hi[0]),float(hi[1]-lo[0])])
    return detail


def combine(rules,code):
    a,b=rules[0],rules[3]
    z=a.copy()
    for j,yes in enumerate(flags(code)):
        if yes:
            z[4*j:4*j+4]=b[4*j:4*j+4]
            z[8+j*8:16+j*8]=b[8+j*8:16+j*8]
    return z


def bisect(q,w,f,g,j,risk,left,right):
    stop=conditional(q,w,f,g,j,0,risk,0)
    _,r=stop.fit()
    info=[]
    for _ in range(26):
        h=(left+right)/2.
        buy=conditional(q,w,f,g,j,h,risk,3)
        _,s=buy.fit()
        low=s['value']-r['value']-r['gap']
        high=s['value']+s['gap']-r['value']
        info.append([h,low,high])
        if low>1e-11:
            left=h
        elif high< -1e-11:
            right=h
        else:
            # At least 1/256 loss per extra unit of price, in both directions.
            left=max(left,h+256*(low-1e-11))
            right=min(right,h+256*(high+1e-11))
            break
    return dict(bracket=[left,right],steps=len(info),terminal=info[-1])


def train(root,receipt,dest,report):
    d,w=training(root,receipt)
    q=d['q']
    dest.mkdir(mode=0o700)
    t=time.perf_counter()
    output={}
    for kind in BACKBONES:
        f,g=d[kind+'_f'],d[kind+'_g']
        for risk in OBJECTIVES:
            rows=[]
            evidence=[]
            for fee in range(CAP):
                stats={}
                for mode in MODES:
                    rules,r=solve(q,w,f,g,mode,fee,risk,None)
                    path=dest/f'{kind}_{risk}_{fee}_{mode}.npz'
                    with path.open('xb') as stream:
                        np.savez(stream,**{str(j):v for j,v in rules.items()})
                    pick=r['selected']
                    stats[mode]=dict(code=pick,value=r['options'][pick]['value'],file=digest(path),
                                     gap=r['gap'],max_gap=max(a['gap'] for a in r['options'].values()))
                    if mode=='feedback':
                        bounds=price_effect(q,w,f,g,fee,risk,rules)
                        evidence.append(bounds)
                        differences=[]
                        for code,row in r['options'].items():
                            x=combine(rules,code)
                            task=Paid(q,w,f,g,mode,fee,risk,code)
                            trial,_=task.measure(x)
                            differences.append(abs(trial['value']-row['value']))
                        stats[mode].update(values=[r['options'][i]['value'] for i in range(4)],
                                           separation=max(differences))
                rows.append(stats)
            transitions=[]
            for j in range(2):
                a=[(i,r[j]) for i,r in enumerate(evidence)]
                positive=[i for i,(l,u) in a if l>1e-11]
                negative=[i for i,(l,u) in a if u< -1e-11]
                if positive and negative:
                    start,stop=max(positive),min(negative)
                    require(start<stop,'threshold')
                    transitions.append(bisect(q,w,f,g,j,risk,start,stop))
                else:
                    transitions.append(dict(positive=positive,negative=negative))
                for (_,z),(_,r) in zip(a,a[1:]):
                    require(r[0]<=z[1]-1./256+1e-10,'single crossing')
            mixed=[i for i,a in enumerate(rows) if a['feedback']['code'] in (1,2)]
            output[kind+'_'+risk]=dict(price=rows,conditional=evidence,threshold=transitions,mixed=mixed)
            print(kind,risk,len(mixed),round(time.perf_counter()-t,2),flush=True)
    write(report,dict(models=output,source=digest(receipt),elapsed=time.perf_counter()-t))


if __name__=='__main__':
    import sys
    train(*(Path(x) for x in sys.argv[1:]))
