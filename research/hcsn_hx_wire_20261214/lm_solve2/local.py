"""Forward states, frozen-history local estimates, and fixed positive linear systems."""
import sys
from pathlib import Path
from time import process_time as clock

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"debt_lm"))
from run import train, Decoder, channels, data, Kernel, T, np, D
from fisher import initialize
from train import V, B
from scipy.linalg import cho_factor, cho_solve


def mixer(mode):
    if mode in ("put","two_hits"):
        return Decoder(channels(mode)[0]),"hx","decode"
    if mode in ("leak","tanh"):
        return Kernel(),"leak" if mode=="leak" else "tanh","front_leak" if mode=="leak" else "tanh"
    if mode=="no_put":
        (c,c0,p0),_,_=channels("put")
        c[:,4:]=0
        return Decoder((c,c0,0.)),"hx","decode"
    raise ValueError(mode)


def roll(op,tag,p,rows,via_wire=False):
    """Return previous transmitted boundary and unprojected drive. No reverse."""
    now=np.ascontiguousarray(rows[:,:T])
    y=rows[:,1:].ravel()
    if tag=="equal":
        drive,(key,_,_),_,_=op.forward(p["e"][now],p["w"])
        key[:,1:]=key[:,:-1].copy()
        key[:,0]=0
        return now,y,key.reshape(-1,D),drive.reshape(-1,D)
    wire,tape,_=Kernel.move(op,tag,p["e"][now],p["w"])
    if via_wire and tag=="hx":
        # Only messages are made available to the receiver.
        v=op.receive(wire)[0].reshape(-1,D)
    elif via_wire and tag=="leak":
        u=np.pad(wire,((0,0),(2,0),(0,0)))
        v=((wire-.97*u[:,1:-1]+.217*u[:,:-2])/.4446).reshape(-1,D)
    elif tag=="tanh":
        v=wire.copy().reshape(-1,D)
    else:
        v=tape[:,:,1,:].copy().reshape(-1,D)
    wire[:,1:]=wire[:,:-1].copy()
    wire[:,0]=0
    return now,y,wire.reshape(-1,D),v


def local_gradient(op,p,forward):
    now,y,m,v=forward
    z=v@p["h"]
    z+=p["b"]
    z-=z.max(1,keepdims=True)
    np.exp(z,out=z)
    z/=z.sum(1,keepdims=True)
    z[np.arange(len(z)),y]-=1.
    z/=len(y)
    u=(z@p["h"].T)*(1-v*v)
    rhs=np.vstack((op.scatter(now,u.reshape(-1,T,D)),m.T@u))
    read=np.vstack((v.T@z,z.sum(0)))
    return rhs,read


def initial_metric(op,p,forward,reg=.001,outreg=.0001):
    """Initial conditional Fisher blocks. Cross-block curvature is omitted."""
    now,_,m,_=forward
    ids=now.ravel()
    counts=np.bincount(ids,minlength=V)
    order=np.argsort(ids,kind="stable")
    sorted_m=m[order]
    total=op.scatter(now,m.reshape(-1,T,D))
    v=np.tanh(p["e"])
    q=v@p["h"]+p["b"]
    q-=q.max(1,keepdims=True)
    np.exp(q,out=q)
    q/=q.sum(1,keepdims=True)
    A=np.eye((V+D)*D)*reg
    end=np.cumsum(counts)
    for b,(a,z) in enumerate(zip(np.r_[0,end[:-1]],end)):
        if z==a:
            continue
        r=sorted_m[a:z]
        mat=np.empty((D+1,D+1))
        mat[0,0]=z-a
        mat[0,1:]=mat[1:,0]=total[b]
        mat[1:,1:]=r.T@r
        link=(1-v[b]**2)[:,None]*p["h"]
        cur=(link*q[b])@link.T-np.outer(link@q[b],link@q[b])
        ix=np.r_[b*D:(b+1)*D,V*D:(V+D)*D]
        A[np.ix_(ix,ix)]+=np.kron(mat/len(ids),cur)
    enc=cho_factor(A,check_finite=False)
    if not outreg:
        return enc,None
    u=np.column_stack((v,np.ones(V)))
    moments=(u[:,:,None]*u[:,None,:]).reshape(V,-1)
    curvature=q[:,:,None]*(np.eye(V)[None,:,:]-q[:,None,:])
    H=moments.T@(curvature*(counts/len(ids))[:,None,None]).reshape(V,-1)
    H=H.reshape(D+1,D+1,V,V).transpose(0,2,1,3).reshape((D+1)*V,-1).copy()
    H.flat[::len(H)+1]+=outreg
    return enc,cho_factor(H,check_finite=False)


def solve(metric,g):
    return cho_solve(metric,g.ravel(),check_finite=False).reshape(g.shape)


def step(p,metric,grads,eta,out,trust=None):
    d=solve(metric[0],grads[0])
    dh=solve(metric[1],grads[1]) if out else 0
    if trust is not None:
        radius,history=trust
        length=float(np.sqrt(eta**2*np.sum(d*grads[0])+out**2*np.sum(dh*grads[1])))
        shrink=min(1.,radius/max(length,1e-20))
        history.append(length)
        eta*=shrink
        out*=shrink
    p["e"]-=eta*d[:V]
    p["w"]-=eta*d[V:]
    if out:
        p["h"]-=out*dh[:D]
        p["b"]-=out*dh[D:][0]


def run(op,tag,reader,rows,valid,seed,rounds=16,eta=.35,out=0.,reg=.001,outreg=.0001,
        batch=64,record=(),metric_rows=4):
    started=clock()
    p=initialize(rows)
    rng=np.random.default_rng(seed*173)
    starts=rng.permutation(len(rows))
    first=[roll(op,tag,p,rows[starts[j*B:(j+1)*B]]) for j in range(metric_rows)]
    first=tuple(np.concatenate(x) for x in zip(*first))
    metric=initial_metric(op,p,first,reg,outreg if out else None)
    times=[clock()-started]
    trace=[]
    for j in range(rounds):
        if j:
            ix=starts[metric_rows*B+(j-1)*batch:metric_rows*B+j*batch]
            f=roll(op,tag,p,rows[ix])
        else:
            f=first
        grads=local_gradient(op,p,f)
        factor=1.-.8*j/rounds
        step(p,metric,grads,eta*factor,out*factor)
        if j+1 in record:
            at=clock()
            score,_=train.evaluate(op,reader,p,valid)
            trace.append([j+1,round(float(score.mean()),7),round(at-started,5)])
            started+=clock()-at
    times.append(clock()-started)
    score,_=train.evaluate(op,reader,p,valid)
    times.append(clock()-started)
    return p,dict(val=float(score.mean()),trace=trace,times=times)


if __name__=="__main__":
    import json
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    op,tag,reader=mixer("put")
    log=[]
    for eta,out in ((.35,0.),(.4,.2),(.3,.12),(.5,.35),(.5,.08),(.25,.25)):
        p,result=run(op,tag,reader,rows,valid,13,rounds=24,eta=eta,out=out,record=(1,4,8,16))
        print(eta,out,result,flush=True)
        log.append(dict(eta=eta,out=out,**result))
    Path(sys.argv[2]).write_text(json.dumps(log,indent=2)+"\n")
