"""Compile the supported action tree. Verify actual branches including off-support."""
from reduced import F,CTX,BASE,FAIL,np,check,exposures,tag,singleton,serial
from task import present,inputs,BASE_WORDS
from native import (solve,RADIUS,MAX,MARGIN,certify,reload_actor,sha256,CLEAN,
                    compile_one)
from ahead import Edit,Schedule
from scipy.optimize import minimize


def supported(p,path):
    return p['failure_probability']!=0 or all(z!=FAIL for a,z in path)


def linear(p,tree,mode='all'):
    states,actions,labels=check(p,tree)
    actions.update({k:4+int(q) for k,q in labels.items()})
    Q=np.eye(4)
    terms=[]
    for key,s in states.items():
        if not supported(p,key):
            continue
        h=inputs(p,s,BASE.predict(p,s))
        mask=CTX.legal(p,s)
        acts=[j for j in (1,2,3) if mask[j]]
        y=actions[key]
        def put(c,t=MARGIN):
            terms.append((np.outer(c,h).ravel(),t))
        if y<=3:
            put(Q[y-1]+Q[3]/2)
            put(Q[y-1]-Q[3]/2)
            for a in acts:
                if a!=y:
                    put(Q[y-1]-Q[a-1])
        else:
            z=Q[3]*(2*y-9)
            put(z,4*MARGIN)
            for a in acts:
                put(3/8*z-Q[a-1])
                put(-Q[a-1],MARGIN-.75)
    active={'all':np.arange(196),'Q':np.arange(147),'B':np.arange(147,196),
            'bias':np.arange(48,196,49)}[mode]
    full,rhs=zip(*terms,strict=True)
    H=np.stack(full)
    A=H[:,active]
    b=np.asarray(rhs)-np.asarray([r@BASE_WORDS.ravel() for r in H])
    lengths=np.linalg.norm(A,axis=1)
    if np.any((lengths==0)&(b>0)):
        return
    keep=lengths>0
    return active,A[keep]/lengths[keep,None],b[keep]/lengths[keep]


def hard_margin(A,b):
    if not len(b) or b.max()<=0:
        return np.zeros(A.shape[1]),dict(trivial=True)
    V=np.linalg.qr(A.T,mode='reduced')[0]
    H=A@V
    calls=0
    def sq(x):
        nonlocal calls
        calls+=1
        if calls>MAX:
            raise RuntimeError('budget')
        return .5*float(x@x),x
    out=minimize(sq,np.zeros(H.shape[1]),jac=True,method='SLSQP',
                 constraints=dict(type='ineq',fun=lambda x:H@x-b,jac=lambda x:H),
                 options=dict(maxiter=MAX,ftol=1.e-11))
    assert calls==out.nfev<=MAX
    return V@out.x,dict(calls=calls,status=int(out.status),steps=int(out.nit))


def compile_target(p,t,method='direct',mode='all'):
    system=linear(p,t,mode)
    if system is None:
        return None,dict(reason='linear screen')
    active,A,b=system
    try:
        z,info=hard_margin(A,b) if method=='hard' else solve(A,b,method)
    except (RuntimeError,np.linalg.LinAlgError):
        return None,dict(reason='solver')
    norm=float(np.linalg.norm(z))
    info['uncut']=norm
    if not np.isfinite(norm):
        return None,dict(**info,reason='nonfinite')
    cap=float(RADIUS)*(1-2**-33)
    d=np.zeros(196)
    d[active]=z*(cap/norm) if norm>cap else z
    d=d.reshape(4,49)
    try:
        actor,meta=reload_actor(d)
    except ValueError:
        return None,dict(**info,reason='reload')
    actual=present(p,actor)
    if exposures(p,t)!=exposures(p,actual):
        return None,dict(**info,reason='supported replay')
    ok,receipt=certify(p,actual,d)
    assert receipt['archive']==meta['archive']
    return (d if ok else None),dict(**info,**receipt,extra=(actual!=t))


def impossible(p,t,mode):
    states,actions,labels=check(p,t)
    if mode=='Q':
        for k,q in labels.items():
            if supported(p,k):
                y=BASE.predict(p,states[k])['q']
                if y[4+int(q)]<y[5-int(q)]:
                    return True
        return False
    assert mode=='B'
    for k,a in actions.items():
        if supported(p,k):
            s=states[k]
            y=BASE.predict(p,s)['q']
            if y[a]<max(v for v,m in zip(y[:4],CTX.legal(p,s)) if m):
                return True
    return False


def emit(p,batches,method='direct'):
    """Try enhanced, previous, identity. One parameter choice, no switching."""
    original=batches['e6'][0][1]
    blank=Edit(np.zeros((4,49),dtype='<f8').tobytes(),sha256(CLEAN).hexdigest())
    known={original:blank}
    reports=[]
    for stage in ('reduced','one','e6'):
        choice=[]
        for w,t in batches[stage]:
            if t not in known:
                d,r=compile_target(p,t,method)
                reports.append(dict(candidate=stage,details=r,passed=d is not None))
                known[t]=None if d is None else Edit(np.asarray(d,dtype='<f8').tobytes(),
                                                      r['archive'])
            if known[t] is not None:
                choice.append((w,known[t]))
        if len(choice)==len(batches[stage]):
            assert sum(w for w,e in choice)==1 and min(w for w,e in choice)>0
            schedule=Schedule(tag(p),tag(serial(batches[stage])),stage,tuple(choice))
            return schedule,reports
    raise AssertionError('raw fallback missing')
