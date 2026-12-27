"""Data-only reconstruction of the 10 public tasks. No imports from the release."""
from pathlib import Path
from hashlib import sha256
import json
import os

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get("TABULAR_SOURCE", HERE/'.cache'))
COMMIT='e715f507416315e7fb7b8b4b0f06beec2a093b93'
TARGET={
    'rain_tomorrow':'rain_tomorrow','pm25_tomorrow':'pm25_high_tomorrow',
    'gust_tomorrow':'windy_tomorrow','cooldown_tomorrow':'cooldown_tomorrow',
    'ozone_tomorrow':'ozone_high_tomorrow','waves_tomorrow':'rough_sea_tomorrow',
    'river_tomorrow':'river_rising_tomorrow','quake_felt':'felt_reported',
    'hn_popular':'popular','fx_control':'eur_up_tomorrow'}
STUDY=tuple(k for k in TARGET if k!='fx_control')

def check(ok,msg):
    if not ok:
        raise ValueError(msg)

def sha(data):
    return sha256(data).hexdigest()

def chain():
    pins=json.loads((HERE/'sources.json').read_text())
    check(pins['commit']==COMMIT and len(pins['files'])==120,'source inventory')
    for name,h in pins['files'].items():
        check((ROOT/name).resolve().is_relative_to(ROOT.resolve()),'outside tree')
        check(sha((ROOT/name).read_bytes())==h,'source changed '+name)
    return sha((HERE/'sources.json').read_bytes())

def name(task,blind):
    check(task in TARGET and blind in (0,1),'task')
    return task+('_blind' if blind else '')

def source(task,blind,split):
    check(split in range(5),'split')
    return ROOT/f'bench/results/circuits/fresh-{name(task,blind)}-s{split}/build.py'

def rows(task,blind):
    tag=TARGET[task]
    d=pd.read_csv(ROOT/f'bench/fresh_data/{task}.csv')
    y=d.pop(tag).astype(str)
    check(len(set(y))==2 and len(d)<=4500,'scope')
    yi=np.searchsorted(np.unique(y),y)
    if not blind:
        return d,yi,False
    rng=np.random.default_rng(12345)
    a=d.iloc[:,rng.permutation(len(d.columns))].copy()
    a.columns=['f'+str(i+1) for i in range(a.shape[1])]
    for col in a.columns:
        x=a[col]
        if x.dtype.kind in 'iuf':
            x=x.astype(float)
            alpha=rng.uniform(.2,5.)*rng.choice([-1,1])/(float(x.std()) or 1.)
            a[col]=(alpha*x+rng.uniform(-50,50)).round(4)
        else:
            order=rng.permutation(np.unique(x.astype(str)))
            a[col]=x.astype(str).map({v:'L'+str(i) for i,v in enumerate(order)})
    flip=bool(rng.permutation(np.unique(y))[0]!=np.unique(y)[0])
    return a,yi^int(flip),flip

def split(y,i):
    return train_test_split(np.arange(len(y)),train_size=32,random_state=i,stratify=y)

def encode(d,idx):
    f=[]
    cols=[]
    for name in d.columns:
        x=d[name]
        tr=x.iloc[idx].reset_index(drop=True)
        base=dict(column=name,name=name)
        if x.dtype.kind in 'iuf':
            tr=tr.astype(float)
            median=float(tr.median()) if tr.notna().any() else 0.
            tr=tr.fillna(median)
            mu,sd=float(tr.mean()),float(tr.std(ddof=0))
            if sd<=1.e-12:
                sd=1.
            f.append(dict(base,kind='numeric',mean=mu,std=sd,median=median))
            cols.append((x.astype(float).fillna(median).to_numpy()-mu)/sd)
        else:
            for val in tr.astype(str).value_counts().index[:12]:
                f.append(dict(base,kind='onehot',name=name+'='+val,level=val))
                cols.append((x.astype(str).to_numpy()==val).astype(float))
    z=np.column_stack(cols)
    check(np.isfinite(z).all(),'features')
    return z,f

def audit():
    out={}
    for task in TARGET:
        d,y,_=rows(task,0)
        a,v,flip=rows(task,1)
        overlap=[]
        sub=[]
        full=[]
        order=[]
        for i in range(5):
            n,nt=split(y,i)
            b,bt=split(v,i)
            overlap.append(len(set(n)&set(b)))
            order.append(bool(np.array_equal(n,b) and np.array_equal(nt,bt)))
            full.append(len(set(nt)&set(bt)))
            if i<3:
                k=np.random.default_rng(1000+i).choice(len(nt),200,replace=False)
                sub.append(len(set(nt[k])&set(bt[k])))
        out[task]=dict(flip=flip,train_intersection=overlap,test_intersection=full,
                       same_order=order,subset_intersection=sub,rows=len(d))
    return dict(code=sha(Path(__file__).read_bytes()),sources=chain(),tasks=out)

if __name__=='__main__':
    print(json.dumps(audit(),indent=2,sort_keys=True))
