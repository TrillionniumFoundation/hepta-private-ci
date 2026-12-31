"""Bind two prediction jobs by raw array and file hash. No media index or answer access."""
import json,io
import numpy as np
from six_blind import sha,read,legal,ARMS,ROWS,RECEIPT,CONTROL,POOL
from six_devscore import save
def recover(jobs,pins):
    if len(jobs)!=len(pins)or len(set(pins))!=len(pins):raise ValueError('job receipts')
    predictions={k:{} for k in ROWS}
    report={}
    for parent,pin in zip(jobs,pins):
        z=json.loads(read(parent/'prediction.json',pin))
        if (z['heads'],z['control'],z['pool'])!=(RECEIPT,CONTROL,POOL)or set(z['partitions'])!=set(ROWS):raise ValueError('mixed runs')
        report[pin]=z['partitions']
        for name,n in ROWS.items():
            q=z['partitions'][name]
            b=read(parent/(name+'.out.npz'),q['file'])
            with np.load(io.BytesIO(b),allow_pickle=False)as f:y=dict(f)
            if q['rows']!=n or not set(y)<=set(ARMS)or set(y)&set(predictions[name]):raise ValueError('unexpected predictions')
            if {k:sha(a.tobytes())for k,a in y.items()}!=q['arrays']:raise ValueError('array identity')
            for k,a in y.items():
                if not legal(a,n)or int((a[:,0]<0).sum())!=q['refused'][k]:raise ValueError('output')
                predictions[name][k]=a
    if any(set(v)!=set(ARMS)for v in predictions.values()):raise ValueError('incomplete jobs')
    seals={name:sha(np.stack([v[k]for k in ARMS],axis=1).astype('<i4').tobytes())for name,v in predictions.items()}
    return predictions,dict(heads=RECEIPT,control=CONTROL,pool=POOL,arms=list(ARMS),order=list(ROWS),jobs=report,combined=seals)
def freeze(jobs,pins,d):
    _,report=recover(jobs,pins)
    save(d,'locked.json',report)
def open_seal(jobs,pins,p,lock):
    seal=json.loads(read(p,lock))
    data,rebuilt=recover(jobs,pins)
    if rebuilt!=seal:raise ValueError('altered prediction seal')
    return data
