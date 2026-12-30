"""Exact Hamming counts, a rational envelope and an ideal floating comparison. No model reads."""
from fractions import Fraction as F
from math import factorial
import json,sys
from pathlib import Path
import numpy as np
if __package__:
    from . import hia_wide as w
else:
    import hia_wide as w

need=w.need


def envelope(n,close):
    # dt=21/40, lambda_B=3/4. B lies in [1/3,2/3].
    low=lambda x:1-x+x*x/2-x**3/6
    need(low(F(63,160))>F(2,3) and low(F(33,40))>F(21,50),"negative exponent bounds")
    d=F(9,16)*F(73,40)*F(21,50)
    need(d<F(1,2) and F(1,3)+d/3-F(3,8)>F(1,10),"diagonal lower bound")
    e=160000
    need(sum(F(12**k,factorial(k)) for k in range(25))>e,"positive exponent bound")
    need(F(7,24)/(F(1,10)*F(e-1,e))<3,"response ratio")
    bound=36*(F(close,e)+F(n-1-close,e*e))
    need(bound<F(1,4),"ideal threshold")
    return bound


def summary():
    # Evaluate all monomials on 32 binary inputs, then exploit row-code XOR closure.
    x=np.arange(32)
    mono=[np.ones_like(x)]+[(x>>j)&1 for j in range(5)]
    mono+=[mono[1]*mono[j] for j in (2,3,4,5)]
    mono.extend([mono[2]*mono[3],mono[2]*mono[4]])
    signs=np.ones((4096,32),dtype="i1")
    for bit,column in enumerate(mono):
        signs[((np.arange(4096)>>bit)&1)==1]*=(1-2*column).astype("i1")
    rho32=signs.sum(axis=1)
    levels=np.unique(rho32)
    need(levels.tolist()==[-32,-16,-8,0,8,16,32] and (rho32==32).sum()==1,"weight spectrum")
    radius=levels.astype(float)/32
    b=w.m.c.r.flow(.55*radius[:,None,None],np.zeros((7,1,1)))[:,0,0]
    u=w.m.c.r.sigmoid(48*radius-36)*(b-.375)
    ratio=u/u[-1]
    need(np.all(ratio>0),"floating sign")
    lookup=ratio[np.searchsorted(levels,rho32)]
    lookup[0]=0.
    stages={}
    for n in (1017,2041,2553,4096):
        if n<4096:
            actual=w.codes(n) if n>1017 else w.m.codes(n)
            need(np.array_equal(signs[:n]/np.sqrt(32.),actual),"actual prefix")
        max8=0
        worst=0.
        for first in range(0,n,128):
            indices=np.arange(first,min(first+128,n))[:,None]^np.arange(n)[None,:]
            max8=max(max8,int((rho32[indices]==16).sum(axis=1).max()))
            worst=max(worst,float(abs(lookup[indices]).sum(axis=1).max()))
        bound=envelope(n,max8)
        need(12*worst<float(bound),"envelope")
        stages[str(n)]=dict(max_at_distance8=max8,envelope_fraction=str(bound),
            rational_bound=float(bound),ideal_floating_12=12*worst,
            physical_scope={1017:"legacy",2041:"0.5B",2553:"1B",4096:"code_only"}[n])
    return dict(stages=stages,dot_times_32=levels.tolist(),ideal_activation_ratio=ratio.tolist())


def conditional(data):
    # Forward-error envelope conditioned on the same pre-matmul excitation vectors,
    # finite conventional FP32-or-better dot products, and the reduction assumptions in the report.
    d=data["width"]
    field=data["field"]
    need((d,data["layers"])==w.SCALES[data["scale"]] and field["n"]==d-7,"profile")
    # Both projection factors are <= .18. The two input-projection paths cancel exactly in R.
    need(F(2*d,64*(d-7))<F(179,1000)**2 and F(1,32)<F(179,1000)**2,"projection")
    need(32*F(18,100)**2<F(104,100),"input dot")
    k=2*d+128
    gamma=F(k,2**24-k)
    u=F.from_float(field["unit"])
    # 1e-9 is slack for the reported FP64 norm of the measured operator.
    e=F.from_float(field["row_error"])+F(1,10**9)
    need(u>F(1,10) and 0<e<F(1,1000),"field")
    bound=12*e+gamma*(12*(1+e)+2*F(104,100)/u)+F(1,10**20)
    need(bound<F(1,4) and max(data["records"][tag]["error"] for tag in
        ("parent","child","sibling","stress"))<float(bound),"conditional bound")
    return dict(path_factor_budget=k,gamma=float(gamma),conditional_absolute=float(bound))


if __name__=="__main__":
    values=summary()
    for arg in sys.argv[1:]:
        data=json.loads(Path(arg).read_bytes())
        values["stages"][str(data["width"]-7)]["fixed_activation_f32"]=conditional(data)
    print(json.dumps(values,indent=2,sort_keys=True,allow_nan=False))
