"""A family of genuinely different, jointly pasted contracts on one wire."""
import json
from scipy.interpolate import CubicHermiteSpline
from scipy.special import softmax
from solution import np,HX,pair,contract,Path
from experiment import ce,adam,metrics,load_data
from stack import init

# m=+1 corresponds to lower recovery, higher barrier, lower coupon.
lo,q=contract(alpha=.74)
hi,_=contract(alpha=.98)
def mix(a,b,m):
    return .5*(a+b)+.5*(a-b)*m
B0=mix(lo.B,hi.B,0.)
DB=(lo.B-hi.B)*.5

def decode(m):
    B=B0+DB*m
    C=mix(lo.C,hi.C,m)
    alpha=mix(lo.alpha*lo.B,hi.alpha*hi.B,m)/B
    return B,C,alpha

def oracle(x):
    e1,d1=lo._equity(x)
    e2,d2=hi._equity(x)
    _,p,_,dp=pair(lo,q,x)
    return np.stack((e1,e2,p),-1),np.stack((d1,d2,dp),-1)

grid=np.arange(5121)/1024
table=CubicHermiteSpline(grid,*oracle(grid),extrapolate=False)
def channels(x,m,exact=False):
    if exact:
        val,grad=oracle(x)
    else:
        z=np.maximum(x,0.)
        if not np.all(z<=5):raise ValueError("margin exceeds domain")
        val,grad=table(z),table(z,1)
    u,v,p=np.moveaxis(val,-1,0)
    du,dv,px=np.moveaxis(grad,-1,0)
    B=B0+DB*m
    E=mix(u,v,m)
    D=B+E
    return E/D,p,B*mix(du,dv,m)/D**2,px,(.5*B*(u-v)-E*DB)/D**2

C0,P0,CX,PX,CM=channels(.32,0.)
EXACT_REST=channels(.32,0.,True)[:2]
def layer(x,p,mode,exact=False):
    # The analytic and interpolated equilibria must match their own force evaluator.
    c0,p0=EXACT_REST if exact and mode in ("arc","frozen") else (C0,P0)
    n,t,d=x.shape
    h=len(p["b"])
    X=np.full((n,h),.32)
    a=np.zeros_like(X)
    wire=np.zeros((n,t+1,h))
    pre=x@p["win"]+p["b"]
    tape=[]
    cross=0
    for j in range(t):
        m=wire[:,j]
        v=np.tanh(pre[:,j]+m@p["w"])
        if mode in ("arc","frozen"):
            c,r,cx,rx,cm=channels(X,m if mode=="arc" else 0.,exact)
            if mode=="frozen":cm=0.
        elif mode=="tangent":
            c=C0+CX*(X-.32)+CM*m
            r=P0+PX*(X-.32)
            cx,rx,cm=CX,PX,CM
        elif mode=="leak":
            c,r,cx,rx,cm=C0,P0,0.,0.,0.
        else:
            raise ValueError(mode)
        R=.65*(r-p0)
        Y=X+.38*(-(X-.32)-.8*(c-c0)-R+a+.45*v)
        a+=.152*(R-a)
        s=np.tanh(4*(Y-.32))
        wire[:,j+1]=.35*m+.65*s
        tape.append((v,s,cx,rx,cm))
        cross+=int(((X>0)&(Y<=0)).sum())
        X=Y
    return wire[:,1:],(wire,tape),cross/(n*t*h)

def reverse(x,p,cache,up):
    wire,tape=cache
    n,t,h=up.shape
    dx=da=dm=0.
    du=np.empty_like(up)
    for j in reversed(range(t)):
        v,s,cx,rx,cm=tape[j]
        dm=dm+up[:,j]
        z=dx+2.6*(1-s*s)*dm
        du[:,j]=.171*(1-v*v)*z
        dm=.35*dm-.38*.8*cm*z+du[:,j]@p["w"].T
        dx=z*(1-.38*(1+.8*cx+.65*rx))+da*.152*.65*rx
        da=.38*z+.848*da
    u=du.reshape(-1,h)
    g=dict(w=wire[:,:-1].reshape(-1,h).T@u,win=x.reshape(n*t,-1).T@u,b=u.sum(0))
    return du@p["win"].T,g

