"""Scoring side of a log-only repair exercise. Never imported by the editor."""
from collections import Counter
import copy
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'research/wsp_continuation_20261226_e044/safe_action_margin_v6'
PINS=ROOT/'neuron_evidence/pinned.sha256'
PIN='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'
DOCS=('duration','drive','reliability','read_price','read_delay','latency_price',
      'repair_price','failure_probability','prior_distance')
END=(0,4,5)

def require(x,reason):
    if not x:
        raise ValueError(reason)

def sha(b):
    return sha256(b).hexdigest()

def pack(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

for line in PINS.read_text().splitlines():
    digest,name=line.split()
    require(sha((SRC/name).read_bytes())==digest,'upstream dependency')
sys.path.insert(0,str(SRC))
import context
import worlds

RAW=(ROOT/'research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz').read_bytes()
require(sha(RAW)==PIN,'checkpoint')
ORIGINAL=json.loads(gzip.decompress(RAW))
PRIVATE=ORIGINAL.pop('nominal_raw')  # Simulator law only.
CTX,BASE,LEARNED,_=context.load_model_context(ORIGINAL)
ACTOR=CTX.deploy['NumpyPolicy']
VISIBLE={k:ORIGINAL[k] for k in ('network','coordinates','confusion')}
VISIBLE['tables']=ORIGINAL['core']['tables']
NET=BASE.network
ANCHOR=np.r_[NET['w2'][3],NET['b2'][3]]
ENV=np.asarray(BASE.artifact['coordinates'])>0
PRIOR=CTX.deploy['prior_mass']

@lru_cache(None)
def transition(law,dt,drive):
    if law==0:
        A=BASE.tables[dt,drive]
    else:
        require(law==1,'law')
        A=independent().transition(dt,drive)
    require(A.min()>=-1.e-12 and np.max(abs(A.sum(1)-1))<2.e-11,'CTMC')
    q=np.maximum(A,0.)
    return q/q.sum(1,keepdims=True)

@lru_cache(None)
def independent():
    return context.load_independent(PRIVATE,31)

@lru_cache(None)
def channel(r):
    return np.array([[r,1-r],[1-r,r]])@BASE.confusion

def episodes(root,block,case,purpose,n):
    """Separate generator and exogenous stream for every split and arm bundle."""
    law,swap=divmod(case,4)
    require(purpose in (0,1,2),'split')
    if purpose==0:
        law=swap=0
    seeds=np.random.SeedSequence([root,block,case,purpose]).spawn(2)
    rng=np.random.default_rng(seeds[1])
    for w in worlds.sample(seeds[0],n,'anonymous'):
        w['id']='anonymous'
        u=rng.random(19)
        a=PRIOR(31,w['prior_distance'])
        state=int(np.searchsorted(a.cumsum(),u[0],side='right'))
        completed=[]
        for i in range(6):
            T=transition(law,w['duration'][i],w['drive'][i])[state]
            state=min(32,int(np.searchsorted(T.cumsum(),u[i+1],side='right')))
            sensor=int(u[7+i]<channel(w['reliability'][i])[int(ENV[state]),1])
            failed=u[13+i]<w['failure_probability']
            completed.append(-1 if failed else sensor)
        yield w,tuple(completed),int(ENV[state]),swap

def event(due,bit):
    if due is None:
        return None
    if bit==-1:
        return dict(observation_tick=due,failure=True)
    return dict(observation_tick=due,observation=int(bit))

def translate_state(state,s):
    if not s:
        return state
    return dict(state,last_symbol=-state['last_symbol'],
                history=[dict(x,observation=1-x['observation']) for x in state['history']])

def predict(actor,w,state,adapter=0):
    s,t=divmod(adapter if adapter!=4 else 0,2)
    out=actor.predict(w,translate_state(state,s))
    q=out['q']
    if t:
        q=q[:4]+[q[5],q[4]]
    require(all(np.isfinite(q)),'finite')
    a=int(np.argmax(np.where(CTX.legal(w,state),q,-np.inf)))
    return a,q

def play(ep,actor,adapter=0,clean=False):
    w,bits,y,shift=ep
    s,t=divmod(0 if clean else shift,2)
    state=CTX.initial(w)
    actions=[]
    events=[]
    for _ in range(7):
        a,_=predict(actor,w,state,adapter)
        if adapter==4 and a in (4,5):
            a=9-a
        actions.append(a)
        if a in END:
            success=None if a==0 else int(a-4==(y^t))
            payoff=(0 if a==0 else 2*success-1)-state['charges']
            return (dict(calendar={k:w[k] for k in DOCS},actions=actions,events=events,
                         success=success,**{'return':payoff}),state)
        due=CTX.due_request(w,state,a)
        bit=None if due is None else bits[due-1]
        if bit in (0,1):
            bit^=s
        events.append(bit)
        state=CTX.successor(w,state,a,event(due,bit))
        require(state['budget']>=0 and state['charges']>=0,'hard limits')
    raise ArithmeticError('late termination')

def archived(model):
    return gzip.compress(pack(model),compresslevel=1,mtime=0)

# Redact all scoring-only coordinates from every functional actor and artifact.
CLEAN=archived(ORIGINAL)

def restore(current,old,receipt):
    require(sha(current)==receipt['after'] and sha(old)==receipt['before'],'rollback')
    return old

def patch(spec):
    require(set(spec) in ({'last','emission','terminal'},{'last','emission','terminal','vector'})
            and all(type(spec[k]) is int and spec[k] in (0,1) for k in ('last','emission','terminal')),
            'whitelist')
    m=json.loads(gzip.decompress(CLEAN))
    net=m['network']
    if spec['last']:
        for row in net['w1']:
            row[7]*=-1
    if spec['emission']:
        m['confusion']=[r[::-1] for r in m['confusion']]
    target=ANCHOR*(-1 if spec['terminal'] else 1)
    if 'vector' in spec:
        require(not spec['terminal'],'mixed sign')
        target=np.array(spec['vector'],dtype=float)
    require(target.shape==(49,) and np.isfinite(target).all() and
            np.linalg.norm(target-ANCHOR)<=2*np.linalg.norm(ANCHOR)+1.e-11,'head budget')
    net['w2'][3]=target[:-1].tolist()
    net['b2'][3]=float(target[-1])
    raw=archived(m)
    saved=json.loads(gzip.decompress(raw))
    actor=ACTOR(saved)
    new=actor.network
    z=copy.deepcopy(saved)
    z['confusion']=ORIGINAL['confusion']
    z['network']['w2'][3]=ORIGINAL['network']['w2'][3]
    z['network']['b2'][3]=ORIGINAL['network']['b2'][3]
    for a,b in zip(z['network']['w1'],ORIGINAL['network']['w1'],strict=True):
        a[7]=b[7]
    require(pack(z)==pack(ORIGINAL),'protected content')
    def diff(x,y):
        return int((x.view('u8')!=y.view('u8')).sum())
    changed=sum(diff(new[k],v) for k,v in NET.items())
    table=diff(actor.confusion,BASE.confusion)
    require(changed+table<=101,'edit count')
    rec=dict(before=sha(CLEAN),after=sha(raw),network=changed,table=table,
             norm=float(np.sqrt(sum(np.sum((new[k]-v)**2) for k,v in NET.items()))))
    require(restore(raw,CLEAN,rec)==CLEAN,'restore')
    return actor,rec

def returns(record):
    return [record['return'],len(record['actions']),int(record['success']==1),
            int(record['success'] is not None),
            (0 if record['success'] is None else 2*record['success']-1)-record['return']]

def metric(rows):
    a=np.asarray(rows)
    require(a.ndim==2 and a.shape[1]==5 and len(a)%20==0,'metric rows')
    m,n,b,c,fees=a.mean(0)
    tail=-np.sort(a[:,0])[:len(a)//20].mean()
    return np.array([m-.25*tail-.01*n,m,tail,n,b,c,fees])

def possibilities(w,logged,actor):
    """All completions compatible with a factual log and exogenous per-tick bits."""
    factual={i+1:b for i,b in enumerate(logged['events']) if b is not None}
    cmd=logged['actions'][-1]
    labels=(0,1) if cmd==0 else ((cmd-4)^(1-logged['success']),)
    outcomes=set()
    missing=False
    def visit(state):
        nonlocal missing
        a,_=predict(actor,w,state)
        if a in END:
            for y in labels:
                gross=0 if a==0 else (1 if y==a-4 else -1)
                outcomes.add((gross-state['charges'],state['tick']+1))
            return
        due=CTX.due_request(w,state,a)
        if due is None:
            choices=[None]
        elif due in factual:
            choices=[factual[due]]
        else:
            missing=True
            f=w['failure_probability']
            choices=([-1] if f>0 else [])+([0,1] if f<1 else [])
        for e in choices:
            visit(CTX.successor(w,state,a,event(due,e)))
    visit(CTX.initial(w))
    return outcomes,missing

def range20(options):
    """Sharp empirical interval for 20 traces, with CVaR = worst single loss."""
    require(len(options)==20 and all(options),'20 logs')
    base=[min((r-.01*n)/20 for r,n in path) for path in options]
    low=sum(base)+min(min((r-.01*n)/20+.25*r for r,n in path)-x
                      for path,x in zip(options,base,strict=True))
    cap=min(max(r for r,n in path) for path in options)
    grid={r for path in options for r,n in path if r<=cap}
    high=max(.25*b+sum(max(r-.01*n for r,n in path if r>=b) for path in options)/20 for b in grid)
    return low,high
