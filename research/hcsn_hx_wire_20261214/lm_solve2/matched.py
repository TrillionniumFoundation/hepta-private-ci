"""Re-test a validation-selected forward update against BPTT with the same schedule."""
from local import train, data, Path, sys, B, T, np, clock, initialize, roll
from bench import signature, wall, score, bp
from receiver import Receiver
from delayed import solve, shifted
from scipy.special import logsumexp
import json


def full(op,rows,seed,n,b,rate,depth,scale,reader='decode'):
    p=initialize(rows)
    ix=np.random.default_rng(seed*173).permutation(len(rows))[:n*b].reshape(n,b)
    first,second=[{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    for step,index in enumerate(ix,1):
        _,_,grad=train.loss(op,reader,p,rows[index],True)
        old={k:v.copy() for k,v in p.items()}
        train.update(p,grad,first,second,step,n)
        factor=rate*min(1.,step/12)/min(1.,step/32)
        for k in p:
            p[k][:]=old[k]+factor*(p[k]-old[k])
    return p


def surrogate_check(op,rows,depth,scale):
    p=train.init(83)
    rng=np.random.default_rng(99)
    sample=rows[:4]
    f=roll(op,"equal",p,sample,True)
    ids,y,m,v=f
    g=shifted(op,p,f,depth,scale)
    _,_,bp_grad=train.loss(op,"decode",p,sample,True)
    d={k:rng.normal(size=x.shape) for k,x in p.items()}
    for k in d:
        d[k]/=np.linalg.norm(d[k])
    pre=p["e"][ids.ravel()]+m@p["w"]
    dpre=(d["e"][ids.ravel()]+m@d["w"]).reshape(len(sample),T,-1)
    total=dpre.copy()
    for lag in range(1,depth+1):
        total[:,lag:]+=dpre[:,:-lag]@np.linalg.matrix_power(scale*p["w"],lag)

    def value(step):
        z=np.tanh(pre+step*total.reshape(pre.shape))@(p["h"]+step*d["h"])+p["b"]+step*d["b"]
        return float(np.mean(logsumexp(z,axis=1)-z[np.arange(len(y)),y]))

    eps=2.e-5
    fd=(value(eps)-value(-eps))/(2*eps)
    error=float(abs(fd-sum((d[k]*g[k]).sum() for k in d)))
    gap=float(np.linalg.norm(g["w"]-bp_grad["w"]))
    if error>1e-8 or gap<1e-7:
        raise ValueError((error,gap))
    return dict(local_surrogate_abs_error=error,full_bp_w_difference=gap)


def main(corpus,folder,output):
    grid=[]
    for name in ("delayed_val","delayed_scale"):
        grid.extend(json.loads((folder/(name+".json")).read_text()))
    cfg=min(grid,key=lambda r:r["val"])["settings"]
    x,valid,test,parts=train.read(corpus)
    rows=data.windows(x)
    op=Receiver()
    verification=surrogate_check(op,rows,*cfg[-2:])
    result=dict(hash=data.HASH,sizes=parts,test_n=len(test)*T,
                config=cfg,derivative=verification,rows=[])
    pairs=("lag","matched","fast","instant")
    for i,seed in enumerate(train.SEEDS):
        order=pairs[i:]+pairs[:i]
        line=dict(seed=seed,order=order)
        for method in order:
            if method=="fast":
                r=bp(op,"decode",x,rows,valid,test,seed,False,12.)
            else:
                choice=cfg if method!="instant" else cfg[:3]+[0,0.]
                fn=full if method=="matched" else solve
                cpu,start=clock(),wall()
                p=fn(op,rows,seed,*choice)
                r=score(op,"decode",p,valid,test,cpu,start)
                n,b=cfg[:2]
                ix=np.random.default_rng(seed*173).permutation(len(rows))[:n*b]
                r.update(signature=signature(ix),targets=n*b*T)
            print(seed,method,r["valid"],r["test"],r["cpu_s"],r["wall_s"],flush=True)
            line[method]=r
        result["rows"].append(line)
        tmp=output.with_suffix(".part")
        tmp.write_text(json.dumps(result,allow_nan=False,indent=2)+"\n")
        tmp.replace(output)


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
