"""A sufficient hidden-feature perturbation radius for the *negative* certificates."""
from inverse import instance,record,F,json,HERE,PRIOR,check,np,sys,RADIUS
from obstruction import Necessary,dot,GRID
from separator import Pair,NODES
from sparse import raw,Graph,D
from guard import verify
from math import isqrt

UNIT=1<<65

def upper(x):
    assert x>=0
    z=isqrt((x.numerator*UNIT**2)//x.denominator)
    value=F(z+1,UNIT)
    assert value**2>x
    return value

def norm(v):
    return upper(dot(v,v))

def outside(s,nodes):
    """Initial boxes continue to enclose the actually perturbed readout."""
    v=s.W[3]
    safe=[]
    for j in nodes:
        left,right=(F(x,GRID) for x in s.initial[j])
        h=s.h[j]
        center=dot(h,v)
        slack=min(center-left,right-center)-RADIUS*norm(h)
        safe.append(slack/(norm(v)+RADIUS))
    assert min(safe)>0
    return min(safe)

def reserve(s,rows,proof):
    assert s.exact(rows,proof)>RADIUS**2
    y={}
    b=F(0)
    for i,mu in proof:
        j,v,c=rows[i]
        if j not in y:
            y[j]=[F(0)]*4
        for k,x in enumerate(v):
            y[j][k]+=mu*x
        b+=mu*c
    K=[[F(0)]*49 for _ in range(4)]
    sensitive=F(0)
    for j,v in y.items():
        for r,a in enumerate(v):
            if a:
                K[r]=[q+a*x for q,x in zip(K[r],s.h[j],strict=True)]
        sensitive+=norm([dot(c,v) for c in zip(*s.W,strict=True)])+RADIUS*norm(v)
    b-=sum(dot(X,W) for X,W in zip(K,s.W,strict=True))
    surplus=b-RADIUS*norm(sum(K,[]))
    assert surplus>0 and sensitive>0
    return surplus/sensitive

def previous(s,box,proof):
    if 'weights' in proof:
        return [reserve(s,s.rows(box),proof['weights'])]
    j=proof['node']
    n=proof['mid']
    l,r=box[j]
    assert l<n<r
    return (previous(s,box[:j]+[(l,n)]+box[j+1:],proof['left'])+
            previous(s,box[:j]+[(n,r)]+box[j+1:],proof['right']))

def certificate(s,radii,nodes,x):
    edge=outside(s,nodes)
    gap=min(radii)
    limit=min(edge,gap)
    # Strict inequality in each leaf. Quantize *down*, even at a power of two.
    k=0
    while F(1,2**k)>=limit:
        k+=1
    xmax=max(norm(tuple(map(F,x[i]))) for i in nodes)
    return dict(box=float(edge),separation=float(gap),leaves=len(radii),dyadic_power=k,
                hidden=2.**-k,feature_radius_less_than=float(F(1,2**k)/xmax),
                xmax_upper=float(xmax))

def robustness():
    p,old,batch,goal=instance()
    out={}
    for i in (5,6):
        t=batch[i][1]
        s=Necessary(p,t)
        x=Graph(p,t).x
        proof=json.loads((PRIOR/f'proof{i}.json').read_text())
        n,b=s.verify(proof,s.initial)
        radii=previous(s,s.initial,proof)
        assert n==len(radii)
        out[str(i)]=dict(**certificate(s,radii,range(len(s.h)),x),squared=float(b))
    s=Pair(p,batch[8][1],batch[9][1])
    g=Graph(p,batch[9][1])
    data=json.loads((HERE/'separation.json').read_text())
    bound=s.audit(data)
    radii=[reserve(s,s.slab(a,b,{21:c,32:d}),u) for a,b,c,d,u in data]
    out['both']=dict(**certificate(s,radii,NODES,g.x),squared=float(bound))
    H=s.H
    k=H[21]-H[32]
    lam=float((H[13]-H[32])@k/(k@k))
    assert 0<lam<1
    def residual(a):
        return float(np.linalg.norm(a[13]-lam*a[21]-(1-lam)*a[32]))
    xx=g.x.copy()
    xx[:,3]=0.
    d=g.local(True)[0]
    unchanged=d.copy()
    unchanged[:D]=0.
    fee=g.margins(d)[1]
    out['fee']=dict(mix=lam,charges=g.x[[13,21,32],3].tolist(),raw=residual(g.x),
                    hide=residual(xx),hidden=residual(H),opened=residual(fee),
                    fee_erased=verify(p,batch[9][1],unchanged)[0])
    return out

def diagnostic():
    p,old,batch,goal=instance()
    rows=[]
    for i in (5,6):
        t=batch[i][1]
        z=Graph(p,t)
        d,S,path=z.sparse()
        ok,details=verify(p,t,d)
        bp,meta=z.train(S)
        accepted,receipt=verify(p,t,bp) if bp is not None else (False,{})
        rows.append(dict(i=i,n=len(S),first=int(sum(S<D)),path=path,
            projection=ok,receipt=details,bp=accepted,training=meta,bp_receipt=receipt))
    return rows

if __name__=='__main__':
    out=dict(proof=robustness(),diagnostic=diagnostic())
    print(record('corollary.json',out,sys.argv[1]))
    print(out['proof'])
    for row in out['diagnostic']:
        print(row['i'],row['first'],row['path'][-1],row['projection'],row['bp'])
