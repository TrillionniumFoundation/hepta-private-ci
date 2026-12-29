"""Finite-step impulse port driven by one Brownian motion, with a bounded signed HIA readout."""
import math,json,tempfile
from decimal import Decimal,localcontext
from hashlib import sha256
import sys
import numpy as np
from .native import Signed,load,D,N,BIAS,Q,need,PREFIX
from .plan import S


def gram(rates,dt):
    r=np.asarray(rates,dtype=np.float64)
    need(r.ndim==1 and r.size>0 and bool(np.isfinite(r).all()) and min(r)>0,"rates")
    need(math.isfinite(dt) and dt>=0,"interval")
    with np.errstate(over="raise",invalid="raise"):
        k=np.add.outer(r,r)
        return -np.expm1(-k*dt)/k


def factor(rates,dt,cut):
    need(0<cut<1 and math.isfinite(cut),"relative cutoff")
    g=gram(rates,dt)
    if dt==0:
        return np.zeros((len(rates),0)),dict(rank=0,minimum=0.,max_standardized_entry_error=0.)
    diag=np.sqrt(np.diag(g))
    need(min(diag)>0 and bool(np.isfinite(diag).all()),"normalization")
    a=g/np.outer(diag,diag)
    val,u=np.linalg.eigh((a+a.T)*0.5)
    need(val[-1]>0 and val[0]>=-val[-1]*cut,"inconsistent negative eigenvalue")
    keep=val>cut*val[-1]
    b=u[:,keep]*np.sqrt(val[keep])
    f=diag[:,None]*b
    error=(f@f.T-g)/np.outer(diag,diag)
    peak=float(np.max(np.abs(error)))
    need(peak<1e-10,"factor target")
    return f,dict(rank=int(keep.sum()),minimum=float(val[0]),largest=float(val[-1]),
                   max_standardized_entry_error=peak,
                   discarded_spectral_peak=float(np.max(np.abs(val[~keep]),initial=0.)))


def scalar(a,b,dt):
    with localcontext() as ctx:
        ctx.prec=75
        k=Decimal.from_float(float(a))+Decimal.from_float(float(b))
        z=k*Decimal.from_float(float(dt))
        # exp(-180) < 1e-78, negligible in 75 digits relative to unity.
        return float((1-((-z).exp() if z<180 else Decimal(0)))/k)


def branches(r,dt,f,co,mc,rng):
    g=gram(r,dt)
    diagonal=np.sqrt(g.diagonal())
    v=np.einsum("ij,jk,ik->i",co,g,co)
    independent=np.sum((co*diagonal)**2,axis=1)
    shared=(co@diagonal)**2
    paired=co@f
    projected=np.sum(paired**2,axis=1)
    need(np.all(independent<=v*(1+1e-13)) and np.all(shared>=v*(1-1e-13)),"covariance order")
    # Both coefficient rows use the same draws. Do not subtract two independent realizations.
    zs=rng.standard_normal((mc,paired.shape[1]))
    ms=zs@paired.T
    estimate=(ms**2).mean(axis=0)
    contrast=co[1]-co[0]
    ref=float(contrast@g@contrast)
    res=[]
    for i,name in enumerate(("baseline","positive")):
        res.append(dict(row=name,variance=float(v[i]),factor_relative_error=float(projected[i]/v[i]-1),
                        independent_ratio=float(independent[i]/v[i]),one_normal_ratio=float(shared[i]/v[i]),
                        sampled_second_moment=float(estimate[i]),standard_errors=float((estimate[i]/v[i]-1)*math.sqrt(mc/2))))
    return dict(outputs=res,sampled_edit_second_moment=float(np.mean((ms[:,1]-ms[:,0])**2)),
                contrast_variance_f64=ref,contrast_factor_norm_squared=float(np.sum((paired[1]-paired[0])**2)))


