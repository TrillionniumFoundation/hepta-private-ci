"""Keep a common scalar separate from shared, power-of-two rescaled Q61 residuals."""
import json
import math
import tempfile
import numpy as np
from .native import Signed,load,read,identity,PUBLIC,need,Q,D
from .joint import gram
from .contrast import curve
from .paired import SEED,SAMPLES,CHECK,REF,build_pair,scores
from .plan import S


def centered(r,diff,t):
    x,w=np.polynomial.legendre.leggauss(24)
    prev=0.
    stop=min(t,1/r[-1])
    us=[]
    weights=[]
    while True:
        half=(stop-prev)/2
        us.extend(prev+half+half*x)
        weights.extend(half*w)
        if stop>=t:break
        prev,stop=stop,min(t,stop*2)
    base=np.exp(-np.array(us)*r[0])
    relative=base[:,None]*np.expm1(-np.outer(us,np.asarray(r[1:])-r[0]))
    table=np.column_stack((base,relative))
    check=np.array([curve(r,diff,float(u)) for u in us])

    def compress(v):
        v=v*np.sqrt(weights)[:,None]
        norm=np.linalg.norm(v,axis=0)
        need(min(norm)>0,"degenerate")
        return (np.linalg.qr(v/norm,mode='r')*norm).T

    # Only this copy is used for the no-reference certificate.
    independent=compress(table)
    # The first column facilitates the paired comparison. It never enters the HIA input.
    paired=compress(np.column_stack((check,table)))
    return independent,paired


def verify(f,r,t,diff,ref):
    full=f.copy()
    full[1:]+=f[0]
    expected=gram(r,t)
    sd=np.sqrt(expected.diagonal())
    cov=float(np.max(abs(full@full.T-expected)/np.outer(sd,sd)))
    v=(np.asarray(diff[1:])/Q)@f[1:]
    var=float(v@v)
    return dict(cov_peak=cov,variance=var,relative=abs(var/ref-1))


def materialize(hia,rows,values,ideal,scaled):
    raw=[]
    rounded=[]
    reference=[]
    exponents=[]
    outside=0
    for v,y in zip(values,ideal):
        m=float(np.max(abs(v)))
        k=math.frexp(m)[1]-1 if m and scaled else 0
        z=np.ldexp(v,-k)
        if np.max(abs(z))>D/S:
            outside+=1
            continue
        if scaled and m:need(1<=np.max(abs(z))<2,"scale")
        h=[round(float(x)*S) for x in z]
        a,x=hia.read(rows[0],h)
        b,u=hia.read(rows[-1],h)
        raw.append(math.ldexp((b-a)/(Q*S),k))
        rounded.append(math.ldexp((u-x)/S,k))
        exponents.append(k)
        reference.append(y)
    truth=np.asarray(reference)
    return dict(accepted=len(raw),rejected=outside,low=min(exponents),high=max(exponents),
                raw=scores(np.asarray(raw),truth),rounded=scores(np.asarray(rounded),truth))


def run():
    spec=load()
    r=spec["rates"]
    rows=spec["rows"]
    dz=[y-x for x,y in zip(rows[0],rows[-1])]
    need(sum(dz)==0 and all(a<b for a,b in zip(r,r[1:])),"basis")
    c=read(PUBLIC/REF)["cases"]
    previous=read(PUBLIC/"PAIRED.json")
    rng=np.random.Generator(np.random.PCG64(SEED))
    results=[]
    with tempfile.TemporaryDirectory() as d:
        hia=Signed(d)
        for t,co,old in zip(spec["deltas"],c,previous["rows"],strict=True):
            need(t==co["dt"]==old["dt"],"paired")
            truth=float(co["decimal"])
            orig,_=build_pair(r,dz,t)
            blind,aug=centered(r,dz,t)
            need(aug.shape==orig.shape,"width")
            draws=rng.standard_normal((SAMPLES,orig.shape[1]))[:CHECK]
            scale=.25/math.sqrt(max(1.,t))
            absolute=(draws@orig[1:].T)*scale
            basis=(draws@aug[1:].T)*scale
            center=basis[:,0].copy()
            basis[:,0]=0.
            checked=(draws@orig[0])*scale
            need(np.array_equal(orig[0],aug[0]),"same reference")
            report=dict(dt=t,independent=verify(blind,r,t,dz,truth),augmented=verify(aug[1:],r,t,dz,truth),
                        peak_reconstructed=float(np.max(np.abs(center[:,None]+basis))))
            for name,v,scaled in (("original",absolute,False),("scale",absolute,True),
                                   ("center",basis,False),("both",basis,True)):
                report[name]=materialize(hia,rows,v,checked,scaled)
            need(all(old[k]==report["original"][k] for k in ("raw","rounded")),"first experiment changed")
            results.append(report)
    names=("original","scale","center","both")
    summary={}
    for name in names:
        methods={}
        for k in ("raw","rounded"):
            a=[s[name][k] for s in results]
            methods[k]=dict(worst_rms=max(x["relative_rms"] for x in a),zeros=sum(x["zeros"] for x in a),
                            sign_disagreements=sum(x["sign_disagreements"] for x in a))
        summary[name]=dict(**methods,rejected=sum(u[name]["rejected"] for u in results))
    calls=2*sum(u[m]["accepted"] for u in results for m in names)
    ok=all(q[k]["cov_peak"]<1e-10 and q[k]["relative"]<1e-7
           for q in results for k in ("independent","augmented"))
    return dict(source_sha=identity(PUBLIC/"PAIRED.json"),cases=results,comparisons=summary,hia_calls=calls,
                checks=dict(cov_and_variance=ok,
                            raw=summary["both"]["raw"]["worst_rms"]<1e-3,
                            rounded=summary["both"]["rounded"]["worst_rms"]<1e-3))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
