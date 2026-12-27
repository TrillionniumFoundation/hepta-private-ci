"""Post hoc, same actuator and radius. Repeated secant substitution and nonlinear SQP."""
from reduced import (F,HERE,json,digest,tag,serial,check,BASE,CTX,np,plan,
                     exposures,MODEL,Counter,sys)
from task import inputs,present,codec
from writer import supported
from native import (solve,reload_actor,certify,RADIUS,MARGIN,encoded,CLEAN,sha256)
from scipy.optimize import minimize
from misses import panels
from collections import namedtuple

W=BASE.network
O=np.column_stack((W['w2'],W['b2']))
H=np.column_stack((W['w1'],W['b1']))
Case=namedtuple('Case','features pre hidden logits index competition')


def features(p,t):
    states,acts,labels=check(p,t)
    acts.update({k:4+int(q) for k,q in labels.items()})
    X=[]
    ids=[]
    weights=[]
    for path,s in states.items():
        if not supported(p,path):
            continue
        mask=CTX.legal(p,s)
        a=acts[path]
        assert mask[a] and a
        mass,bank,pub=BASE.represent(p,s)
        i=len(X)
        X.append(np.r_[pub,mass,bank,1.])
        tag=np.array([[0.,0,0,0],[1,0,0,0],[0,1,0,0],[0,0,1,0],
                      [0,0,0,-1],[0,0,0,1]])
        for j in range(6):
            if j==a or not mask[j]:
                continue
            # With both submits represented by ±g, their comparison against
            # STOP also implies the gap against the opposite submit.
            if a>=4 and j>=4:
                continue
            if a<=3 and j==0:
                continue
            ids.append(i)
            weights.append(tag[a]-tag[j])
    X=np.stack(X)
    pre=X@H.T
    hidden=np.column_stack((np.tanh(pre),np.ones(len(X))))
    return Case(X,pre,hidden,hidden@O.T,np.asarray(ids),np.stack(weights))


def forward(c,x):
    A=O+x[:196].reshape(4,49)
    if len(x)>196:
        pre=c.pre+c.features@x[196:].reshape(48,86).T
        h=np.column_stack((np.tanh(pre),np.ones(len(pre))))
    else:
        pre=c.pre
        h=c.hidden
    z=h@A.T
    y=z.copy()
    y[:,3]=np.tanh(z[:,3]/2)
    gap=(c.competition*y[c.index]).sum(axis=1)
    return gap,z,h,pre,A


def equations(c,x):
    gap,z,h,pre,A=forward(c,x)
    # secant through the origin; a removable 0/0 at the origin
    v=z[:,3]
    scale=np.divide(np.tanh(v/2),v,out=np.full_like(v,.5),where=v!=0)
    coef=c.competition.copy()
    coef[:,3]*=scale[c.index]
    b=MARGIN-(coef*c.logits[c.index]).sum(axis=1)
    R=(coef[:,:,None]*h[c.index,None,:]).reshape(len(b),196)
    if len(x)>196:
        # Replace a zero chord by a symmetric interval of width 1/2.
        s=pre-c.pre
        alt=2*(np.tanh(c.pre+.25)-np.tanh(c.pre-.25))
        ratio=np.divide(h[:,:48]-c.hidden[:,:48],s,out=alt,where=abs(s)>1.e-12)
        early=(coef@O[:,:48])*ratio[c.index]
        left=(early[:,:,None]*c.features[c.index,None,:]).reshape(len(b),-1)
        R=np.column_stack((R,left))
    assert np.max(abs(R@x-b-(gap-MARGIN)))<1.e-10
    r=np.linalg.norm(R,axis=1)
    return R/r[:,None],b/r


def exposed(p,t,x):
    if len(x)==196:
        d=x.reshape(4,49)
        actor,_=reload_actor(d)
    else:
        actor,_=joint_read(x)
    actual=present(p,actor)
    if exposures(p,actual)!=exposures(p,t):
        return None
    if len(x)==196:
        ok,meta=certify(p,actual,d)
        return meta if ok else None
    return joint_check(p,actual,x)


def trial(p,t,x):
    norm=float(np.linalg.norm(x))
    if not np.isfinite(norm):
        return
    cap=float(RADIUS)*(1-2**-33)
    limited=x if norm<=cap else x*(cap/norm)
    proof=exposed(p,t,limited)
    if proof:
        return limited,proof


