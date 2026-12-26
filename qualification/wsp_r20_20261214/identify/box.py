"""Interval enclosure for per-parameter interpolation. Scalar selectors are independent."""
from circuit import Path,sys,np,json,load,run,TREAT,FACTORS,softmax

def extrema(x,w):
    c,r=w
    return x@c.T-abs(x)@r.T, x@c.T+abs(x)@r.T

def box(a):
    def cr(k):
        old,new=a.par[k],a.cur[k]
        return (old+new)/2,abs(old-new)/2
    # Compute hidden preactivation extremes by enclosing A times Z and then B times the result.
    u,v=extrema(a.Z,cr('1.A'))
    b,r=cr('1.B')
    products=np.stack([g[:,:,None,:]*w for g in (u,v) for w in (b-r,b+r)])
    low=products.min(0).sum(3)
    high=products.max(0).sum(3)
    src=a.Z@a.L.T
    rho=1.13*np.maximum(high-src,src-low)
    pre=np.maximum(high-src,src-low)
    # The last scalar multiplies an interval of linear functionals of the A row.
    row=cr('3.A')
    t,p=cr('3.B')
    def branch(X):
        u,v=extrema(X,row)
        vals=np.stack([x[...,0]*b for x in (u,v) for b in ((t-p).item(),(t+p).item())])
        orig=X@a.l
        return vals.min(0)-orig,vals.max(0)-orig
    c,u=row
    w=np.max(np.stack([abs(a.w-a.p+y*x[0]) for x in (c-u,c+u)
                       for y in ((t-p).item(),(t+p).item())]),axis=0)
    return branch,rho@w[:4],pre

def check(a,d):
    branch,herr,prad=box(a)
    out={}
    for s,k,q in TREAT:
        H=a.Hcur
        z=a.z0
        slack=herr
        if not s:
            H=np.broadcast_to(H[:79].mean(0),H.shape)
            z=np.broadcast_to(z[:79].mean(0),z.shape)
            slack=np.broadcast_to(herr[:79].mean(0),herr.shape)
        slack=slack+1e-6
        lo,hi=branch(H)
        envelope=np.maximum(-lo,hi)+slack
        cf,tab,rights,act,_=run(d,z[None],k,q)
        r=np.arange(len(z))[:,None]
        b=np.arange(2)[None,:]
        w=tab[0]
        c=cf[r,b,w][:,:,None,:]-cf
        p=softmax(z,axis=1)
        u=c*p[:,None,None,:]
        # Lower bound first-order term with the coordinate-wise box, shared across classes.
        v=np.einsum('ibaj,ijl->ibal',u,H,optimize=True)
        linear=branch(v)[0]
        water=np.einsum('ibaj,ij->iba',abs(u),slack)
        tail=np.einsum('ibaj,ij->iba',np.maximum(0,-u),np.expm1(envelope)-envelope)
        low=(u.sum(3)+linear-water-tail)/np.sum(p*np.exp(envelope),axis=1)[:,None,None]
        low[r,b,w]=np.inf
        safe=low.min(2)
        seen=rights[0,:,None]==np.array([1,2])
        out[f'{s}{k}{q}']=dict(unresolved_seen=int((safe[seen]<=1e-10).sum()),
            unresolved_all=int((safe<=1e-10).sum()),all_min=float(safe.min()) if safe.min()>0 else None,
            seen_min=float(safe[seen].min()) if safe[seen].min()>0 else None,
            max_hidden=float(slack.max()),max_logit=float(envelope.max()))
        r=out[f'{s}{k}{q}']
        if r['unresolved_seen']:
            r['refined_seen']=float(refine(a,d,s,k,q))
        assert r.get('refined_seen',r['seen_min'])>1e-10
    return dict(words=sum(a.cur[k].size for k in FACTORS),
                changed=sum(int(np.sum(a.cur[k]!=a.par[k])) for k in FACTORS),
                cases=out)

def signed_term(lo,hi,x,y):
    return np.minimum.reduce([lo*x,lo*y,hi*x,hi*y])

def refine(a,d,s,k,q):
    from scipy.special import ndtr
    assert s
    cf,tab,rights,act,_=run(d,a.z0[None],k,q)
    pos=np.arange(len(tab[0]))[:,None]
    b=np.arange(2)[None,:]
    w=tab[0]
    c=cf[pos,b,w][:,:,None,:]-cf
    p=softmax(a.z0,axis=1)
    U=c*p[:,None,None,:]
    branch,herr,prad=box(a)
    HC=a.Hcur-a.Hcur.mean(1,keepdims=True)
    lo,hi=branch(HC)
    # Independent coarse L intervals for the hidden bilinear product.
    ma=np.stack([a.cur['1.A'],a.par['1.A']])
    mb=np.stack([a.cur['1.B'],a.par['1.B']])
    t=np.stack([x[:,:,None]*y for x in mb for y in ma])
    l=t.min(0).sum(1)-a.L
    h=t.max(0).sum(1)-a.L
    # Final effective weights of the four activated coordinates.
    dr=np.stack([r['3.A'][0]*b_['3.B'].item()-a.l for r in [a.cur,a.par] for b_ in [a.cur,a.par]])
    wr=(a.w+a.l-a.p)[None,:4]+dr[:,:4]
    lower=100.
    for i,j in np.argwhere(rights[0,:,None]==np.array([1,2])):
        H=HC[i]
        Z=a.Z[i]
        A=a.S[i]+Z@(a.L-a.P).T
        low=np.minimum(0,lo[i])
        high=np.maximum(0,hi[i])
        radius=np.maximum(-low,high)+herr[i]
        denom=p[i]@np.exp(radius+1e-6)
        for alt in range(3):
            if alt==w[i,j]:continue
            u=U[i,j,alt]
            naive=u.sum()-abs(u)@np.expm1(radius+1e-6)
            if naive>1e-4:
                lower=min(lower,naive/denom)
                continue
            # First-order GELU with explicit quadratic remainder.
            scale=u[:,None]
            dh=ndtr(A)+A*np.exp(-A*A/2)/np.sqrt(2*np.pi)

            rad=prad[i]
            s0=np.maximum(0,abs(A)-rad)
            s1=abs(A)+rad
            eta=np.maximum(abs(2-s0**2),abs(2-s1**2))*np.exp(-s0*s0/2)/np.sqrt(2*np.pi)
            D=(scale*dh).T@Z
            hidden=signed_term(D*wr.min(0)[:,None],D*wr.max(0)[:,None],l,h).sum()
            second=(abs(u)@(.5*rad*rad*eta))@np.max(abs(wr),axis=0)
            tail=np.maximum(-u,0)@(np.expm1(radius)-radius)
            rem=abs(u)@np.exp(radius)*np.expm1(1e-6)
            read=min(signed_term(u@H,u@H,dr[j_],dr[j_+2]).sum() for j_ in range(2))
            margin=(u.sum()+read+hidden-second-tail-rem)/denom
            lower=min(lower,margin)
    return lower

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(check(*load(Path(sys.argv[1]))),indent=2,allow_nan=False))
