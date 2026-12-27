"""Public E6 interactions. No independent law, outcomes or test data here."""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[variable]='1'
from copy import deepcopy
import gzip
import json
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
from scipy.linalg import expm
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
SOURCE=ROOT/'research/wsp_continuation_20261226_e044/safe_action_margin_v6'
PINS=ROOT/'neuron_evidence/pinned.sha256'
FILE=ROOT/'research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz'
PIN='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'
TRAIN,RANDOM,TEST,BOOT=2012167401,2012167402,2012167497,2012167498
SLICES={'threshold':list(range(76,85)),'clock':[8]+list(range(43,85)),'drive':list(range(43,85))}
STOP=(0,4,5)
ORDER=np.array([2,1,0,5,4,3,8,7,6])

def check(ok,msg):
    if not ok:
        raise ValueError(msg)
def sha(data):
    return sha256(data).hexdigest()
def pack(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
check(__debug__ and sha(FILE.read_bytes())==PIN,'source')
for line in PINS.read_text().splitlines():
    digest,name=line.split()
    check(sha((SOURCE/name).read_bytes())==digest,'source')
sys.path.insert(0,str(SOURCE))
import context
import worlds
MODEL=json.loads(gzip.decompress(FILE.read_bytes()))
del MODEL['nominal_raw']
CTX,BASE,LAW,_=context.load_model_context(MODEL)
Actor=CTX.deploy['NumpyPolicy']
NET=BASE.network

def view(actor,public,state):
    mass,bank,extra=actor.represent(public,state)
    return np.r_[extra,mass,bank]

def read(actor,p,s,x):
    # Run the unchanged E6 head, substituting the supplied encoder output.
    actor.represent=lambda p,s:(x[43:76],x[76:],x[:43])
    try:
        y=actor.predict(p,s)
    finally:
        del actor.represent
    return np.asarray(y['q'])

def action(q,legal):
    check(len(q)==6 and np.isfinite(q).all(),'scores')
    k=int(np.argmax(np.where(legal,q,-np.inf)))
    check(legal[k],'mask')
    return k

def child(p,s,a,bit):
    due=CTX.due_request(p,s,a)
    event=(None if bit is None else
           dict(observation_tick=due,failure=True) if bit==-1 else
           dict(observation_tick=due,observation=int(bit)))
    out=CTX.successor(p,s,a,event)
    check(out['budget']>=0 and out['charges']>=s['charges'],'cost or budget')
    return out

def path(p,rng):
    s=CTX.initial(p)
    for i in range(7):
        yield s
        if i==6:
            return
        legal=CTX.legal(p,s)
        a=3 if legal[3] else 2 if legal[2] else 1
        bit=None
        if CTX.due_request(p,s,a) is not None:
            bit=int(rng.integers(-1 if p['failure_probability'] else 0,2))
        s=child(p,s,a,bit)

def clock(p,state,wrong=False):
    s=deepcopy(state)
    for rec in s['history']:
        i=rec['source_tick']
        due=i+(1 if wrong else p['read_delay'][i])
        check(due<=s['tick'],'future')
        rec.update(observation_tick=due,reliability=p['reliability'][due-1])
        s['last_reliability']=rec['reliability']
    return s

def table_encoders(wrong):
    cache=Actor(MODEL)
    cache.tables={(dt,k):BASE.tables[dt,-k if wrong else k] for dt,k in BASE.tables}
    expected={(dt,k):expm(dt*np.array(MODEL['core']['generators'][str(k)])) for dt,k in cache.tables}
    rebuilt=Actor(MODEL)
    rebuilt.tables=expected
    restored=Actor(MODEL)
    hit=0
    for (dt,k),ref in expected.items():
        candidates=[a for a in [-1,0,1] if np.max(abs(cache.tables[dt,a]-ref))<=1.e-11]
        check(len(candidates)==1,'ambiguous derived-table mapping')
        hit+=int(candidates[0]!=k)
        restored.tables[dt,k]=cache.tables[dt,candidates[0]]
    return cache,restored,rebuilt,hit

TABLES={v:table_encoders(v) for v in (False,True)}

def distort(tag,p,s,x,active):
    if tag=='threshold':
        z=x.copy()
        if active:
            z[76:]=x[76:][ORDER]
        # Valid tails must be nonincreasing. Reject unrecognized configurations.
        d=np.diff(z[76:].reshape(3,3),axis=1)
        flag=bool(np.any(d>0))
        check(not flag or np.all(d>=0),'ambiguous bank')
        return z,flag,None
    if tag=='clock':
        seen=clock(p,s,True) if active else s
        flag=any(h['observation_tick']!=h['source_tick']+p['read_delay'][h['source_tick']]
                 for h in seen['history'])
        return (view(BASE,p,seen) if flag else x),flag,seen
    if tag=='drive':
        source,restored,rebuilt,hit=TABLES[active]
        return (view(source,p,s) if hit else x),bool(hit),restored
    raise ValueError('unknown fault')

def recover(tag,p,s,z,flag,context):
    if not flag:
        return z
    if tag=='threshold':
        return np.r_[z[:76],z[76:][ORDER]]
    if tag=='clock':
        return view(BASE,p,clock(p,context))
    if tag=='drive':
        return view(context,p,s)
    raise ValueError('unknown fault')

def collect():
    rng=np.random.default_rng(RANDOM)
    output=[]
    for p in worlds.sample(TRAIN,96,'protection'):
        for s in path(p,rng):
            x=view(BASE,p,s)
            original=BASE.predict(p,s)
            check(np.array_equal(original['q'],read(BASE,p,s,x)),'original split')
            row=dict(x=x,q=original['q'],mask=CTX.legal(p,s))
            for tag,ind in SLICES.items():
                z,flag,obj=distort(tag,p,s,x,True)
                check(np.array_equal(x,recover(tag,p,s,z,flag,obj)),'repair')
                check(set(np.flatnonzero(x!=z))<=set(ind),'slice')
                row[tag]=z
                row[tag+'_seen']=flag
            output.append(row)
    return {k:np.stack([r[k] for r in output]) for k in output[0]}

def modular(a,prime=2147483647):
    def integer(v):
        x,d=float(v).as_integer_ratio()
        return (x%prime)*pow(int(d),-1,prime)%prime
    return np.array([[integer(x) for x in v] for v in a],dtype=np.int64)

def geometry(c,x,w):
    prime=2147483647
    a=modular(c)
    b=modular(x)
    r=modular(w)
    findings=[]
    for col in range(a.shape[1]):
        pivots=np.flatnonzero(a[len(findings):,col])
        if not len(pivots):
            continue
        k=len(findings)
        j=int(pivots[0])+k
        a[[k,j]]=a[[j,k]]
        p=int(a[k,col])
        findings.append([j,p])
        a[k]=(a[k]*pow(p,-1,prime))%prime
        a[k+1:]=(a[k+1:]-a[k+1:,col:col+1]*a[k])%prime
    diff=(modular(c)-b)%prime
    witness=np.zeros((len(c),len(w)),dtype=np.int64)
    for j in range(w.shape[1]):
        witness=(witness+diff[:,j:j+1]*r[:,j])%prime
    nz=int(np.count_nonzero(witness))
    check(len(findings)==w.shape[1] and nz>0,'full rank and nonzero conditions')
    return dict(rank=len(findings),dimension=w.shape[1],prime=prime,
                pivot_digest=sha(pack(findings)),nonzero_mod=nz,
                changed_rows=int(np.count_nonzero(np.any(x!=c,axis=1))))