def secants(p,t,c,n=196,active=None):
    x=np.zeros(n)
    for it in range(16):
        A,b=equations(c,x)
        if active is not None:
            z=np.zeros(n)
            z[active],_=solve(A[:,active],b,'direct')
        else:
            z,_=solve(A,b,'direct')
        result=trial(p,t,z)
        if result:
            v,proof=result
            return v,dict(steps=it+1,**proof)
        if np.max(abs(x-z))<1e-10:
            break
        x=z
    return None,dict(steps=it+1,uncut=float(np.linalg.norm(z)))


def jac(c,x):
    g,z,h,pre,A=forward(c,x)
    coef=c.competition.copy()
    coef[:,3]*=(1.-np.tanh(z[c.index,3]/2)**2)*.5
    return (coef[:,:,None]*h[c.index,None,:]).reshape(len(coef),196)


def sqp(p,t,c):
    d=196
    # The outputs only depend on the span of the state vectors.
    q=np.linalg.qr(c.hidden.T,mode='reduced')[0]
    U=np.kron(np.eye(4),q)
    opt=minimize(lambda x:(.5*x@x,x),np.zeros(U.shape[1]),jac=True,method='SLSQP',
                 constraints=dict(type='ineq',
                     fun=lambda v:forward(c,U@v)[0]-MARGIN,
                     jac=lambda v:jac(c,U@v)@U),
                 options=dict(ftol=1.e-11,maxiter=512))
    x=U@opt.x
    assert opt.nfev<=2048
    result=trial(p,t,x)
    record=dict(calls=int(opt.nfev),steps=int(opt.nit),status=int(opt.status),
                uncut=float(np.linalg.norm(x)))
    if result:
        return result[0],dict(**record,**result[1])
    return None,record


def jobs():
    source=json.loads((HERE/'misses.json').read_bytes())
    assert all(digest(HERE/f)==h for f,h in source['pins'].items())
    all_panels=panels()
    for name,report in source['results'].items():
        for j,rec in sorted(report['failed'].items(),key=lambda r:int(r[0])):
            p=all_panels[name][int(j)]
            target=plan(p)[0]['reduced']
            assert tag(serial(target))==rec['goal']
            t=target[0][1]
            yield name,int(j),rec,p,t,features(p,t)


def joint_read(x):
    if x.shape!=(4324,) or not np.isfinite(x).all():
        raise ValueError('invalid candidate')
    net={}
    for block,pre,delta in ((2,O,x[:196].reshape(4,49)),(1,H,x[196:].reshape(48,86))):
        new=pre.copy()
        new[delta!=0]+=delta[delta!=0]
        net[f'w{block}']=new[:,:-1].tolist()
        net[f'b{block}']=new[:,-1].tolist()
    assert sorted(W)==sorted(net)
    raw=encoded(dict(MODEL,network=net))
    artifact=codec.decode(raw)
    assert 'nominal_raw' not in artifact
    assert encoded(dict(artifact,network=MODEL['network']))==CLEAN
    actor=CTX.deploy['NumpyPolicy'](artifact)
    assert all(actor.network[k].tobytes()==np.asarray(net[k]).tobytes() for k in W)
    cost=F()
    edited=0
    for k in W:
        a,b=W[k],actor.network[k]
        for v,z in zip(a.flat,b.flat,strict=True):
            if v!=z:
                cost+=(F(v)-F(z))**2
                edited+=1
    if cost>RADIUS**2:
        raise ValueError('joint radius')
    return actor,dict(l2=float(np.sqrt(float(cost))),archive=sha256(raw).hexdigest(),
                      cost=str(cost),words=edited,restored=True)


def joint_check(p,actual,x):
    actor,receipt=joint_read(x)
    if present(p,actor)!=actual:
        return
    states,actions,labels=check(p,actual)
    actions.update({path:4+int(q) for path,q in labels.items()})
    gaps=[]
    for key,s in states.items():
        q=actor.predict(p,s)['q']
        winner=actions[key]
        gaps.append(q[winner]-max(z for j,z in enumerate(q) if CTX.legal(p,s)[j] and j!=winner))
    if min(gaps)>=MARGIN/8:
        return dict(**receipt,nodes=len(states),gap=float(min(gaps)))


