"""Enumerate all three-vote assignments and certify feasibility or a real-model contradiction."""
from core import (HERE,ROOT,BASE,WIDTH,FIT,FIT_SEED,g,worlds,digest,meta,np,json,sys,F,
                  contextmanager,tempfile,subprocess,ct,Bound,build,generation,S,quotient,
                  schedule,measurements,targets,flip,edit,plan,hash_trees,BALLOT,LAWS,KEY)
from check import exact
from optimize import constraints,linprog,warnings,OptimizeWarning,minimize
from benchmark import metrics,guarantee,outward
assert digest(HERE/'benchmark.json')=='6c0225d5d37f0ba27adf455ffde96a0d00cdd17bb12e86eb1ebfca779efe5664'
R=float(BALLOT)
RHO=R*(1-2**-24)


@contextmanager
def load():
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        name=d+'/proof.so'
        subprocess.run(['g++','-O3','-std=c++20','-Wall','-Wextra','-Werror','-shared','-fPIC',
                        '-ftrapv',str(HERE/'expose.cpp'),'-o',name],check=True)
        lib=ct.CDLL(name)
        arr=np.ctypeslib.ndpointer(dtype='i8',flags='C_CONTIGUOUS')
        for fn,n in ((lib.kernels,3),(lib.evidence,5)):
            fn.argtypes=[arr]*n
            fn.restype=None
        lib.expose.argtypes=[arr]*9
        lib.expose.restype=ct.c_int
        lib.enclose_tanh.argtypes=[arr,arr,ct.c_int]
        lib.enclose_tanh.restype=None
        yield lib


def threshold(lib,lo,hi):
    assert 0<=lo<=hi<S
    if hi==0:
        return 0,0
    for j in range(18):
        pad=1<<(20+j)
        a=max(0,int(np.arctanh(lo/S)*S)-pad)
        b=int(np.arctanh(hi/S)*S)+pad
        q=np.array([[a,a],[b,b]],dtype='i8')
        z=np.empty_like(q)
        lib.enclose_tanh(q,z,2)
        if (a==0 or z[0,1]<=lo) and z[1,0]>=hi:
            return 2*a,2*b
    raise ArithmeticError('unresolved submission threshold')


def expose_all(lib,panel,rows):
    x=quotient(BASE['core']['raw'])
    owner=Bound(lib,np.stack([x,x],1),g.BASE,g.CTX)
    facts=[]
    for r in rows:
        p=panel[r.world]
        s=json.loads(r.key)
        _,_,pub=g.BASE.represent(p,s)
        times=schedule(p)
        times[6]=s['tick']
        result=np.empty((53,2),dtype='i8')
        emit=measurements(s,BASE['confusion'])
        assert lib.expose(owner.tables,*owner.params,times,exact(pub),emit,result)
        assert np.all(result[:,0]<=result[:,1])
        h=result[:49]
        assert np.all(h[:,0]/S<=r.h+1e-12) and np.all(r.h<=h[:,1]/S+1e-12)
        legal=g.CTX.legal(p,s)
        contenders=np.vstack([[[0,0]],result[49:52][legal[1:4]]])
        low,high=map(int,contenders.max(axis=0))
        if not np.isfinite(r.bound):
            assert low>=S and r.original<4
            facts.append(None)
            continue
        assert high<S
        limits=threshold(lib,low,high)
        a,b=map(int,result[52])
        assert a/S-1e-12<=r.z<=b/S+1e-12
        facts.append((h,limits,(a,b)))
    return facts


def intervals(rows,facts,ids):
    coeff=[]
    rhs=[]
    norms=[]
    selected=set(ids)
    for j,(r,item) in enumerate(zip(rows,facts,strict=True)):
        if item is None:
            continue
        h,(l,u),(a,b)=item
        if r.original<4:
            signs=(1,-1)
            l,u=-u,-l
        else:
            signs=((-r.sign if j in selected else r.sign),)
        for sign in signs:
            coeff.append(h if sign==1 else -h[:,::-1])
            rhs.append((l-b,u-a) if sign==1 else (l+a,u+b))
            norms.append(np.linalg.norm(r.h))
    return np.stack(coeff),np.array(rhs,dtype='i8'),np.array(norms)


def deny(bounds,dual,kind):
    H,B,norm=bounds
    assert len(dual)==len(norm)
    multipliers=np.rint(np.maximum(dual,0)/norm*(1<<38)).astype('i8')
    ids=np.flatnonzero(multipliers)
    factors=multipliers[ids].astype(object)
    rhs=int(factors@B[ids,0].astype(object))
    lo=factors@H[ids,:,0].astype(object)
    hi=factors@H[ids,:,1].astype(object)
    sizes=[max(abs(int(l)),abs(int(u))) for l,u in zip(lo,hi,strict=True)]
    if kind=='box':
        gap=56*rhs-5*sum(sizes)
    elif kind=='ball':
        gap=64*rhs**2-25*sum(v*v for v in sizes)
    else:
        raise ValueError('invalid region')
    assert rhs>0 and gap>0
    return dict(proved=False,excluded=True,rhs=rhs,gap=gap,
                multipliers=[[int(k),int(multipliers[k])] for k in ids])


