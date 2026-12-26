"""Equal maximum attempt budgets over a finite empirical four-teacher panel."""
from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from collections import Counter
from itertools import product
from math import comb
import hashlib,json
import numpy as np
D=Path(__file__).resolve().parent
SRC=D.parents[1]/'decentralized-cell-learning-r14-20261213'/'outcome/panel.json'
SCALE=12**4
ARMS='cfmo'
ORDERS=[p for length in range(1,5) for p in product(range(4),repeat=length)]
def load():
    data=SRC.read_bytes()
    assert hashlib.sha256(data).hexdigest()=='ea9b1a0a899c99fe90b2fc356685d443634158889e5d6f8d8882d0a76a721102'
    panel=json.loads(data)['tasks']
    assert len(panel)==278
    names=sorted(set(v['group'] for v in panel.values() if v['group']))
    assert len(names)==87
    account=[];domain=[];counts=[]
    for k,v in sorted(panel.items()):
        assert (v['group'] is None)==(v['domain']=='telecom')
        account.append(names.index(v['group']) if v['group'] else len(names))
        if not v['group']:names.append(k)
        domain.append(['airline','retail','telecom'].index(v['domain']))
        y=np.array([[z[0] for z in v['results'][a]] for a in ARMS])
        assert y.shape==(4,4) and set(y.ravel())<={0,1}
        counts.append(y.sum(1))
    assert len(names)==201
    acct,domain=np.array(account),np.array(domain)
    groups=np.zeros((201,278),dtype='int64')
    labels=np.zeros(201,dtype='int64')
    for j in range(201):
        ix=(acct==j)
        assert len(set(domain[ix]))==1 and 60%sum(ix)==0
        groups[j,ix]=60//sum(ix)
        labels[j]=domain[ix][0]
    assert (labels[:87]<2).all() and (labels[87:]==2).all()
    return np.array(counts),groups,labels

def cost_panel(counts,replace=False,copula='independent'):
    # failure probability times 12 for all four within-source attempt counts
    a=np.empty((5,5),dtype='int64')
    if replace:
        # For replacement use 4**k and a common multiplier across the prefix.
        for k in range(5):
            for v in range(5):a[k,v]=(4-v)**k
    else:
        for k in range(5):
            for v in range(5):a[k,v]=comb(4-v,k)*(12//comb(4,k))
    survived={():np.full(len(counts),SCALE,dtype='int64')}
    rows=[]
    for p in ORDERS:
        multiplicity=np.bincount(p,minlength=4)
        t=a[multiplicity,counts]
        if copula=='independent':
            joint=t.prod(1)*(SCALE//(4**len(p)) if replace else 1)
        else:
            if replace:raise ValueError('bounds reported for without-replacement draws only')
            margins=t*(SCALE//12)
            if copula=='minimum_success':joint=margins.min(1)
            elif copula=='maximum_success':joint=np.maximum(0,margins.sum(1)-3*SCALE)
            else:raise ValueError('unknown coupling')
        survived[p]=joint
        assert np.all(joint<=survived[p[:-1]])
        calls=sum(survived[p[:j]] for j in range(len(p)))
        rows.append(np.stack((SCALE-joint,calls),axis=1))
    return np.stack(rows,axis=1)

def report(v):
    # Every entry is an exact numerator over len(v) * 60 * SCALE.
    s,c=v.sum(0)
    return [int(s),int(c)]
def choose(cost,keep,domain,style,penalty):
    # Lexicographic key: expected utility, fewer calls, then lexicographic order.
    n=len(domain)
    ids=np.flatnonzero(keep)
    def fit(mask):
        a=cost[mask].sum(0)
        assert mask.any()
        values=a[ids,0]*10-a[ids,1]*penalty
        return int(ids[np.lexsort((ids,a[ids,1],-values))[0]])
    if style=='oracle':
        sub=cost[:,ids]
        return ids[np.lexsort((sub[:,:,1],penalty*sub[:,:,1]-10*sub[:,:,0]),axis=1)[:,0]]
    train=domain<2
    out=np.full(n,fit(train),int)
    for f in range(5):
        te=(np.arange(n)%5==f)&train
        tr=train&~te
        for d in (0,1):
            use=(domain==d)
            out[te&use]=fit(tr&use if style=='domain' else tr)
    return out
def compare(row):
    s=row[:,0]
    return [int((s>0).sum()),int((s<0).sum()),int(s.min()),int(s.max()),*report(row)]
def experiment():
    counts,groups,domain=load()
    tables={}
    for name,replace,kind in [('base',False,'independent'),('replace',True,'independent'),
                            ('lower',False,'minimum_success'),('upper',False,'maximum_success')]:
        values=cost_panel(counts,replace,kind)
        tables[name]=(groups@values.reshape(len(counts),-1)).reshape(201,len(ORDERS),2)
    for sign,y in ((1,0),(-1,1)):
        assert (sign*tables['lower'][:,:,y]<=sign*tables['base'][:,:,y]).all()
        assert (sign*tables['base'][:,:,y]<=sign*tables['upper'][:,:,y]).all()
    labels={'main':domain<2,'transfer':domain==2}
    result={}
    for b in range(1,5):
        candidates={'same':np.array([len(p)==b and len(set(p))==1 for p in ORDERS]),
                    'distinct':np.array([len(p)==b and len(set(p))==b for p in ORDERS]),
                    'free':np.array([len(p)==b for p in ORDERS])}
        for x in range(4):
            candidates[ARMS[x]]=np.array([p==(x,)*b for p in ORDERS])
        for penalty in (0,1):
            for train in ('base','replace','lower'):
                a=tables[train]
                for style in ('global','domain','oracle'):
                    if (penalty or train!='base') and style!='domain':continue
                    choices={}
                    for name,eligible in candidates.items():
                        if len(name)==1 and (style!='domain' or penalty or train!='base'):continue
                        choices[name]=choose(a,eligible,domain,style,penalty)
                    for tag,mask in labels.items():
                        dist={}
                        for name,index in choices.items():
                            o=index[mask];z=np.flatnonzero(mask)
                            used=Counter(''.join(ARMS[i] for i in ORDERS[j]) for j in o)
                            dist[name]=dict(counts=dict(used),**{k:report(v[z,o]) for k,v in tables.items()})
                            dist[name]['paired']=compare(a[z,o]-a[z,choices['same'][mask]])
                        if penalty==0 and train=='base' and style=='domain':
                            sums=np.array([dist[x]['base'] for x in ARMS]).sum(0)
                            dist['uniform_times_four']=sums.tolist()
                        result[f'{tag}/{b}/{style}/{train}/{penalty}']=dist
    # Per-task empirical success probability of each strongest one-shot arm.
    quality=np.array([(counts.max(1)*SCALE//4),(counts.min(1)*SCALE//4)]).T
    return dict(task_count=len(counts),denominator_per_group=60*SCALE,groups={k:int(v.sum()) for k,v in labels.items()},
                extreme={k:report((groups@quality)[v]) for k,v in labels.items()},results=result)
if __name__=='__main__':
    print(json.dumps(experiment(),sort_keys=True,separators=(',',':')))
