"""Simulator and public fixture setup only. No secret state is passed to decode."""
from pathlib import Path
from hashlib import sha256
import sys,json,gzip
from copy import deepcopy
from itertools import combinations
import decode as alg
from decode import np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'neuron_evidence'))
from experiment import codec,CTX,E6,MODEL,worlds
sys.path.insert(0,str(ROOT/'transfer_e6'))
from replay import PINS,ARCHIVE


def digest(file):return sha256((HERE/file).read_bytes()).hexdigest()


def load(key):
    if key=='e6':data=E6
    else:
        base,pin=PINS[key]
        data=(ROOT/ARCHIVE/(base+'.json.gz')).read_bytes()
        assert sha256(data).hexdigest()==pin
    cfg=codec.decode(data)
    del cfg['nominal_raw']
    assert cfg['core']==MODEL['core']
    return cfg,sha256(data).hexdigest()


def actor(cfg):return CTX.deploy['NumpyPolicy'](cfg)


def state(p,actions,outcome):
    s=CTX.initial(p)
    for a in actions:
        at=CTX.due_request(p,s,a)
        c=None
        if at is not None:
            assert p['failure_probability']>0 or outcome is not None
            c={'observation_tick':at}
            if outcome is None:c['failure']=True
            else:c['observation']=outcome
        s=CTX.successor(p,s,a,c)
    assert alg.legal(p,s)==tuple(i for i in range(3)if CTX.legal(p,s)[i+1])
    return s


def bus_values(p,s,policy):
    mass,bank,public=policy.represent(p,s)
    return np.r_[public,mass,bank]


def probes():
    codes=np.array([[2,1,1,2,2,1],[1,2,1,2,1,2],[1,1,2,1,2,2]])
    examples=worlds.sample(845173291,3*256,'unlabelled')
    T=actor(MODEL).tables
    for trial in range(256):
        a,b,c=examples[3*trial:3*trial+3]
        for p,code in zip((a,b,c),codes,strict=True):p['read_delay']=code.tolist()
        if c['failure_probability']==0:continue
        query=[(a,state(a,[2],None)),(b,state(b,[2],1)),(c,state(c,[2,1,1,1,1,1],None))]
        X=np.stack([alg.features(p,s,T,np.array(MODEL['confusion']))for p,s in query])
        sep=np.max(np.abs(X[:,:,None]-X[:,None,:]),axis=0)
        np.fill_diagonal(sep,np.inf)
        if sep.min()>2**-19:return query,trial,float(sep.min())
    raise ArithmeticError('no suitable controls')

def anonymize(cfg,index,identity=False):
    rng=np.random.default_rng(94472315+index)
    def perm(n):return np.arange(n)if identity else rng.permutation(n)
    def signs(n):return np.ones(n,dtype=int)if identity else rng.choice([-1,1],n)
    axis=perm(33);slots=perm(85);h=perm(48);s=signs(48);route=perm(4);z=int(signs(1)[0])
    # slots and axis map raw addresses to canonical. route maps canonical to raw.
    t=cfg['network']
    w=np.array(t['w1'])[h][:,slots]*s[:,None]
    b=np.array(t['b1'])[h]*s
    a=np.array(t['w2'])[:,h]*s
    d=np.array(t['b2'])
    a[3]*=z;d[3]*=z
    v=a[np.argsort(route)]
    f=d[np.argsort(route)]
    tensors=[w.T if rng.integers(2) else w,b,v.T if rng.integers(2) else v,f]
    rng.shuffle(tensors)
    def reorder(m):return np.asarray(m)[np.ix_(axis,axis)]
    gen={int(k):reorder(q)for k,q in cfg['core']['generators'].items()}
    tables={(r['dt'],r['drive']):reorder(r['matrix'])for r in cfg['core']['tables']}
    return tuple(tensors),gen,tables,dict(axis=axis,bus=slots,route=route,sign=z,hidden=h,flips=s)


def encode(cfg):
    return gzip.compress(codec.canonical(cfg),mtime=0)


def observed_cfg(cfg,secret,wire,role,sign):
    """Simulator-only actor for a specific physical switch and effective output map."""
    slots=secret['bus'];h=secret['hidden'];flips=secret['flips']
    # Independently transport the canonical coefficients for comparison.
    t=cfg['network']
    w=np.asarray(t['w1'])[h].copy()
    dst=slots[np.array(wire)]
    w[:,dst]=w[:,dst[::-1]]
    b=np.asarray(t['b1'])[h]
    routing=np.argsort(secret['route'])[role]
    signs=np.ones(4)
    signs[3]=secret['sign']
    signs=signs[routing]
    signs[3]*=sign
    a=np.asarray(t['w2'])[routing][:,h]*signs[:,None]
    d=np.asarray(t['b2'])[routing]*signs
    net=dict(w1=(w*flips[:,None]).tolist(),b1=(b*flips).tolist(),
             w2=(a*flips).tolist(),b2=d.tolist())
    return dict(cfg,network=net)


def record(policy,controls,bus_order):
    bus=np.stack([bus_values(p,s,policy)for p,s in controls])[:,bus_order]
    y=[]
    for p,s in controls:
        q=np.array(policy.predict(p,s)['q'])
        legal=CTX.legal(p,s)
        y.extend(sorted(q[legal]))
    final=int(np.argmax(np.where(legal,q,-np.inf)))-4
    assert final in (0,1)
    return bus,np.asarray(y),final


def held():
    seq=worlds.sample(70829141,48,'unlabelled-holdout')
    batch=[]
    for p in seq:
        s=CTX.initial(p)
        batch.append((p,s))
        rng=np.random.default_rng(58391+len(batch))
        for _ in range(6):
            options=[a for a in (2,3) if CTX.legal(p,s)[a]]
            a=options[0] if options and rng.random()<.85 else 1
            t=CTX.due_request(p,s,a)
            c=None
            if t is not None:
                c=dict(observation_tick=t)
                if rng.random()<p['failure_probability']:c['failure']=True
                else:c['observation']=int(rng.integers(2))
            s=CTX.successor(p,s,a,c)
            batch.append((p,s))
    return batch


def predictions(policy,B):
    out=np.array([policy.predict(p,s)['q']for p,s in B])
    legal=np.array([CTX.legal(p,s)for p,s in B])
    return out,np.argmax(np.where(legal,out,-np.inf),axis=1)