def realized(bounds,actor,kind):
    H,B,_=bounds
    def weights(model):
        return [F(v) for v in (*model['network']['w2'][3],model['network']['b2'][3])]
    delta=[v-u for u,v in zip(weights(BASE),weights(actor.artifact),strict=True)]
    assert sum(v*v for v in delta)<=BALLOT**2
    if kind=='box':
        assert all(abs(v)<=F(5,56) for v in delta)
    common=max(q.denominator for q in delta)
    terms=np.array([int(v*common) for v in delta],dtype=object)
    assert all(F(n,common)==q for n,q in zip(terms,delta,strict=True))
    m=np.where(terms[None,:]>=0,H[:,:,0],H[:,:,1]).astype(object)
    reserve=m@terms-B[:,1].astype(object)*common
    return F(int(min(reserve)),S*common)


def lp(A,b,width):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',OptimizeWarning)
        sol=linprog(np.r_[np.zeros(49),-1.],np.c_[-A,np.ones(len(A))],-b,
                    bounds=[(-width,width)]*49+[(None,None)],method='highs-ds',
                    options={'threads':1,'primal_feasibility_tolerance':1e-9,
                             'dual_feasibility_tolerance':1e-9})
    assert sol.success
    return sol.x,-sol.ineqlin.marginals,int(sol.nit)


def euclidean(A,b,start):
    # Gradient-based proposal. Every release and exclusion is checked separately.
    M=np.c_[A,-np.ones(len(A))]
    cost=np.r_[np.zeros(49),-1.]
    sol=minimize(lambda z:(-z[-1],cost),start,method='SLSQP',jac=True,
                 constraints=[dict(type='ineq',fun=lambda z:M@z-b,jac=lambda z:M),
                              dict(type='ineq',fun=lambda z:RHO**2-z[:-1]@z[:-1],
                                   jac=lambda z:np.r_[-2*z[:-1],0.])],
                 options={'maxiter':256,'ftol':1e-11})
    assert sol.success and len(sol.multipliers)==len(A)+1
    return sol.x,sol.multipliers[:-1],int(sol.nit)


def accept(bounds,delta,panel,goal,kind):
    actor,receipt=edit(delta)
    gap=realized(bounds,actor,kind)
    assert gap>0
    plans=[plan(p,actor) for p in panel]
    assert plans==goal
    return dict(proved=True,excluded=False,logit_margin=outward(gap),words=receipt['words'],
                delta=delta.tolist(),archive=receipt['archive'],norm=receipt['l2'],
                plans=hash_trees(panel,plans))


def run_panel(lib,level):
    panel=worlds(FIT_SEED,FIT,level)
    rows,clean=build(lib,panel,generation((WIDTH,)),{})
    all_ids=targets(rows)
    assert len(all_ids)==3
    facts=expose_all(lib,panel,rows)
    arms={'base':clean}
    result={}
    for mask in range(8):
        ids=[j for i,j in enumerate(all_ids) if (mask>>i)&1]
        target=flip(clean,rows,ids)
        arms[str(mask)]=target
        A,b=constraints(rows,ids)
        bounds=intervals(rows,facts,ids)
        assert A.shape==bounds[0].shape[:2]
        summary=dict(guarantee=guarantee(rows,ids,WIDTH,FIT))
        x,y,pivots=lp(A,b,RHO/7)
        for kind,item in [('box',(x,y,pivots)),('ball',euclidean(A,b,x))]:
            z,m,n=item
            if z[-1]>0:
                verdict=accept(bounds,z[:-1],panel,target,kind)
            else:
                verdict=deny(bounds,m,kind)
            summary[kind]=dict(method='simplex' if kind=='box' else 'SLSQP',
                               margin=float(z[-1]),iterations=n,**verdict)
        result[str(mask)]=summary
        print(level,mask,summary['box']['proved'],summary['ball']['proved'],file=sys.stderr,flush=True)
    return panel,arms,dict(results=result,targets=all_ids)


def run():
    with load() as lib:
        panels=[run_panel(lib,l) for l in (1.,.5)]
    g.eval_init()
    result={}
    for level,(panel,arms,details) in zip((1.,.5),panels,strict=True):
        score=metrics(panel,arms)
        for mask,entry in details['results'].items():
            gains={k:score['laws'][k][mask]['delta']['J'] for k in LAWS}
            entry.update(gains=gains,worst=min(gains.values()))
        def choose(kind,key):
            return max((mask for mask,row in details['results'].items() if row[kind]['proved']),
                       key=lambda mask:key(details['results'][mask]))
        details['best']={kind:dict(worst=choose(kind,lambda z:z['worst']),
                                 lower=choose(kind,lambda z:z['guarantee']['mixture_lower']))
                           for kind in ('box','ball')}
        result[str(level)]=details
    return dict(**meta('SUBSETS.md','subsets.py','expose.cpp','optimize.py','benchmark.py',
                       'benchmark.json'),results=result,worlds=FIT,seed=FIT_SEED)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