def suite(config):
    cut=config["eigen_cut"]
    r=np.array(config["rates"])
    dt=config["deltas"]
    co=np.array([config["rows"][i] for i in (0,8)],dtype=float)/Q
    c=0
    for fields in [([],1),([0],1),([-1],1),([math.inf],1),([math.nan],1),([1],-1),([1],math.inf),([1],math.nan)]:
        try:factor(*fields,cut)
        except ValueError:c+=1
    need(c==8,"invalid")
    for rates,t,k in [([1,1,1],1,1),([1,1,2],1,2),([1],2,1),(r,0,0)]:
        f,meta=factor(rates,t,cut)
        need(meta["rank"]==k and np.max(abs(f@f.T-gram(rates,t)))<1e-10,"degeneracy")
    factors=[]
    result=[]
    rng=np.random.default_rng(config["seed"])
    for t in dt:
        f,m=factor(r,t,cut)
        f2,_=factor(r,t/2,cut)
        g=gram(r,t)
        idx=range(0,N,15)
        pmax=max(abs(g[i,j]/scalar(r[i],r[j],t)-1.) for i in idx for j in idx if i<=j)
        need(pmax<1e-13,"decimal pair")
        h=f2*np.exp(-r*t/2)[:,None]
        merged=h@h.T+f2@f2.T
        diag=np.sqrt(np.diag(g))
        gap=float(np.max(abs(merged-f@f.T)/np.outer(diag,diag)))
        need(gap<2e-10,"composition")
        result.append(dict(dt=t,decimal_peak=float(pmax),composed=gap,**m,
                           **branches(r,t,f,co,config["mc_pairs"],rng)))
        factors.append((np.exp(-r*t),f))
    return dict(rows=result,degenerate=4,rejections=c,decimal_pairs=len(dt)*66,mc_per_dt=config["mc_pairs"]),factors


def step(x,scale,item,draw):
    a,f=item
    need(math.isfinite(scale),"diffusion")
    out=x*a+scale*(f@draw)
    need(bool(np.isfinite(out).all()),"finite")
    return out


def walk(engine,factors,feedback):
    config=engine.lock
    rng=np.random.default_rng(config["seed"]+1)
    stride=config["steps"]//8
    schedule=config["rows"]
    row=tuple(schedule[0])
    high=raw=reject=accepted=0
    total=0.
    norm=peak=0.
    last=0.
    state=np.zeros(N)
    digest=sha256()
    for i in range(config["steps"]):
        if i%stride==0:
            row=engine.transition(row,schedule[1+i//stride])
        j=i%len(factors)
        dt=config["deltas"][j]
        scale=0.25/math.sqrt(max(1.,dt))
        if feedback:
            scale/=1+abs(last)
        item=factors[j]
        eps=rng.standard_normal(item[1].shape[1])
        state=step(state,scale,item,eps)
        norm=max(norm,float(np.max(np.abs(state))))
        if np.max(abs(state))>D/S:
            reject+=1
            if feedback:
                break
            continue
        h=[round(float(t)*S) for t in state]
        high=max(high,max(map(abs,h)))
        num,value=engine.read(row,h)
        last=value/S
        truth=math.fsum(x*float(y)/Q for x,y in zip(row,state))
        peak=max(peak,abs(last-truth))
        raw=max(raw,abs(num-Q*value))
        digest.update(num.to_bytes(16,"little",signed=True)+value.to_bytes(16,"little",signed=True))
        total+=last**2
        accepted+=1
    need(raw<=Q//2,"integer residual")
    return dict(feedback=feedback,accepted=accepted,rejected=reject,requested=config["steps"],
                first_rejection_ends_path=feedback,peak_absolute_state=norm,peak_q61_abs=high,
                max_abs_vs_float=peak,max_abs_integer_residual=raw,sum_square=total,digest=digest.hexdigest())


def run():
    m=load()
    report,factors=suite(m)
    with tempfile.TemporaryDirectory() as d:
        engine=Signed(d)
        paths=[walk(engine,factors,f) for f in (False,True)]
    return dict(lock=PREFIX,environment=dict(python=sys.version.split()[0],numpy=np.__version__),
                report=report,paths=paths,read_core=engine.read_info["core_sha256"])


if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
