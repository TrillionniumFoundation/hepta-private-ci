"""Five-query extension with in-memory archive replay, plus four-query twins."""
from study import *
from controls import reread,same,deviation
from five_agent import Five,U,R,BITS
GRID=1<<BITS
SEED=178829301


def observed(policy,exam):
    rec=[]
    for p,s in exam:
        raw=np.array(policy.predict(p,s)['q'])
        mask=CTX.legal(p,s)
        rec.append(np.sort(raw[mask]))
        if s['tick']==6:
            command=int(np.argmax(np.where(mask,raw,-np.inf)))-4
            assert command in (0,1)
    return [np.rint(q*GRID).astype(np.int64)for q in rec[:3]],command,\
           np.rint(np.array([sum(q)for q in rec[3:]])*GRID).astype(np.int64)


def shift(cfg,dr=0.,dp=0.):
    net=deepcopy(cfg['network'])
    net['b2'][1]+=float(dr)
    net['b2'][2]+=float(dp)
    return encode(dict(cfg,network=net))


def twin(cfg,truth,Q,solver,B):
    # Pick a normal route with no bridge and simulate U for both READ and REPAIR.
    base=truth['route']
    v=base[[0,2,1,3]]
    a=observed_cfg(cfg,truth,(0,0),base,truth['sign'])
    b=observed_cfg(cfg,truth,(0,0),v,truth['sign'])
    raw=lambda j:np.asarray(actor(a).predict(*Q[j])['q'])
    delta=[float(raw(j)[2]-raw(j)[3])for j in (3,1)]
    blobs=[shift(a,dp=delta[0]),shift(b,dr=delta[1])]
    records=[observed(reread(blob),Q)for blob in blobs]
    x,y=records
    assert all(np.array_equal(i,j)for i,j in zip(x[0],y[0],strict=True))
    assert x[1]==y[1]and x[2][0]==y[2][0]and x[2][1]!=y[2][1]
    # Even preserving the full unordered fourth record is insufficient.
    p,s=Q[3]
    more=[np.rint(GRID*np.sort(np.asarray(reread(t).predict(p,s)['q'])[CTX.legal(p,s)]))
       for t in blobs]
    assert np.array_equal(*more)
    for args,route,kind in zip(records,[base,v],['repair','read'],strict=True):
        ans,cause,_,_=solver.diagnose(*args)
        assert same(ans,((0,0),route,truth['sign']))and cause==kind
    return dict(first_four=True,fifth_codes=[int(m[2][-1])for m in records],offsets=delta,
           archives=[sha256(t).hexdigest()for t in blobs],
           held=deviation(*[predictions(reread(t),B)for t in blobs]))


def replay(cfg,truth,t,q,solver,rng):
    checked={'read':0,'repair':0,'unresolved':0}
    refused=near=0
    widest=0
    for i in range(24):
        pair=tuple(sorted(map(int,rng.choice(85,2,replace=False))))if i%4 else (0,0)
        route=rng.permutation(4)
        sign=int(rng.choice([-1,1]))
        current=observed_cfg(cfg,truth,pair,route,sign)
        size=float(rng.uniform(.01,2.)*rng.choice([-1,1]))
        a,b=((size,0.),(0.,size),(0.,0.))[i%3]
        rec=observed(reread(shift(current,a,b)),q)
        solution,cause,u,v=solver.diagnose(*rec)
        assert same(solution,(pair,route,sign))
        assert cause==('read'if a else 'repair'if b else 'unresolved')
        assert u[0]<=a*U<=u[1]and v[0]<=b*U<=v[1]
        widest=max(widest,u[1]-u[0],v[1]-v[0])
        checked[cause]+=1
        net=alg.rewire(t,solver.slots,solution[1],solution[2],solution[0])
        assert encode(dict(cfg,network=net))==encode(current)
        if i%3==2:
            try:solver.diagnose(*observed(reread(shift(current,.25,-.5)),q))
            except alg.Refuse:refused+=1
            if i==2:
                tiny=shift(current,2.**-45)
                assert tiny!=encode(current)
                other=observed(reread(tiny),q)
                assert all(np.array_equal(x,y)for x,y in zip(other[0],rec[0],strict=True))
                assert rec[1]==other[1] and np.array_equal(rec[2],other[2])
                assert solver.diagnose(*other)[1]=='unresolved'
                near+=1
    assert refused==8 and near==1
    return dict(counts=checked,double_refusals=refused,tiny_hidden=near,max_width=widest/U)


def run_extension():
    assert json.loads((HERE/'seal.json').read_bytes())==manifest()
    Q=probes()[0]
    p=Q[-1][0]
    Q+=[(p,state(p,a,None))for a in ([2],[2,1])]
    B=held()
    report={}
    with tempfile.TemporaryDirectory(dir=HERE)as d:
        exe=integer.build(d)
        for key in NAMES:
            index=NAMES.index(key)
            cfg,pin=load(key)
            t,g,T,s=anonymize(cfg,index)
            # The observable bus precedes both the crossing and the post-read offset.
            x=np.stack([bus_values(p,u,actor(cfg))for p,u in Q])[:,s['bus']]
            solver=Five(exe,t,g,T,np.asarray(cfg['confusion']),Q,np.rint(512*x[:3]).astype(np.int64))
            # Test the two unmeasured buses only on the evaluator side.
            expected=np.stack([alg.features(p,u,alg.canonical(T,np.argsort(s['axis'])),
                  np.asarray(cfg['confusion']))for p,u in Q[3:]])[:,s['bus']]
            assert np.array_equal(x[3:],expected)
            proof=solver.certificate()
            witnessed=twin(cfg,s,Q,solver,B)
            actual=replay(cfg,s,t,Q,solver,np.random.default_rng(SEED+index))
            report[key]=dict(source=pin,proof=proof,twin=witnessed,actual=actual)
    return dict(seed=SEED,results=report,
     files={s:digest(s)for s in ('five.py','five_agent.py','FIVE.md','seal.json')})

if __name__=='__main__':print(json.dumps(run_extension(),indent=2,sort_keys=True,allow_nan=False))