def subset(cols):
    return np.r_[np.arange(196),196+np.arange(48*86).reshape(48,86)[:,cols].ravel()]


def joint_sqp(p,t,c,cols=(8,)):
    ids=subset(list(cols))
    def delta(x):
        z=np.zeros(4324)
        z[ids]=x
        return z
    def derivative(x):
        gap,z,h,pre,A=forward(c,delta(x))
        coef=c.competition.copy()
        coef[:,3]*=(1-np.tanh(z[c.index,3]/2)**2)/2
        early=(coef@A[:,:48])*(1-h[c.index,:48]**2)
        W2=(coef[:,:,None]*h[c.index,None,:]).reshape(len(coef),196)
        W1=(early[:,:,None]*c.features[c.index][:,None,list(cols)]).reshape(len(coef),-1)
        return np.column_stack((W2,W1))
    opt=minimize(lambda x:(.5*x@x,x),np.zeros(len(ids)),jac=True,method='SLSQP',
                 constraints=dict(type='ineq',jac=derivative,
                     fun=lambda z:forward(c,delta(z))[0]-MARGIN),
                 options=dict(ftol=1.e-11,maxiter=256))
    assert opt.nfev<=2048
    x=delta(opt.x)
    record=dict(status=int(opt.status),steps=int(opt.nit),calls=int(opt.nfev),
                uncut=float(np.linalg.norm(x)))
    result=trial(p,t,x)
    if result:
        return result[0],dict(**record,**result[1])
    return None,record


def penalty(c,x,rho):
    gap,z,h,pre,A=forward(c,x)
    r=np.minimum(0.,gap-MARGIN)
    d=np.zeros_like(z)
    np.add.at(d,c.index,r[:,None]*c.competition)
    d[:,3]*=(1-np.tanh(z[:,3]/2)**2)/2
    dn=(d@A[:,:48])*(1-h[:,:48]**2)
    grad=np.r_[(d.T@h).ravel(),(dn.T@c.features).ravel()]+rho*x
    return .5*(r@r+rho*(x@x)),grad


def bp(p,t,c):
    x=np.zeros(4324)
    n=0
    outcomes=[]
    for rho in (2**-8,2**-16,2**-24,2**-32):
        calls=0
        def objective(d):
            nonlocal calls
            calls+=1
            if calls>512:
                raise RuntimeError('budget')
            return penalty(c,d,rho)
        result=minimize(objective,x,jac=True,method='L-BFGS-B',
                        options=dict(maxiter=470,maxfun=470,maxcor=32,maxls=32,
                                     ftol=2**-52,gtol=1.e-12))
        n+=calls
        outcomes.append(dict(status=int(result.status),calls=calls))
        x=result.x
    record=dict(steps=outcomes,calls=n,uncut=float(np.linalg.norm(x)))
    result=trial(p,t,x)
    if result:
        return result[0],dict(**record,**result[1])
    return None,record


def classify_misses():
    groups={}
    for name,i,rec,p,t,c in jobs():
        data=dict(index=i,is_new=rec['is_new'])
        for method,algorithm in [('direct',secants),('sqp',sqp)]:
            v,note=algorithm(p,t,c)
            data[method]=dict(passed=v is not None,**note)
        if not data['direct']['passed'] or not data['sqp']['passed']:
            for key,operation in [('all',lambda:secants(p,t,c,4324)),('bp',lambda:bp(p,t,c)),
                                 ('joint_sqp',lambda:joint_sqp(p,t,c))]:
                v,r=operation()
                data[key]=dict(passed=v is not None,**r)
            variants={'clock':[0],'last_symbol':[7],'last_reliability':[8],
                      'fee':[3],'bias':[85],'mass':list(range(43,76)),
                      'bank':list(range(76,85)),'public_minus_fee':[j for j in range(43) if j!=3]}
            for key,cols in variants.items():
                v,r=secants(p,t,c,4324,subset(cols))
                data[key]=dict(passed=v is not None,**r)
        groups.setdefault(name,[]).append(data)
    return dict(results=groups,pins={f:digest(HERE/f) for f in ('misses.json','rescue.py')})


if __name__=='__main__':
    print(json.dumps(classify_misses(),sort_keys=True,indent=2,allow_nan=False))
