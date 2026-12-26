"""Evaluate single-coordinate recovery under three distinct information sets."""
import os,sys,hashlib,json,time,importlib
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[name]='1'
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'neuron_evidence'))
from guard import BASE,CTX,children,worlds,TERMINAL,context,np
KEYS=('w1','b1','w2','b2')
CLASSES=KEYS+('clean','double')
METHODS=('keep','shrink','tangent','solver_a','solver_b','solver_c','oracle')
SEED=34290517

def net(p,x):
    return np.tanh(x@p['w1'].T+p['b1'])@p['w2'].T+p['b2']

def action(z,legal):
    b=np.tanh(z[...,3]/2)
    v=np.stack((np.zeros_like(b),z[...,0],z[...,1],z[...,2],-b,b),axis=-1)
    return np.argmax(np.where(legal,v,-np.inf),axis=-1)

def permuted(rng):
    n=BASE.network
    idx=rng.permutation(48)
    s=rng.choice([-1.,1.],48)
    return {'w1':n['w1'][idx]*s[:,None],'b1':n['b1'][idx]*s,
         'w2':n['w2'][:,idx]*s[None,:],'b2':n['b2'].copy()}

def inject(rng,p,kind):
    q={k:v.copy() for k,v in p.items()}
    loc=[]
    for k in ([] if kind=='clean' else (rng.choice(KEYS,2,replace=False) if kind=='double' else [kind])):
        i=tuple(int(rng.integers(a)) for a in p[k].shape)
        delta=rng.choice([-1,1])*rng.integers(41944,125830)/(1<<20)
        assert .04<=abs(delta)<=.12
        q[k][i]+=delta
        loc.append((str(k),i))
    return q,loc

def row(public,state):
    m,b,f=BASE.represent(public,state)
    x=np.r_[f,m,b]
    legal=np.array(CTX.legal(public,state))
    a=int(action(net(BASE.network,x),legal))
    known=int(np.argmax(np.where(legal,BASE.predict(public,state)['q'],-np.inf)))
    assert a==known
    return x,legal,a

def rollout(public,rng):
    state=CTX.initial(public)
    path=[]
    while True:
        sample=row(public,state)
        path.append(sample)
        if sample[2] in TERMINAL:
            return path
        nxt=children(public,state,sample[2])
        state=nxt[int(rng.integers(len(nxt)))]
def data(seed):
    # 16 roots and 16 nonroots from distinct worlds if available.
    # Every non-root is reached on a legal teacher branch, sampled without using a label law.
    rng=np.random.default_rng(seed+351)
    ps=worlds.sample(seed,384,'causal')
    tr=[row(p,CTX.initial(p)) for p in ps[:16]]
    roots=[row(p,CTX.initial(p)) for p in ps[16:144]]
    intermediate=[]
    for p in ps[144:]:
        path=rollout(p,rng)
        if len(path)>1:
            intermediate.append(path[int(rng.integers(1,len(path)))])
        if len(intermediate)==80:
            break
    assert len(intermediate)>=32
    tr+=intermediate[:16]
    convert=lambda rows:tuple(np.array(t) for t in zip(*rows))
    return convert(tr),convert(roots),convert(intermediate[16:]),ps[16:24]

def plan(q,p):
    def visit(s):
        a=int(action(net(q,row(p,s)[0]),np.asarray(CTX.legal(p,s))))
        if a in TERMINAL:
            return (a,)
        return (a,tuple(visit(t) for t in children(p,s,a)))
    return visit(CTX.initial(p))

def shrink(q):
    k=max(KEYS,key=lambda k:abs(q[k]).max())
    i=np.unravel_index(abs(q[k]).argmax(),q[k].shape)
    return k,i,float(q[k][i]-np.sign(q[k][i])*.08)

def tangent(q,x,r):
    # Best unconstrained one-coordinate linearized fit, clipped to the declared maximum.
    h=np.tanh(x@q['w1'].T+q['b1'])
    e=r-net(q,x)
    if np.max(abs(e))<1.e-12:
        return
    def best(a,b,c,d):
        nums=a.T@b
        denom=np.outer((a*a).sum(0),d)
        delta=np.clip(nums/np.maximum(denom,1e-30),-.12,.12)
        gain=2*delta*nums-delta**2*denom
        i,j=np.unravel_index(np.argmax(gain),gain.shape)
        k=c[1] if i==a.shape[1]-1 else c[0]
        ix=(j,) if k.startswith('b') else (j,i)
        return float(gain[i,j]),(k,ix,float(q[k][ix]+delta[i,j]))
    out=best(np.c_[h,np.ones(len(h))],e,('w2','b2'),np.ones(4))
    deriv=1-h*h
    b=(e@q['w2'])*deriv
    a=np.c_[x,np.ones(len(x))]
    nums=a.T@b
    denom=(a*a).T@(deriv**2)*(q['w2']**2).sum(0)
    delta=np.clip(nums/np.maximum(denom,1.e-30),-.12,.12)
    gain=2*delta*nums-delta**2*denom
    i,j=np.unravel_index(np.argmax(gain),gain.shape)
    if gain[i,j]<=out[0]:
        return out[1]
    k,ix=('b1',(j,)) if i==85 else ('w1',(j,i))
    return k,ix,float(q[k][ix]+delta[i,j])

