"""Independent nonlinear rollout and full 128-step derivative checks."""
import json
from local import train, data, np, channels, Path, sys, T, D
from receiver import Receiver


def check(rows,mode="put",linear=True):
    op=Receiver(mode,linear)
    force=channels(mode)[2]
    c0,p0=force(.32)[:2]
    p=train.init(74)
    batch=rows[:2]
    x=p["e"][batch[:,:T]]
    s=np.zeros((2,D))
    k=np.zeros_like(s)
    m=np.zeros_like(s)
    a=np.zeros_like(s)
    al=np.zeros_like(s)
    keys,truth,messages=[],[],[]
    for t in range(T):
        v=np.tanh(x[:,t]+k@p["w"])
        c,r=force(.32+s)[:2]
        run=.65*(r-p0)
        next_s=.62*s+.171*v-.38*(.8*(c-c0)+run-a)
        k=(next_s-op.lag*s-.38*al)/.171
        al=.848*al+op.eta*s
        s=next_s
        a=.848*a+.152*run
        m=.35*m+2.6*s
        keys.append(k)
        truth.append(v)
        messages.append(m)
    v,(k,_,_),_,m=op.forward(x,p["w"])
    error=lambda u,z:float(np.max(np.abs(u-np.stack(z,axis=1))))
    forward=dict(key=error(k,keys),decoder=error(v,truth),wire=error(m,messages))
    _,_,grad=train.loss(op,"decode",p,batch,True)
    fd={}
    rng=np.random.default_rng(74)
    for name,param in p.items():
        direction=rng.normal(size=param.shape)
        direction/=np.linalg.norm(direction)
        eps=2.e-5
        fn=lambda step:train.loss(op,"decode",{**p,name:param+step*direction},batch)[0].mean()
        fd[name]=float(abs((fn(eps)-fn(-eps))/(2*eps)-np.sum(direction*grad[name])))
    pert=batch.copy()
    pert[:,63:]=(pert[:,63:]+1)%train.V
    prefix=lambda rows:train.logits(op,"decode",p,rows)[0].reshape(-1,T,train.V)[:,:63]
    future=float(np.max(np.abs(prefix(batch)-prefix(pert))))
    if future or max(fd.values())>1e-8 or max(forward.values())>1e-8:
        raise ArithmeticError((future,fd,forward))
    return dict(forward=forward,finite_difference=fd,future=future,lag=op.lag,eta=op.eta)


if __name__=="__main__":
    x,_,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    print(json.dumps(dict(put=check(rows),two_hits=check(rows,"two_hits"),
                          fixed=check(rows,linear=False)),indent=2,allow_nan=False))