def network(p,domain,x,mode,y=None,mute=False,exact=False):
    low={k:p[domain+"_"+k] for k in ("win","w","b")}
    m,left,rate1=layer(x,low,mode,exact)
    # Only the physical barrier crosses the layer boundary.
    transmitted=B0+DB*m
    decoded=(transmitted-B0)/DB
    if mute:
        decoded.fill(0.)
    w,right,rate2=layer(decoded,p,mode,exact)
    z=(B0+DB*w-B0)/DB
    f=np.concatenate((z.mean(1),z[:,-1]),1)
    logits=f@p["out"]+p["bias"]
    if y is None:
        return logits,[rate1,rate2],float(transmitted.min()),float(transmitted.max())
    assert not mute
    de=softmax(logits,axis=1)
    de[np.arange(len(y)),y]-=1
    de/=len(y)
    a,b=np.split(de@p["out"].T,2,axis=1)
    up=np.repeat((a/z.shape[1])[:,None,:],z.shape[1],axis=1)
    up[:,-1]+=b
    dm,g=reverse(decoded,p,right,up)
    g["out"]=f.T@de
    g["bias"]=de.sum(0)
    _,dw=reverse(x,low,left,dm)
    g.update({domain+"_"+k:v for k,v in dw.items()})
    return g

def checks():
    rg=np.random.default_rng(15)
    x=rg.normal(size=(4,8,8))
    y=np.array([2,5,8,9])
    p=init("dual",13,4)
    error={}
    for mode in ("arc","frozen","tangent","leak"):
        g=network(p,"digits",x,mode,y)
        eps=2e-5
        def obj():
            return ce(network(p,"digits",x,mode)[0],y)
        e=0.
        for k,grad in g.items():
            for i in np.ndindex(grad.shape):
                v=p[k][i]
                p[k][i]=v+eps
                a=obj()
                p[k][i]=v-eps
                b=obj()
                p[k][i]=v
                e=max(e,abs((a-b)/(2*eps)-grad[i]))
        assert e<1.e-7
        error[mode]=e
    r=0.
    for m in np.linspace(-1,1,41):
        B,C,alpha=decode(m)
        h=HX(C=C,alpha=alpha)
        assert abs(h.Q-q*h.D)<1.e-14 and abs(h.B-B)<1.e-14
        pts=np.linspace(-.15,2.,101)
        r=max(r,np.max(abs(np.stack(channels(pts,m,True)[:4])-np.stack(pair(h,q,pts)))))
    assert r<1.e-12
    error["interpolation"]=r
    return error

def fit(mode,seed,sets):
    p=init("dual",seed)
    mom,vel=[{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    rg=np.random.default_rng(seed+900)
    step=0
    for epoch in range(30):
        splits={k:np.array_split(rg.permutation(len(v[0][1])),10) for k,v in sets.items()}
        for i in range(10):
            g={k:np.zeros_like(v) for k,v in p.items()}
            for k,data in sets.items():
                x,y,_=data[0]
                ix=splits[k][i]
                for name,grad in network(p,k,x[ix],mode,y[ix]).items():
                    g[name]+=.5*grad
            step+=1
            adam(p,g,mom,vel,step)
    r=dict(mode=mode,seed=seed,params=sum(v.size for v in p.values()))
    for k,data in sets.items():
        x,y,s=data[2]
        z,rates,lo_,hi_=network(p,k,x,mode)
        muted=network(p,k,x,mode,mute=True)[0]
        ref=network(p,k,x,mode,exact=True)[0]
        assert np.max(np.ptp(muted,axis=0))<1.e-12
        assert np.all(z.argmax(1)==ref.argmax(1))
        assert hi.B<=lo_<=hi_<=lo.B
        r[k]=dict(metrics(z,y,s),muted=float((muted.argmax(1)==y).mean()),rates=rates,
                   max_error=float(np.max(abs(z-ref))),limits=[lo_,hi_])
    return r

if __name__=="__main__":
    import sys
    if len(sys.argv)==1:
        print(json.dumps(dict(checks=checks(),B0=B0,DB=DB,C0=float(C0),
                             P0=float(P0),CM=float(CM)),indent=2))
    else:
        sets={k:load_data(k,Path(__file__).resolve().parents[2]/"audio") for k in ("audio","digits")}
        rows=[fit(sys.argv[1],s,sets) for s in (13,41,97)]
        print(json.dumps(rows,separators=(",",":"),allow_nan=False))
