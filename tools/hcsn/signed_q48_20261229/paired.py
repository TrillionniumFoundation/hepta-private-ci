"""Augment the shared-noise Gram factor with a separately represented signed edit."""
import json
import math
import tempfile
import numpy as np
from .joint import gram
from .contrast import curve
from .native import load,read,identity,PUBLIC,Signed,need,Q,N,D
from .plan import S

SEED=2026122950
REF="CONTRAST.json"
SAMPLES=32768
CHECK=1024


def build_pair(rates,change,t):
    need(len(rates)==len(change)==N and sum(change)==0 and all(type(i) is int for i in change),"edit")
    need(any(change) and all(0<x and math.isfinite(x) for x in rates),"rates")
    need(all(a<b for a,b in zip(rates,rates[1:])) and 0<t and math.isfinite(t),"order")
    x,w=np.polynomial.legendre.leggauss(24)
    prev=0.
    stop=min(t,1/rates[-1])
    us=[]
    weights=[]
    while True:
        half=(stop-prev)/2
        us.extend(prev+half+half*x)
        weights.extend(half*w)
        if stop>=t:break
        prev,stop=stop,min(stop*2,t)
    diff=np.array([curve(rates,change,float(u)) for u in us])
    modes=np.exp(-np.outer(us,rates))
    joint=np.column_stack([diff,modes])*np.sqrt(weights)[:,None]
    target=np.linalg.norm(joint,axis=0)
    need(bool(np.isfinite(target).all()) and min(target)>0,"nonzero columns")
    # Never recover the contrast as the difference between two rounded matrix products.
    tri=np.linalg.qr(joint/target,mode='r')
    return (tri*target).T,len(us)


def scores(x,ideal):
    error=x-ideal
    return dict(zeros=int(np.sum(x==0)),mse=float(np.mean(error**2)),
                relative_rms=float(np.linalg.norm(error)/np.linalg.norm(ideal)),
                peak_abs=float(np.max(abs(error))),
                sign_disagreements=int(np.sum(np.sign(x)!=np.sign(ideal))))


def compare(hia,rng,coefficients,dt,ref):
    a,b=coefficients[0],coefficients[-1]
    diff=[y-x for x,y in zip(a,b)]
    r=hia.lock["rates"]
    factor,n=build_pair(r,diff,dt)
    expect=gram(r,dt)
    cond=np.sqrt(expect.diagonal())
    cov=factor[1:]@factor[1:].T
    peak=float(np.max(np.abs(cov-expect)/np.outer(cond,cond)))
    estimate=float(factor[0]@factor[0])
    relative=abs(estimate/ref-1)
    corr=factor[0]@factor[1:].T/(math.sqrt(ref)*cond)
    draw=rng.standard_normal((SAMPLES,factor.shape[1]))
    paired=draw@factor[0]
    ms=float(np.mean(paired**2))
    scale=.25/math.sqrt(max(1.,dt))
    modes=(draw[:CHECK]@factor[1:].T)*scale
    ideal=[]
    raw=[]
    rounded=[]
    rejection=0
    for y,x in zip(paired[:CHECK],modes):
        if np.max(np.abs(x))>D/S:
            rejection+=1
            continue
        h=[round(float(v)*S) for v in x]
        u,old=hia.read(a,h)
        v,new=hia.read(b,h)
        raw.append((v-u)/(Q*S))
        rounded.append((new-old)/S)
        ideal.append(y*scale)
    need(len(raw)>0,"no representable states")
    raw,rounded,ideal=map(np.asarray,(raw,rounded,ideal))
    # This bound uses exact real values of the simulated (already F64) modes.
    # It does not cover floating point projection error or the independent contrast column.
    norm=sum(map(abs,diff))/Q
    radius=norm/(2*S)
    return dict(dt=dt,quadrature_nodes=n,noise_columns=factor.shape[1],cov_peak=peak,
                analytic=ref,contrast_error=relative,sampled_second_moment=ms,
                standard_errors=(ms/ref-1)*math.sqrt(SAMPLES/2),peak_abs_correlation=float(np.max(abs(corr))),
                conditional_sigma=scale,accepted=len(raw),rejected=rejection,
                raw=scores(raw,ideal),rounded=scores(rounded,ideal),
                raw_ambiguity_radius=radius,rounded_ambiguity_radius=radius+1/S,
                uncertain_raw=int(np.sum(np.abs(raw)<=radius)),
                uncertain_rounded=int(np.sum(np.abs(rounded)<=radius+1/S)),
                passed=bool(peak<1e-10 and relative<1e-7))


def run():
    f=PUBLIC/REF
    v=read(f)
    need(v["source"]==identity(PUBLIC/"JOINT.json") and v["pass24"],"contrast basis")
    spec=load()
    need([t["dt"] for t in v["cases"]]==spec["deltas"],"dt")
    rng=np.random.Generator(np.random.PCG64(SEED))
    with tempfile.TemporaryDirectory() as d:
        hia=Signed(d)
        rows=[compare(hia,rng,spec["rows"],float(t["dt"]),float(t["decimal"])) for t in v["cases"]]
    return dict(seed=SEED,mc_each=SAMPLES,checked_each=CHECK,ref_sha=identity(f),numpy=np.__version__,
                rows=rows,accepted=sum(t["accepted"] for t in rows),rejected=sum(t["rejected"] for t in rows),
                hia_calls=sum(t["accepted"]*2 for t in rows),raw_zeros=sum(t["raw"]["zeros"] for t in rows),
                rounded_zeros=sum(t["rounded"]["zeros"] for t in rows),peak_cov=max(t["cov_peak"] for t in rows),
                peak_relative=max(t["contrast_error"] for t in rows),passed=all(t["passed"] for t in rows))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
