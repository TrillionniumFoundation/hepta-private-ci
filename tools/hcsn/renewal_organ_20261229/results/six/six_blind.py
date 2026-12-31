"""CPU recognition from pinned integer frames only. No corpus metadata or answer access."""
from pathlib import Path
import hashlib,json,io,time
import numpy as np
from grid_stem import ARTIFACT,load_core
from six_field import expand
from six_writes import load_child,reopen
from six_control import recover
from six_curve import decode
from six_duration import predict
from six_devscore import save
RECEIPT='aa2b5ab05088504a624bcaa1ce8cd433e86a24161bec5803e322cd079eccf841'
CONTROL='dcbbc90709a16b4e3c8f815e1167556e724429d07735a4908d1dda9b358f427b'
POOL='1d1eaf463c18ac3b0ea41d00e09653fec80f773e4bde45221afdfbada8452864'
ARMS=('hdiff4','ediff4','hdiff0','ediff0','duration')
ROWS=dict(hold0=1100,hold1=940,synth=100)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(path,pin):
    b=path.read_bytes()
    if sha(b)!=pin:raise ValueError('file identity')
    return b
def frames_at(p,rec,n):
    with np.load(io.BytesIO(read(p,rec['file'])),allow_pickle=False)as a:z=dict(a)
    if set(z)!={'frames','offset'}or {k:sha(x.tobytes())for k,x in z.items()}!=rec['arrays']:raise ValueError('features')
    f=z['frames'];t=z['offset']
    if f.dtype.str!='<i2' or f.shape!=(rec['frames'],31) or t.dtype.str!='<i4' or t.shape!=(n+1,):raise ValueError('format')
    if t[0]!=0 or t[-1]!=len(f)or np.any(np.diff(t)<0)or np.sum(np.diff(t)>0)!=rec['counts']['ok']:raise ValueError('media')
    return f,t
def legal(y,n):
    return y.shape==(n,6) and y.dtype.str=='<i4' and np.all(((y>=0)&(y<(4,4,4,25,10,4))).all(1)|(y==-1).all(1))
def classify(f,t,child,weights,arms):
    out={};cost={}
    def call(name,fn):
        a=time.process_time();b=time.perf_counter();x=fn()
        cost[name]=dict(cpu=round(time.process_time()-a,5),wall=round(time.perf_counter()-b,5))
        print(name,cost[name],flush=True)
        return x
    good=np.diff(t)>0
    for feature in ('hdiff','ediff'):
        names=[k for k in arms if k.startswith(feature)]
        if not names:continue
        x=call(feature,lambda:expand(child,f,t,(feature,))[feature])
        for k in names:out[k]=call(k,lambda:decode(x,t,good,weights[k],.35,1.))
        del x
    if 'duration' in arms:
        out['duration']=call('duration',lambda:np.array([predict(weights['duration'],f[s:e])
                     if e>s else [-1]*6 for s,e in zip(t,t[1:])],dtype='<i4'))
    for v in out.values():
        if not legal(v,len(good))or np.any(v[~good]!=-1):raise ValueError('unsupported output')
    return {k:out[k]for k in arms},cost
def load(parent,core,heads,ctrl,arms):
    child=load_child(load_core(parent/ARTIFACT),core)
    rec=json.loads(read(heads/'readouts.json',RECEIPT))
    dur=json.loads(read(ctrl/'control.json',CONTROL))
    weights={k:reopen(heads/(k+'.npz'),rec['heads'][k])for k in arms if k!='duration'}
    if 'duration'in arms:weights['duration']=recover(ctrl/'duration.npz',dur)
    return child,weights
def run(parent,core,heads,ctrl,pool,d,parts=tuple(ROWS),arms=ARMS):
    if not parts or not set(parts)<=set(ROWS)or not arms or not set(arms)<=set(ARMS):raise ValueError('scope')
    child,weights=load(parent,core,heads,ctrl,arms)
    media=json.loads(read(pool/'wave_pool.json',POOL));results={}
    for part in parts:
        f,t=frames_at(pool/(part+'.npz'),media[part],ROWS[part])
        y,cost=classify(f,t,child,weights,arms)
        p=d/(part+'.out.npz')
        with p.open('xb')as fp:np.savez(fp,**y)
        results[part]=dict(rows=len(t)-1,file=sha(p.read_bytes()),arrays={n:sha(a.tobytes())for n,a in y.items()},
                   timing=cost,refused={n:int(np.sum(a[:,0]<0))for n,a in y.items()})
        print(part,results[part]['file'],flush=True)
    save(d,'prediction.json',dict(heads=RECEIPT,control=CONTROL,pool=POOL,partitions=results))
