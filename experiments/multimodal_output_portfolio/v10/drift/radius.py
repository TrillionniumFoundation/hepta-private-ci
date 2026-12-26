"""Minimax across an actor's requests with and without a fixed candidate family."""
from pose import (augment,np,Path,sys,json,local_mean,PARAM,residual_bank,atoms,linprog,
                  minimize,K,N,WIDTH)
from pose_tail import feasible,oracle,project,initial
from tail import M,T,Q,F,LEVEL,bounds,scales,exp_factors,quantized
from scipy.optimize import minimize_scalar


def simplex(x):
    x=np.maximum(0.,x)
    w=x*(T/x.sum())
    z=np.floor(w).astype(np.int64)
    z[np.argsort(z-w)[:T-z.sum()]]+=1
    assert z.sum()==T and z.min()>=0
    return z


def gram(targets,scale):
    n=len(targets[0])
    lo,hi=M,M
    for j,z in enumerate(targets):
        arr=z.reshape(4*n,-1)
        b=quantized(arr) if j else arr.astype(np.int64)
        assert j or np.array_equal(b,arr)
        g=b@b.T
        ds=g.diagonal()[:,None]+g.diagonal()[None,:]-2*g
        factor=F(1,4*b.shape[1])*(2 if j==0 else 1/scale[j])
        a,h=exp_factors(ds,factor)
        lo=lo*a//M
        hi=(hi*h+M-1)//M
    low=lo.reshape(n,4,n,4).sum((1,3))//16
    high=(hi.reshape(n,4,n,4).sum((1,3))+15)//16
    return low,high


def unrestricted(lo,hi):
    n=len(lo)
    g=(lo+hi)/(2*M)
    p0=np.ones(n)/n
    opt=minimize(lambda p:(p@g@p-g.diagonal()@p,2*g@p-g.diagonal()),p0,
             method="SLSQP",jac=True,bounds=[(0.,1.)]*n,
             constraints=[dict(type="eq",fun=lambda p:p.sum()-1.,jac=lambda p:np.ones(n))],
             options=dict(ftol=1.e-14,maxiter=200))
    p=simplex(opt.x)
    lower=max(0,int((lo.diagonal()@p)*T-p@hi@p))
    upper=int((hi.diagonal()*T*T+p@hi@p-2*(lo@p)*T).max())
    assert lower<=upper
    a=F(int(lo.trace()*n-hi.sum()),M*n*n)
    b=F(int(hi.trace()*n-lo.sum()),M*n*n)
    return (F(lower,Q),F(upper,Q)),(a,b)


def constraints():
    a=np.repeat(np.eye(4),WIDTH,axis=1)
    c=np.zeros((4*K,4*WIDTH))
    for i in range(4):
        for j in range(K):
            c[i*K+j,i*WIDTH+1+j:i*WIDTH+N:K]=1
    return a,c


def bound_at(lo,hi,u,p):
    assert p.sum()==T and p.min()>=0
    z=lo@u
    top=(hi@u)@u
    assert abs(z).max()<=2*M*T and abs(top).max()<=2*Q
    v=oracle(p@z,"capped")
    lower=sum(int(pi)*(2*int(zi@v)-int(ti)) for pi,zi,ti in zip(p,z,top,strict=True))//T
    return max(0,lower),int(top.max())


def supported(lo,hi):
    a,c=constraints()
    g=(lo+hi)/(2*M)
    x=initial()/T
    n=len(g)
    rhs=np.ones(4)/4
    eq=np.c_[a,np.zeros(4)]
    cap=np.c_[c,np.zeros(len(c))]
    lower,upper=0,4*Q
    for i in range(200):
        u=project(x,"capped")
        z=g@x
        val=z@x
        matrix=np.r_[cap,np.c_[2*z,-np.ones(n)]]
        result=linprog(np.r_[np.zeros(len(x)),1.],A_ub=matrix,b_ub=np.r_[np.ones(len(c))/32,val],
                       A_eq=eq,b_eq=rhs,bounds=[(0,None)]*len(x)+[(None,None)])
        assert result.success
        p=simplex(-result.ineqlin.marginals[-n:])
        bottom,top=bound_at(lo,hi,u,p)
        lower=max(lower,bottom)
        upper=min(upper,top)
        assert lower<=upper
        if i>=10 and (F(lower,Q)>LEVEL or F(upper,Q)<=LEVEL):break
        v=result.x[:-1]
        d=v-x
        linear=2*z@d
        quad=g@d@d
        step=minimize_scalar(lambda t:float((val+t*(linear+t*quad)).max()),
                             bounds=(0.,1.),method="bounded",options=dict(xatol=1.e-8))
        x=x*(1.-step.x)+v*step.x
    return F(lower,Q),F(upper,Q)


def summary(rows):
    return dict(actors=len(rows),impossible=sum(a>LEVEL for a,b in rows),
        feasible=sum(b<=LEVEL for a,b in rows),unknown=sum(a<=LEVEL<b for a,b in rows),
        mean=[float(sum(v[j] for v in rows)/len(rows)) for j in (0,1)],
        maximum=[float(max(v[j] for v in rows)) for j in (0,1)],
        largest_width=float(max(b-a for a,b in rows)))


def run(data):
    tr=data[0]
    scale=scales(tr[2])
    bank=residual_bank(tr,PARAM)
    out={}
    for name,bags in [('reference',data[2:3]),('two_phrases',data[3:]),('pooled',data[2:])]:
        a=np.concatenate([s[0] for s in bags])
        x=np.concatenate([s[1] for s in bags])
        y=[np.concatenate(cols) for cols in zip(*(b[2] for b in bags),strict=True)]
        fr=np.concatenate([s[3][0] for s in bags])
        mu=local_mean(tr,x,PARAM)
        rows={k:[] for k in ("full_radius","full_mean","supported_radius","third_radius")}
        for pid in np.unique(a):
            ids=np.flatnonzero(a==pid)
            idx=ids[0]
            assert np.all(x[ids,2:]==x[idx,2:]) and np.all(fr[ids]==fr[idx])
            target=[q[ids] for q in y]
            radius,loss=unrestricted(*gram(target,scale))
            rows["full_radius"].append(radius)
            rows["full_mean"].append(loss)
            values=atoms([q[idx] for q in mu],bank,fr[idx])
            lo,hi=[np.stack(row) for row in zip(*(bounds(values,t,scale) for t in zip(*target)),strict=True)]
            span=supported(lo,hi)
            rows["supported_radius"].append(span)
            u=initial()
            score=[F(int((q@u@u).max()),Q) for q in (lo,hi)]
            assert radius[0]<=span[1] and span[0]<=score[1]
            rows["third_radius"].append(score)
        out[name]={k:summary(v) for k,v in rows.items()}
    return out


if __name__=="__main__":
    print(json.dumps(run(augment(*map(Path,sys.argv[1:]))),allow_nan=False))
