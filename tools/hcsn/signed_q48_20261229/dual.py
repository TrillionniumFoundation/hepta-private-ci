"""Represent the state and its deviations on a single finite Gaussian space."""
import json,math,random,tempfile
import numpy as np
from .native import load,read,identity,PUBLIC,Signed,need,N,Q
from .plan import S
from .joint import gram
from .contrast import curve
from .centered import materialize

SEED=2026122953


def coordinates(r,t):
    need(0<t and math.isfinite(t) and len(r)==N and 0<r[0] and all(
        a<b and math.isfinite(b) for a,b in zip(r,r[1:])),"ordered positive modes")
    x,w=np.polynomial.legendre.leggauss(24)
    left=0.
    right=min(t,1./r[-1])
    ts=[]
    weights=[]
    while True:
        half=(right-left)/2
        weights.extend(w*half)
        ts.extend(left+half*(1+x))
        if right==t:break
        left,right=right,min(t,2*right)
    root=np.sqrt(weights)
    ts=np.asarray(ts)
    modes=np.exp(-np.outer(ts,r))
    residual=modes[:,:1]*np.expm1(-np.outer(ts,np.asarray(r[1:])-r[0]))
    m=np.column_stack((modes,residual))*root[:,None]
    scales=np.linalg.norm(m,axis=0)
    need(min(scales)>0,"collapsed column")
    basis,tri=np.linalg.qr(m/scales,mode="reduced")
    # Only the factor is needed for inference. The basis and quadrature are test instrumentation.
    return (tri*scales).T,basis,ts,root


def draw(f,rng,n,sigma):
    z=rng.standard_normal((n,f.shape[1]))
    outputs=(z@f.T)*sigma
    state=outputs[:,:N]
    deviations=np.zeros_like(state)
    deviations[:,1:]=outputs[:,N:]
    return state,deviations,z


def case(hia,t,ref,rng,n):
    s=hia.lock
    r=s["rates"]
    rows=s["rows"]
    change=[y-x for x,y in zip(rows[0],rows[-1])]
    f,basis,u,root=coordinates(r,t)
    target=gram(r,t)
    sd=np.sqrt(target.diagonal())
    full,dev=f[:N],f[N:]
    peak=float(np.max(abs(full@full.T-target)/np.outer(sd,sd)))
    consistent=float(max(np.linalg.norm(full[1:]-full[0]-dev,axis=1))/sd[0])
    proj=(np.array(change[1:])/Q)@dev
    value=float(proj@proj)
    err=abs(value/ref-1)
    sigma=.25/math.sqrt(max(1.,t))
    state,delta,z=draw(f,rng,n,sigma)
    # No change weights or reference curves are used to build the joint factor or to sample it.
    col=np.array([curve(r,change,float(x)) for x in u])*root
    truth=basis.T@col
    orth=float(np.linalg.norm(col-basis@truth)/math.sqrt(ref))
    ideal=(z@truth)*sigma
    contrast=materialize(hia,rows,delta,ideal,True)
    active=np.array(rows[-1],dtype=float)/Q
    errors=[]
    for m in state:
        peak_state=max(abs(m))
        e=math.frexp(float(peak_state))[1]-1 if peak_state else 0
        q=[round(float(x)*S) for x in np.ldexp(m,-e)]
        _,obs=hia.read(rows[-1],q)
        y=math.ldexp(obs/S,e)
        expected=math.fsum(float(x)*a for x,a in zip(m,active))
        errors.append(y-expected)
    return dict(dt=t,n=n,latent=f.shape[1],factor_bytes=f.nbytes,nodes=len(u),cov_peak=peak,
                mode_relation=consistent,absolute_reference=ref,variance=value,relative=err,
                oracle_projection_residual=orth,contrast=contrast,
                complete_max_abs=max(map(abs,errors)),complete_rms=float(np.sqrt(np.mean(np.square(errors)))),
                calls=2*contrast["accepted"]+len(errors))


def summary(rows):
    a=[r["contrast"] for r in rows]
    x=dict(n=sum(r["n"] for r in rows),intervals=len(rows),calls=sum(r["calls"] for r in rows),
           peak_bytes=max(r["factor_bytes"] for r in rows),rejected=sum(q["rejected"] for q in a),
           peaks={k:max(r[k] for r in rows) for k in ("cov_peak","mode_relation","relative",
                 "oracle_projection_residual","complete_max_abs","complete_rms")})
    for k in ("raw","rounded"):
        x[k]=dict(relative_rms=max(q[k]["relative_rms"] for q in a),
                  zeros=sum(q[k]["zeros"] for q in a),sign_errors=sum(q[k]["sign_disagreements"] for q in a))
    p=x["peaks"]
    x["pass"]=bool(x["rejected"]==0 and p["cov_peak"]<1e-10 and p["mode_relation"]<1e-10 and p["relative"]<1e-7
                   and p["oracle_projection_residual"]<1e-7 and max(x[k]["relative_rms"] for k in ("raw","rounded"))<1e-3)
    return x


def run():
    first=read(PUBLIC/"CONTRAST.json")["cases"]
    extra=read(PUBLIC/"REF48.json")
    g=random.Random(2026122952)
    need([r["dt"] for r in first]==load()["deltas"] and
         [r["dt"] for r in extra]==[2.**g.uniform(-44.,44.) for _ in range(48)],"frozen times")
    rng=np.random.Generator(np.random.PCG64(SEED))
    with tempfile.TemporaryDirectory() as d:
        hia=Signed(d)
        rows=[case(hia,row["dt"],float(row["decimal"]),rng,n) for group,n in ((first,1024),(extra,128)) for row in group]
    return dict(seed=SEED,primary_digest=identity(PUBLIC/"CONTRAST.json"),
                extra_digest=identity(PUBLIC/"REF48.json"),rows=rows,
                primary=summary(rows[:len(first)]),secondary=summary(rows[len(first):]),all=summary(rows))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
