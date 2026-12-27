"""Frozen source head plus learned residuals. No new action column before its first observed episode."""
from compare import *
def activate(X,C):
    return np.tanh(X@C)
def loss_grad(A,Y,base,C,linear,top):
    y=A@(base+linear)
    if C is not None:h=activate(A,C);y+=h@top
    y*=5.
    y-=y.max(axis=1)[:,None]
    e=np.exp(y);d=e.sum(1)
    v=(np.log(d)-(Y*y).sum(1)).mean()
    g=(e/d[:,None]-Y)*(5./len(Y))
    if C is None:return v,[A.T@g]
    return v,[A.T@g,A.T@((g@top.T)*(1-h*h)),h.T@g]
def test_grad():
    rng=np.random.default_rng(4379)
    r=lambda *s:rng.normal(0,.1,size=s)
    A=r(8,11);base=r(11,5);Y=np.eye(5)[rng.integers(5,size=8)]
    check={}
    for m in ['linear','residual']:
        Ws=[r(11,5),None,None]if m=='linear'else[r(11,5),r(11,4),r(4,5)]
        def f():return loss_grad(A,Y,base,Ws[1],Ws[0],Ws[2])
        val,grad=f();diff=[]
        for j,g in enumerate(grad):
            for _ in range(12):
                v=r(*g.shape);v/=np.linalg.norm(v)
                h=1.e-5;w=Ws[j].copy()
                Ws[j]=w+h*v;p=f()[0]
                Ws[j]=w-h*v;q=f()[0]
                Ws[j]=w
                diff.append(float(abs((p-q)/(2*h)-(v*g).sum())))
        assert max(diff)<1.e-8
        check[m]=dict(directions=len(diff),max_abs=max(diff))
    return check
def bp(W0,arr,model,rate,sweeps,seed):
    width=W0.shape[1];hidden=model=='residual'
    Ws=[np.zeros_like(W0)]
    if hidden:Ws+=[np.random.default_rng(seed).normal(0,.12,(len(W0),64)),np.zeros((64,width))]
    M=[np.zeros_like(w)for w in Ws];V=[np.zeros_like(w)for w in Ws]
    step=0
    for epoch in range(sweeps):
        for i,A,Y,w,*_ in arr:
            k=max(width,Y.shape[1])
            if width<k:
                for a in [Ws,M,V]:
                    for u in ([0,2]if hidden else [0]):a[u]=pad(a[u],k)
                width=k
            step+=1
            base=pad(W0,width);y=pad(Y,width)
            _,grads=loss_grad(A,y,base,Ws[1]if hidden else None,Ws[0],Ws[2]if hidden else None)
            for j,g in enumerate(grads):
                M[j]*=.9;M[j]+=.1*g
                V[j]*=.999;V[j]+=.001*g*g
                Ws[j]*=1-.01*rate
                Ws[j]-=(rate/(1-.9**step))*M[j]/(np.sqrt(V[j]/(1-.999**step))+1.e-8)
    base=pad(W0,width)+Ws[0]
    return lambda A:A@base+(activate(A,Ws[1])@Ws[2]if hidden else 0)
def projection(d,n):
    if n==d:return None
    if n=='split':
        # 96 structural buckets, 96 lexical buckets.
        index=np.concatenate([np.arange(192)%96,96+np.arange(d-192)%96]);n=192
    else:index=np.random.default_rng(4379).integers(0,n,size=d)
    signs=np.random.default_rng(14379).choice([-1.,1.],size=d)
    return sp.csr_matrix((signs,(np.arange(d),index)),shape=(d,n))
def edited(W0,arr,n,lam,diagonal=False):
    S=projection(len(W0),n)
    n=len(W0)if S is None else S.shape[1]
    R=np.zeros((n,W0.shape[1]))
    if diagonal:P=np.full(n,lam,dtype=float)
    else:P=np.eye(n)/lam
    for i,A,Y,w,*_ in arr:
        k=Y.shape[1]
        R=pad(R,k);T=Y-A@pad(W0,k)
        B=A if S is None else A@S
        if diagonal:
            # Diagonal approximation to the residual normal equations.
            R+=B.T@(w[:,None]*T);P+=np.asarray(B.multiply(B).T@w).ravel()
        else:
            U=B@P;C=B@U.T;C.flat[::len(C)+1]+=1/w
            L=la.cholesky(C,lower=True,check_finite=False)
            Z=la.solve_triangular(L,U,lower=True,check_finite=False)
            R+=Z.T@la.solve_triangular(L,T-B@R,lower=True,check_finite=False)
            P-=Z.T@Z
    if diagonal:R/=P[:,None]
    W=pad(W0,R.shape[1])+(S@R if S is not None else R)
    return lambda A:A@W
def grid():
    yield 'full',[(768,r,False)for r in [3,10,30,100,300,1000,3000]]
    yield 'diagonal',[(768,r,True)for r in [10,30,100,300]]
    yield 'split',[('split',r,False)for r in [10,30,100,300]]
    yield 'hash',[(n,r,False)for n in (128,256,384,512)for r in [10,30,100,300]]
    for m in ('linear','residual'):
        yield m,[(m,r,s)for s in [1,3]for r in [.0003,.001,.003,.01]]
def measure(W0,arr,name,param,seed):
    t=perf_counter_ns()
    f=bp(W0,arr,*param,seed)if name in ['linear','residual']else edited(W0,arr,*param)
    return f,(perf_counter_ns()-t)/1.e9
def subscore(d,f,split,tags):
    rows,X,_,W0,acts,*_=d
    I=[i for i,r in enumerate(rows)if r[0]==split and r[2][1]in tags]
    y=f(X[I]);assert np.isfinite(y).all()
    p=[acts[i]for i in y.argmax(1)]
    q=metric(rows,I,acts,p)
    return {k:q[k]for k in ('balanced','complete','episodes','tool_top','bundle_match','n','bundles')}
def run():
    checks=test_grad()
    d=run_data();arr=batches(d,1);W0=d[3]
    scores={};pick={}
    for name,grid0 in grid():
        scores[name]=[]
        for conf in grid0:
            f,t=measure(W0,arr,name,conf,4379)
            z=subscore(d,f,'dev',['m'])
            scores[name].append(dict(params=conf,seconds=t,dev=z))
            if name=='full'and conf[1]==30:
                assert abs(subscore(d,f,'test',['m'])['balanced']-read('online')['snapshots']['300']['models']['anchor30']['mini']['balanced'])<1.e-10
        pick[name]=max(scores[name],key=lambda q:q['dev']['balanced'])['params']
        print('selected',name,pick[name],flush=True)
    save('compete_selection',dict(plan=sha((ROOT/'compete_plan.json').read_bytes()),scores=scores,pick=pick,gradient=checks))
    out={}
    for name,params in pick.items():
        timing=[];records=[]
        for rep in range(3):
            f,t=measure(W0,arr,name,params,4379);timing.append(t)
            if rep==0:
                for label,tags in [('mini',['m']),('old',KNOWN),('workflow',['fw','ow'])]:
                    records.append((label,subscore(d,f,'test',tags)))
        seeds=[]
        if name in ('linear','residual'):
            for seed in range(4380,4385):
                f,_=measure(W0,arr,name,params,seed)
                seeds.append(subscore(d,f,'test',['m'])['balanced'])
        out[name]=dict(timing=timing,test=dict(records),replicate_seed=seeds)
        print(name,median(timing),out[name]['test']['mini'],flush=True)
    save('compete',out)
if __name__=='__main__':run()
