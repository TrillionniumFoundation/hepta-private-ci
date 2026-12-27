"""Write the same readout for an entire task, then reload the original Actor."""
from task import F,BASE,MODEL,CTX,BASE_WORDS,codec,present,inputs,np,check,sha256
from scipy.optimize import nnls,minimize
from scipy.linalg import solve_triangular
import gzip

MARGIN=2**-12
RIDGE=2**-32
RADIUS=F(5,8)
MAX=2048


def matrices(p,tree,mode='all'):
    states,actions,labels=check(p,tree)
    assert all(q in (0,1) for q in labels.values())
    actions.update({k:4+int(q) for k,q in labels.items()})
    basis=np.eye(4)
    rows=[]
    rhs=[]
    for path,s in states.items():
        y=actions[path]
        pred=BASE.predict(p,s)
        h=inputs(p,s,pred)
        mask=CTX.legal(p,s)
        legal=[j-1 for j in (1,2,3) if mask[j]]
        def add(a,minimum=MARGIN):
            r=np.outer(a,h).ravel()
            rows.append(r)
            rhs.append(minimum-r@BASE_WORDS.ravel())
        if y>3:
            z=(2*y-9)*basis[3]
            add(z,4*MARGIN)
            for j in legal:
                add((3/8)*z-basis[j])
                add(-basis[j],MARGIN-.75)
        else:
            q=basis[y-1]
            add(q+.5*basis[3])
            add(q-.5*basis[3])
            for j in legal:
                if j!=y-1:
                    add(q-basis[j])
    ids=np.arange(196)
    if mode=='Q':
        ids=ids[:147]
    elif mode=='B':
        ids=ids[147:]
    elif mode=='bias':
        ids=ids[48::49]
    else:
        assert mode=='all'
    A=np.stack(rows)[:,ids]
    b=np.asarray(rhs)
    lengths=np.linalg.norm(A,axis=1)
    if np.any((lengths==0)&(b>0)):
        return None
    used=lengths>0
    A=A[used]/lengths[used,None]
    b=b[used]/lengths[used]
    if np.any(b>float(RADIUS)):
        return None
    return ids,A,b


def solve(A,b,method):
    """Same regularized dual. Cholesky plus active-set NNLS versus analytical gradients."""
    if len(b)==0 or b.max()<=0:
        return np.zeros(A.shape[1]),dict(trivial=True)
    G=A@A.T
    G[np.diag_indices_from(G)]+=RIDGE
    if method=='direct':
        L=np.linalg.cholesky(G)
        d=solve_triangular(L,b,lower=True)
        y,res=nnls(L.T,d,maxiter=MAX)
        info=dict(trivial=False)
    elif method=='bp':
        # Backpropagate the squared hinge into the active affine readout coordinates.
        x=np.zeros(A.shape[1])
        total=0
        iterations=0
        for rho in (2**-8,2**-16,2**-24,RIDGE):
            calls=0
            def primal(z):
                nonlocal calls
                if calls>=MAX//4:
                    raise RuntimeError('readout gradient budget')
                calls+=1
                v=np.minimum(A@z-b,0.)
                return float((v@v+rho*(z@z))*.5),A.T@v+rho*z
            result=minimize(primal,x,jac=True,method='L-BFGS-B',
                            options=dict(maxiter=MAX//4,maxfun=MAX//4,maxls=48,maxcor=32,
                                         ftol=2**-52,gtol=1e-12))
            assert calls==result.nfev
            total+=calls
            iterations+=int(result.nit)
            x=result.x
        assert total<=MAX
        return x,dict(trivial=False,stages=iterations,calls=total,status=int(result.status),
                      norm=float(np.linalg.norm(x)),surrogate_gap=float(np.min(A@x-b)))
    else:
        assert method=='gradient'
        calls=0
        def objective(y):
            nonlocal calls
            if calls>=MAX:
                raise RuntimeError('gradient budget')
            calls+=1
            v=G@y
            return float(.5*y@v-b@y),v-b
        result=minimize(objective,np.zeros(len(b)),jac=True,method='L-BFGS-B',
                        bounds=[(0,None)]*len(b),
                        options=dict(maxiter=MAX,maxfun=MAX,maxls=48,maxcor=32,
                                     ftol=2**-50,gtol=1e-12))
        y=result.x
        assert calls==result.nfev<=MAX
        info=dict(trivial=False,stages=int(result.nit),calls=int(result.nfev),
                  status=int(result.status))
    x=A.T@y
    info.update(norm=float(np.linalg.norm(x)),surrogate_gap=float(np.min(A@x-b)),
                dual=float(b@y-.5*y@(G@y)))
    return x,info


