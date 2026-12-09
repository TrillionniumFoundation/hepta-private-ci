"""A posteriori global certificate using the observed quadratic curvature."""
import json
from pathlib import Path
import sys
from fractions import Fraction as F
from certify import harmonic_transform,inverse,risk
from empirical_kernel import INVERSE_ERROR,RISK_ERROR


def load_model(path):
    rec=json.loads(path.read_bytes())
    return {"p":F(rec["p"]),"r":tuple(map(F,rec["r"])),"z":tuple(tuple(map(F,p)) for p in rec["z"])}


def gradient(m,point):
    x,y=point
    _,a,b,d,e,f=m["r"]
    prob=(1-m["p"],m["p"])
    slope=tuple(r-l for l,r in m["z"])
    at=tuple(lo+t*ds for (lo,_),t,ds in zip(m["z"],point,slope))
    inner=sum(p*harmonic_transform(z,F(1,4)) for p,z in zip(prob,at))
    scaling=1/(1+inner/8)**2
    dw=tuple(scaling*p*ds/(1+z/4)**2 for p,ds,z in zip(prob,slope,at))
    return (a+2*d*x+e*y+dw[0], b+e*x+2*f*y+dw[1])


def curvature(m):
    p1=m["p"]
    prob=(1-p1,p1)
    slopes=tuple(r-l for l,r in m["z"])
    k=F(1,4)*sum((p*dz)**2 for p,dz in zip(prob,slopes))+F(1,2)*max(p*dz**2 for p,dz in zip(prob,slopes))
    _,_,_,d,e,f=m["r"]
    aa,bb=2*d-k,2*f-k
    det=aa*bb-e**2
    assert aa>0 and bb>0 and det>0
    return {"negative_W_curvature_norm_upper":str(k),"schur_determinant_lower":str(det),"strong_convexity_lower":str(det/(aa+bb))}


def on_line(m,start,move):
    def point(t): return tuple(a+t*d for a,d in zip(start,move))
    def directional(t): return sum(a*b for a,b in zip(gradient(m,point(t)),move))
    if directional(F(0))>=0:t=F(0)
    elif directional(F(1))<=0:t=F(1)
    else:
        lo,hi=F(0),F(1)
        for _ in range(52):
            middle=(lo+hi)/2
            if directional(middle)<=0:lo=middle
            else:hi=middle
        t=(lo+hi)/2
    return tuple(F(round(v*(1<<48)),1<<48) for v in point(t))


def certify(m,static):
    if static:
        lines=[((0,0),(1,1))]
    else:
        lines=[((0,0),(1,0)),((0,1),(1,0)),((0,0),(0,1)),((1,0),(0,1))]
    pts=[on_line(m,p,d) for p,d in lines]
    point=min(pts,key=lambda v:inverse(m,v)+risk(m,v))
    grad=gradient(m,point)
    if static:
        corner=(F(int(sum(grad)<0)),)*2
    else:corner=tuple(F(int(v<0)) for v in grad)
    gap=sum(g*(a-b) for g,a,b in zip(grad,point,corner))
    assert gap>=0
    j=inverse(m,point)+risk(m,point)
    delta=INVERSE_ERROR+RISK_ERROR
    return {"point":list(map(str,point)),"upper":str(j+delta),"lower":str(j-gap-delta),
            "gap_upper":float(gap+2*delta),"objective":float(j),
            "numerical_objective_error_upper":str(delta),"linear_minimizer":list(map(str,corner))}


if __name__=="__main__":
    base=Path(sys.argv[1]);out=Path(sys.argv[2]);result={}
    for fold in ("fit","test"):
        m=load_model(base/f"{fold}-coefficients.json")
        cs=curvature(m)
        fb,st=certify(m,False),certify(m,True)
        assert max(fb["gap_upper"],st["gap_upper"])<2.1e-14
        advantage=(F(st["lower"])-F(fb["upper"]),F(st["upper"])-F(fb["lower"]))
        assert advantage[0]>0
        result[fold]={"curvature":cs,"feedback":fb,"static":st,"global_advantage_interval":list(map(str,advantage)),"display":list(map(float,advantage))}
    out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n");print({fold:[x["feedback"]["gap_upper"],x["static"]["gap_upper"],x["display"]] for fold,x in result.items()})