def apply(q,proposal):
    p={k:v.copy() for k,v in q.items()}
    if proposal is None:
        return p,None
    key,idx,new=proposal
    assert key in KEYS and isinstance(idx,tuple) and len(idx)==q[key].ndim
    assert all(isinstance(i,(np.integer,int)) and 0<=i<d for i,d in zip(idx,q[key].shape))
    assert np.isfinite(float(new))
    p[key][idx]=new
    return p,(key,idx)

def case(i,kind):
    seed=SEED+100003*(i*len(CLASSES)+CLASSES.index(kind)+1)
    rng=np.random.default_rng(seed)
    p=permuted(rng)
    q,faults=inject(rng,p,kind)
    (x,legal,actions),roots,rest,examples=data(seed+57)
    target=net(p,x)
    assert np.allclose(target,net(BASE.network,x),atol=1.e-12,rtol=0)
    assert np.array_equal(action(target,legal),actions)
    silent=np.max(abs(target-net(q,x)))<1.e-12
    unchanged=np.array_equal(action(net(q,x),legal),actions)
    truth=[plan(p,ex) for ex in examples] if i<8 else []
    rows={}
    for name in METHODS:
        obs=({k:v.copy() for k,v in q.items()},)
        if name=='solver_b':
            obs+=(x.copy(),legal.copy(),actions.copy())
        elif name in ('solver_c','tangent'):
            obs+=(x.copy(),target.copy())
        if name.startswith('solver'):
            fn=importlib.import_module(name).solve
        else:
            fn={'keep':lambda a:None,'oracle':lambda a:None,'tangent':tangent,'shrink':shrink}[name]
        start=time.process_time_ns()
        proposal=fn(*obs)
        cost=(time.process_time_ns()-start)/1.e6
        assert all(np.array_equal(q[k],obs[0][k]) for k in KEYS)
        t,key=apply(q,proposal)
        if name=='oracle':
            t={k:v.copy() for k,v in p.items()}
        residual=max(np.max(abs(p[k]-t[k])) for k in KEYS)
        row=dict(cpu_ms=cost,writes=int(key is not None),correct_location=int(key is not None and key in faults),
            exact=int(residual<=1.e-9),max_weight_error=float(residual),wrong_location=int(key is not None and key not in faults),
            training_fit=int(np.max(abs(net(t,x)-target))<1.e-9),
            training_action_fit=int(np.array_equal(action(net(t,x),legal),actions)),
            single_recovered=int(len(faults)==1 and residual<=1.e-9))
        if name=='oracle':
            row.update(writes=len(faults),correct_location=len(faults))
        for tag,(h,mask,y) in [('root',roots),('later',rest)]:
            raw=net(t,h)
            raw_target=net(p,h)
            assert np.array_equal(action(raw_target,mask),y)
            row[tag+'_mse']=float(np.mean((raw-raw_target)**2))
            row[tag+'_miss']=int(np.sum(action(raw,mask)!=y))
            row[tag+'_n']=len(y)
        row['plans']=len(truth)
        row['plans_changed']=sum(plan(t,ex)!=tr for ex,tr in zip(examples,truth))
        rows[name]=row
    for row in rows.values():
        row['mse_harm']=int(row['root_mse']+row['later_mse']>rows['keep']['root_mse']+rows['keep']['later_mse']+1.e-18)
    return dict(kind=kind,silent=bool(silent),unchanged=bool(unchanged),methods=rows)

def aggregate(rows):
    out={}
    for klass in (*CLASSES,'single','all'):
        group=[r for r in rows if (r['kind'] in KEYS if klass=='single' else r['kind']==klass or klass=='all')]
        g=dict(n=len(group),silent=sum(r['silent'] for r in group),
            unchanged_actions=sum(r['unchanged'] for r in group),methods={})
        for method in METHODS:
            values=[r['methods'][method] for r in group]
            m={k:sum(x[k] for x in values) for k in values[0]}
            for name in ('root_mse','later_mse','max_weight_error'):
                m[name]/=len(group)
            m['max_cpu_ms']=max(v['cpu_ms'] for v in values)
            g['methods'][method]=m
        out[klass]=g
    return out

def execute(pair):
    return case(*pair)

def run():
    from concurrent.futures import ProcessPoolExecutor
    if not __debug__:
        raise RuntimeError('Keep assertions enabled')
    files=['solver_a.py','solver_b.py','solver_c.py','PROTOCOL.md','study.py']
    pins={k:hashlib.sha256((HERE/k).read_bytes()).hexdigest() for k in files}
    cases=[(i,k) for i in range(16) for k in CLASSES]
    import multiprocessing as mp
    with ProcessPoolExecutor(max_workers=3,mp_context=mp.get_context('fork')) as pool:
        results=list(pool.map(execute,cases))
    print(json.dumps(dict(digests=pins,base_seed=SEED,results=aggregate(results)),indent=2))
if __name__=='__main__':
    run()