def proposal(p,tree,method,mode='all'):
    system=matrices(p,tree,mode)
    if system is None:
        return None,dict(reason='linear screen')
    ids,A,b=system
    try:
        x,stats=solve(A,b,method)
    except (RuntimeError,np.linalg.LinAlgError) as exc:
        return None,dict(reason='solver failure')
    d=np.zeros(196)
    d[ids]=x
    norm=np.linalg.norm(d)
    if not np.isfinite(norm):
        return None,dict(reason='nonfinite')
    cap=float(RADIUS)*(1-2**-33)
    if norm>cap:
        d*=cap/norm
    return d.reshape(4,49),stats


def encoded(model):
    return gzip.compress(codec.canonical(model),compresslevel=1,mtime=0)


CLEAN=encoded(MODEL)


def restore(model):
    return dict(model,network=dict(model['network'],w2=MODEL['network']['w2'],
                                   b2=MODEL['network']['b2']))


def reload_actor(delta):
    if delta.shape!=(4,49) or not np.isfinite(delta).all():
        raise ValueError('invalid readout')
    new=BASE_WORDS.copy()
    nz=delta!=0
    new[nz]+=delta[nz]
    if not np.isfinite(new).all():
        raise ValueError('overflow')
    n=dict(MODEL['network'],w2=new[:,:48].tolist(),b2=new[:,48].tolist())
    compressed=encoded(dict(MODEL,network=n))
    reread=codec.decode(compressed)
    assert 'nominal_raw' not in reread and encoded(restore(reread))==CLEAN
    actor=CTX.deploy['NumpyPolicy'](reread)
    actual=np.column_stack((actor.network['w2'],actor.network['b2']))
    assert actual.tobytes()==new.tobytes()
    cost=sum((F(a)-F(b))**2 for a,b in zip(actual.flat,BASE_WORDS.flat,strict=True))
    if cost>RADIUS**2:
        raise ValueError('radius')
    return actor,dict(l2=float(np.sqrt(float(cost))),cost=str(cost),
                      archive=sha256(compressed).hexdigest(),
                      words=int(np.count_nonzero(actual!=BASE_WORDS)),restored=True)


def certify(p,tree,delta):
    try:
        actor,receipt=reload_actor(delta)
    except ValueError:
        return False,dict(reason='reload')
    if present(p,actor)!=tree:
        return False,dict(**receipt,reason='replay')
    states,actions,labels=check(p,tree)
    actions.update({path:4+int(q) for path,q in labels.items()})
    gap=10.
    for key,a in actions.items():
        s=states[key]
        scores=actor.predict(p,s)['q']
        mask=CTX.legal(p,s)
        gap=min(gap,scores[a]-max(q for j,q in enumerate(scores) if j!=a and mask[j]))
    if gap<MARGIN/8:
        return False,dict(**receipt,reason='gap')
    return True,dict(**receipt,nodes=len(states),gap=float(gap))


def compile_one(p,tree,method,mode='all'):
    d,result=proposal(p,tree,method,mode)
    if d is None:
        return None,result
    passed,details=certify(p,tree,d)
    return d if passed else None,dict(**result,**details)


def obstruction(p,tree,mode):
    """Simple impossibility witnesses unrelated to the sufficient surrogate."""
    states,actions,labels=check(p,tree)
    if mode=='Q':
        for key,q in labels.items():
            scores=BASE.predict(p,states[key])['q']
            if scores[4+int(q)]<scores[5-int(q)]:
                return True
    if mode=='B':
        for key,a in actions.items():
            scores=BASE.predict(p,states[key])['q']
            active=CTX.legal(p,states[key])
            if scores[a]<max(v for v,m in zip(scores[:4],active) if m):
                return True
    return False
