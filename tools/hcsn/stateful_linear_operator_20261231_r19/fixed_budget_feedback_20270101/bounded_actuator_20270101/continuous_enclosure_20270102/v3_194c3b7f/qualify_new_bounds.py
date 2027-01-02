"""Finite checks of new enclosure helpers; not a continuous-policy qualification."""
import hashlib
import json
import resource
import sys
import traceback
from fractions import Fraction as F
from pathlib import Path
import mpmath as mp
import exact_cell_bounds as C
import continuous_panel_support as S
import rigorous_weight_bounds as W
P=Path(__file__).resolve().parent
checks=[]

def add(name,condition,detail=None):
    checks.append(dict(name=name,passed=bool(condition),detail=detail))

def evaluate(poly,t,x):
    return sum((v*t**i*x**j for (i,j),v in poly.items()),F(0))

def ident(path):
    raw=path.read_bytes()
    return dict(name=path.name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
        git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())

def run():
    resource.setrlimit(resource.RLIMIT_CPU,(15,15))
    mp.mp.dps=100
    rectangles=[(F(0),F(1,2),F(0),F(1,4)),
                (F(1,3),F(5,6),F(1,5),F(4,5)),
                (F(0),F(1),F(3,4),F(1))]
    points=[(a,b) for a in [F(0),F(1,3),F(1)] for b in [F(0),F(2,5),F(1)]]
    for n in range(4):
        rows=[[F((-1)**(i+j+n)*(i+1)*(j+1+n),i+j+2)
               for j in range(4)] for i in range(4)]
        original=C.polynomial(rows)
        for ri,(a,b,c,d) in enumerate(rectangles):
            restricted=C.polynomial(S.restrict_cell(rows,a,b,c,d))
            for pi,(t,x) in enumerate(points):
                mapped=(a+(b-a)*t,c+(d-c)*x)
                add("restriction_value_%s_%s_%s"%(n,ri,pi),
                    evaluate(restricted,t,x)==evaluate(original,*mapped))
                for axis,scale in [(0,b-a),(1,d-c)]:
                    add("restriction_derivative_%s_%s_%s_%s"%(n,ri,pi,axis),
                        evaluate(C._derivative(restricted,axis,scale),t,x)
                        ==evaluate(C._derivative(original,axis,F(1)),*mapped))
        parts={(a,b):S.restrict_cell(rows,F(a,2),F(a+1,2),F(b,4),F(b+1,4))
               for a in range(2) for b in range(4)}
        for (a,b),field in parts.items():
            for axis,neighbor,scale in [(0,(a+1,b),F(1,2)),(1,(a,b+1),F(1,4))]:
                if neighbor in parts:
                    add("restriction_join_%s_%s_%s_%s"%(n,a,b,axis),
                        C.join_report(field,parts[neighbor],axis,scale,scale)["passed"])
    times=list(map(F,["0","1/4","1/2","1"]))
    positions=list(map(F,[0,1,2,3,4]))
    actions=[list(map(F,row)) for row in
             [[0,1,"1/2"],["1/5","2/5","3/5"],[1,0,1]]]
    cases=[
        ("0","1/4","0","4","0","1",0,1),
        ("1/4","1/2","5/4","7/4","1/4","7/20",1,2),
        ("3/10","2/5","5/4","11/4","1/4","11/20",1,2),
        ("1/4","3/4","5/4","7/4","1/4","3/4",1,3),
        ("0","1","1/10","9/10","0","1",0,3),
        ("1/2","1","31/10","39/10","1","1",2,3)]
    for i,(lo,hi,a,b,expectedlo,expectedhi,start,end) in enumerate(cases):
        result=S.stage_linear_policy_interval(actions,times,positions,
            remaining_lower=lo,remaining_upper=hi,space_lower=a,space_upper=b)
        add("stage_spatial_hull_%s"%i,result["lower"]==F(expectedlo)
            and result["upper"]==F(expectedhi) and result["stage_range"]==[start,end])
    for i,args in enumerate([("0","0","0","1"),("0","2","0","1"),
                             ("0","1","1","1"),("-1","1","0","1")]):
        rejected=False
        try:
            S.stage_linear_policy_interval(actions,times,positions,
                remaining_lower=args[0],remaining_upper=args[1],space_lower=args[2],space_upper=args[3])
        except ValueError:
            rejected=True
        add("stage_rejection_%s"%i,rejected)
    def m(value):
        value=F(value)
        return mp.mpf(value.numerator)/value.denominator
    for i,square in enumerate(map(F,["0","1/16","1/4","1","9/4","4","9","16","64","1024","4096"])):
        bound=W.erfc_upper_from_square(square,32)
        reference=mp.erfc(mp.sqrt(m(square)))
        add("erfc_upper_%s"%i,0<=bound<=1 and m(bound)>=reference,
            dict(square=str(square),bound=str(bound),mp100=mp.nstr(reference,105)))
    for i,(d,t,x) in enumerate([("-4","1/8","1/4"),("-4","1/8","1"),
        ("0","1/8","1/4"),("0","3/4","3/5"),("1/5","3/4","3/5"),
        ("3","1/8","1/4"),("3","3/4","3/5"),("1/5","1/1024","1/16")]):
        d,t,x=map(F,(d,t,x)); D=F(1,2)
        normal=lambda z:(1+mp.erf(z/mp.sqrt(2)))/2
        z=mp.sqrt(2*m(D)*m(t))
        reference=normal((m(d)*m(t)-m(x))/z)+mp.exp(m(d*x/D))*normal((-m(d)*m(t)-m(x))/z)
        bound=W.reflection_first_hit_upper(d,D,t,x,32)
        add("reflection_first_hit_%s"%i,m(bound)>=reference and 0<=bound<=1,
            dict(bound=str(bound),mp100=mp.nstr(reference,105)))
    for i,value in enumerate(map(F,["0","1/3","-1/3","1/10000000000000000000000000000000000000000","17/19"])):
        lo,hi=W.outward_lower(value,32),W.outward_upper(value,32)
        add("outward_rounding_%s"%i,lo<=value<=hi and hi-lo<=F(1,10**32))

def main():
    source=dict(files=[ident(P/name) for name in ["qualify_new_bounds.py","AUX_NEW_BOUNDS_PROTOCOL.json",
        "exact_cell_bounds.py","continuous_panel_support.py","rigorous_weight_bounds.py"]],
        python=sys.version,mpmath=mp.__version__)
    (P/"AUX_NEW_BOUNDS_SOURCE.json").write_text(json.dumps(source,indent=2)+"\n")
    errors=[]
    try:
        run()
    except Exception:
        errors.append(traceback.format_exc())
    result=dict(protocol="continuous_residual_v3_new_helpers_finite_checks",
        passed=not errors and all(c["passed"] for c in checks),executed_checks=len(checks),
        successful_checks=sum(c["passed"] for c in checks),checks=checks,errors=errors,
        source=source,scope="Finite functional checks, not a proof or a HCSN continuous-risk run.")
    (P/"AUX_NEW_BOUNDS_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ["passed","executed_checks","successful_checks","errors"]}))
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
