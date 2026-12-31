"""Materialize an audio child as explicit nonzero F32 values plus exact inherited tables.
Only the independent speech head is consumed. The parent's old readout is inactive.
"""
import json,hashlib
import numpy as np
from six_field import child
from grid_stem import IDENTITY

def sha(x):
    return hashlib.sha256(x).hexdigest()
KEEP={'rates','memory_weights','readout'}
def write(parent):
    kid=child(parent)
    src={}
    for k,v in sorted(kid.items()):
        dtype='<f8' if k in ('rates','memory_weights') else '<f4'
        w=np.ascontiguousarray(v,dtype=dtype)
        raw=w.tobytes()
        assert np.array_equal(w,v)
        row=dict(shape=list(v.shape),dtype=dtype,sha256=sha(raw))
        if k in KEEP:
            assert np.array_equal(v,parent[k])
            row['inherits']=True
        else:
            nz=np.flatnonzero(w)
            row['entries']=[[int(i),float(w.flat[i])]for i in nz]
        src[k]=row
    return json.dumps(dict(parent=IDENTITY,active_head='external_six_states',schema=1,tensors=src),
               sort_keys=True,allow_nan=False,separators=(',',':'))+'\n'
def read(parent,raw):
    table=json.loads(raw)
    if table.get('parent')!=IDENTITY or table.get('active_head')!='external_six_states' or table.get('schema')!=1:
        raise ValueError('invalid identity')
    tensors=table['tensors']
    if set(tensors)!=set(parent):raise ValueError('keys')
    out={}
    for k,v in parent.items():
        r=tensors[k]
        t='<f8' if k in ('rates','memory_weights') else '<f4'
        if list(v.shape)!=r['shape'] or t!=r['dtype']:raise ValueError('layout')
        if k in KEEP:
            if not r['inherits'] or 'entries'in r:raise ValueError('parent')
            a=v.astype(t)
        else:
            a=np.zeros_like(v,dtype=t)
            prev=-1
            for i,value in r['entries']:
                if type(i)!=int or not prev<i<a.size or not np.isfinite(value) or not value:raise ValueError('entry')
                a.flat[i]=value
                if a.flat[i].item()!=value:raise ValueError('not stored exactly')
                prev=i
        if sha(a.tobytes())!=r['sha256']:raise ValueError('tensor')
        out[k]=a.astype(float)
    return out
