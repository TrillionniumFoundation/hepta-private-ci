"""Independent simulator-side logging, archive mutations and reload checks."""
from base import *
from harness import CTX,codec,worlds,actor,load,encode,state,bus_values
from experiment import OWN
from functools import lru_cache

NAMES=['e6','abs_occ','abs_uni','adam','anchor_occ','anchor_uni','r3']
PAIRS=[(3,8),(43,73),(74,75),(77,80),(36,37),(15,19),(7,65)]
DATA=(21097531,910274119,78312217,50419301,78881105)
HOLDOUT=908512319
SCOPE=('healthy','bridge','multi','joint')
OPEN=('two_slopes','hidden','null_fit','null_both')
METHODS=('healthy','damaged','grid','bridge_only','head_only','linear','snapped')
LEVELS=(10,12,16,20)
BUDGET=16


def reload_cfg(cfg):
    blob=encode(cfg)
    src=codec.decode(blob)
    assert encode(src)==blob and 'nominal_raw' not in src
    return src


@lru_cache(maxsize=4)
def probes(seed,count,alias=False):
    # One independent public world per scalar, no teacher-based state selection.
    rng=np.random.default_rng(seed+417)
    draws=iter(worlds.sample(seed,4*count,'trace'))
    plans=[]
    for k in range(4):
        rows=[]
        for i in range(count):
            p=next(draws)
            if alias:p['drive'][1]=p['drive'][0]
            kind=k if k else (i+1)%4
            tick=int(rng.integers(1,6))
            result=i//2%2
            if kind==1:
                if i%3:
                    p['read_delay'][tick-1]=2
                    act=[1]*(tick-1)+[2]
                else:
                    p['read_delay'][5]=2
                    act=[2,1,1,1,1]
            elif kind==2:
                tick=(i*3+1)%5
                if tick and i%3:
                    p['read_delay'][0]=1
                    act=[2]+[1]*(tick-1)
                else:act=[1]*tick
            elif kind==3:
                p['read_delay'][tick-1]=1
                if not p['failure_probability']:p['failure_probability']=.1
                act=[1]*(tick-1)+[2]
                result=None
            else:
                act=[2]+[1]*5
            CTX.validate_public(p)
            s=state(p,act,result)
            assert alg.legal(p,s)==[(),(0,),(0,1),(0,2)][kind]
            rows.append((p,s))
        plans.append(rows)
    return plans


def inputs(cfg,plans):
    # Public physical tensors are checked against the generator contract. No
    # trained neural tensor or pre-damage output enters feature reconstruction.
    T={(row['dt'],row['drive']):np.array(row['matrix'])for row in cfg['core']['tables']}
    g={int(k):np.array(t)for k,t in cfg['core']['generators'].items()}
    assert tuple(range(33)) in alg.orient(g)
    assert alg.repair_cache(T,alg.cache_reference(g))[0] is None
    conf=np.asarray(cfg['confusion'])
    return np.array([[alg.features(p,s,T,conf)for p,s in group]for group in plans])


def measure(cfg,plans,x=None):
    a=actor(cfg)
    answer=[]
    for k,group in enumerate(plans):
        row=[]
        for n,(p,s)in enumerate(group):
            if x is not None:assert np.array_equal(bus_values(p,s,a),x[k,n])
            q=np.asarray(a.predict(p,s)['q'])
            row.append(float(q[5] if not k else q[CTX.legal(p,s)].sum()))
        answer.append(row)
    return np.asarray(answer)


def noisy(x,record,seed,bits,disturb=True):
    rng=np.random.default_rng(seed)
    n=record.shape[-1]
    grid=1<<bits
    y=np.rint(record*grid).astype(np.int64)+rng.integers(-1,2,(4,n))
    if not disturb:return Samples(x,y,bits)
    keep=np.ones((4,n),bool)
    for k in range(4):
        erase,bad=rng.choice(n,2,replace=False)
        keep[k,erase]=False
        y[k,bad]+=int(rng.choice((-1,1)))*(grid//16)
    return Samples(x[keep].reshape(4,n-1,85),y[keep].reshape(4,n-1),bits)


def passes(cfg,plans,gate):
    _,codes,bits=gate
    y=measure(cfg,plans)
    return bool(np.max(abs(y*(1<<bits)-codes))<=1.5+1.e-8)


def make_parent(index):
    cfg,pin=load(NAMES[index])
    rng=np.random.default_rng(DATA[2]+index)
    w,b,v,d=arrays(cfg['network'])
    h=rng.permutation(48)
    s=rng.choice([-1,1],48)
    net=mapping(w[h]*s[:,None],b[h]*s,v[:,h]*s,d)
    return reload_cfg(dict(cfg,network=net)),pin


def perturb(cfg,x,g,index):
    rng=np.random.default_rng(DATA[2]+index)
    rng.permutation(48);rng.choice([-1,1],48)
    def dose():return float(rng.integers(1,9)*rng.choice([-1,1]))/K
    terms=tuple((int(rng.integers(48)),dose(),dose())for _ in range(4))
    none=tuple((0,0.,0.)for _ in range(4))
    expected={}
    for label in SCOPE:
        pair=PAIRS[index] if label in ('joint','bridge') else (0,0)
        change=terms if label in ('joint','multi') else none
        inv=Diagnosis(pair,tuple((j,-m,-b)for j,m,b in change))
        faulty=amend(cfg['network'],Diagnosis(pair,change))
        expected[label]=(dict(cfg,network=faulty),inv)
    w,b,v,d=arrays(cfg['network'])
    j,k=map(int,rng.choice(48,2,replace=False))
    q=v.copy()
    q[1,j]+=.25;q[1,k]-=.25
    hidden=w.copy()
    hidden[j,36]+=.375
    for key,u,z in [('two_slopes',w,q),('hidden',hidden,v)]:
        expected[key]=dict(cfg,network=mapping(u,b,z,d)),None
    # A fixed design-only root directs the null-space counterexample. No
    # terminal reward, diagnostic threshold or held world is used to choose it.
    public=worlds.sample(DATA[4]+index,1,'witness')[0]
    root=bus_values(public,CTX.initial(public),actor(cfg))
    h=lambda rows:np.tanh(rows@w.T+b)
    z=h(root)
    nulls={}
    for name,rows in [('null_fit',x[2]),('null_both',np.vstack((x[2],g[2])))]:
        A=h(rows)
        proj=z-np.linalg.pinv(A)@(A@z)
        shift=.5*proj/np.max(abs(proj))
        assert np.max(abs(A@shift))<1.e-11
        vec=v.copy()
        vec[1]+=shift
        expected[name]=dict(cfg,network=mapping(w,b,vec,d)),None
        nulls[name]=dict(max_calibration_residual=float(np.max(abs(A@shift))),
            root_change=float(z@shift),rank=int(np.linalg.matrix_rank(A)))
    return expected,nulls


def cohort(index):
    cfg,pin=make_parent(index)
    p=probes(DATA[0],12)
    g=probes(DATA[1],4)
    x=inputs(cfg,p)
    z=inputs(cfg,g)
    y=measure(cfg,p,x)
    gt=measure(cfg,g,z)
    originals,nulls=perturb(cfg,x,z,index)
    seed=DATA[3]+index
    return dict(healthy=cfg,checksum=pin,plans=p,gate=g,measurements=y,
       observations={bits:noisy(x,y,seed,bits)for bits in LEVELS},
       validation=noisy(z,gt,seed+913,BUDGET,False),nulls=nulls,variants=originals)
