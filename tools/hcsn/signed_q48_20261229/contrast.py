"""Follow-up. Compute the variance of an edit with a zero-total signed weight difference."""
from decimal import Decimal as Dec, localcontext
from math import exp,expm1,fsum,isfinite
import json
import numpy as np
from .native import Q,N,load,read,PUBLIC,need,identity


def reference(r,change,dt,prec):
    with localcontext() as ctx:
        ctx.prec=prec
        use=[(Dec.from_float(a),Dec(z)) for a,z in zip(r,change,strict=True) if z!=0]
        out=Dec(0)
        t=Dec.from_float(dt)
        for i,(a,x) in enumerate(use):
            for j in range(i+1):
                b,y=use[j]
                u=(a+b)*t
                tail=(-u).exp() if u<3*prec else Dec(0)
                out+=x*y*(1-tail)*(1 if j==i else 2)/(a+b)
        return out/Dec(Q*Q)


def curve(r,change,t):
    # Use zero total before integration to remove the dominant constant.
    if r[len(r)//2]*t<=1:
        return fsum(w*expm1(-a*t) for a,w in zip(r,change) if w)/Q
    return fsum(w*exp(-a*t) for a,w in zip(r,change) if w)/Q


def integral(r,change,dt,order):
    need(len(r)==len(change)==N and sum(change)==0 and all(type(x) is int for x in change),"zero mass")
    need(isfinite(dt) and dt>=0 and all(0<a and isfinite(a) for a in r),"domain")
    need(all(x<=y for x,y in zip(r,r[1:])),"rate order")
    if dt==0:return 0.
    x,w=np.polynomial.legendre.leggauss(order)
    start=0.
    end=min(1/r[-1],dt)
    terms=[]
    while True:
        half=(end-start)/2
        mid=start+half
        for p,q in zip(x,w):
            value=curve(r,change,mid+float(p)*half)
            terms.append((float(q)*half)*(value*value))
        if end>=dt:break
        start,end=end,min(dt,end*2)
    return fsum(terms)


def analyze():
    j=load()
    r=j["rates"]
    dz=[b-a for a,b in zip(j["rows"][0],j["rows"][-1])]
    raw_file=PUBLIC/"JOINT.json"
    src=read(raw_file)["report"]["rows"]
    need(len(src)==15 and [x["dt"] for x in src]==j["deltas"],"cover")
    result=[]
    for row in src:
        dt=row["dt"]
        ref=reference(r,dz,dt,105)
        low=reference(r,dz,dt,75)
        need(ref>0 and float(low)==float(ref),"stability")
        base=float(ref)
        cur=dict(dt=dt,decimal=str(ref),decimal_relative_gap=float(abs(low-ref)/ref))
        errors={"direct":row["contrast_variance_f64"],"truncated":row["contrast_factor_norm_squared"],
                "paired_mc":row["sampled_edit_second_moment"],"integrated12":integral(r,dz,dt,12),
                "integrated24":integral(r,dz,dt,24)}
        cur["estimates"]=errors
        cur["relative"]={k:abs(x/base-1) for k,x in errors.items()}
        result.append(cur)
    return dict(source=identity(raw_file),cases=result,largest_relative={k:max(x["relative"][k] for x in result)
                            for k in errors},target=1e-7,pass24=all(x["relative"]["integrated24"]<1e-7 for x in result))


if __name__=="__main__":
    print(json.dumps(analyze(),indent=2,allow_nan=False))
