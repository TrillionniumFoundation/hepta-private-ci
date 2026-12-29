"""Check stored rational identities only; no new target/model/optimizer evaluation."""
from fractions import Fraction
from math import lcm
import json,pathlib,sys
sys.set_int_max_str_digits(20000)
base=pathlib.Path("/workspace/scratch/282018167c22/artifacts/ndu_r342")
root=base/"exact_v2_original"
def rational(x):return Fraction(int(x["numerator"]),int(x["denominator"]))
def ceil60(q):
    n,d=q.numerator*10**60,q.denominator
    v=(n+d-1)//d
    s=str(v).zfill(61)
    return s[:-60]+"."+s[-60:]
checks=0
def check(c):
    global checks
    assert c
    checks+=1
points=[]
for cue in range(4):
    for kind in ("mm64","actual"):
        p=json.loads((root/f"POINT_{cue}_{kind}.json").read_text())
        T=int(p["T"]);P=int(p["LCM_P"]);J2=int(p["sum_J_squared"])
        check(p["complete"] and p["cue"]==cue and p["kind"]==kind)
        check(T==1<<p["k"])
        Qs=[];loss=Fraction()
        for row in p["distances"]:
            N,Q=int(row["N"]),int(row["Q"])
            check(N>=0 and Q==3*T*T+N)
            check(rational(row["distance_squared"])==Fraction(N,T*T))
            check(rational(row["loss"])==Fraction(N,Q))
            Qs.append(Q);loss+=Fraction(N,Q)/8
        check(len(Qs)==8)
        check(P==lcm(*(Q*Q for Q in Qs)))
        check([int(w) for w in p["LCM_weights"]]==[P//(Q*Q) for Q in Qs])
        norm=Fraction(36*T**6*J2,64*P*P)
        check(J2>=0 and rational(p["gradient_norm_squared"])==norm)
        D=rational(p["diameter_squared"])
        check(0<=D<1)
        curvature=18*(1-D)/(3+D)**3
        check(rational(p["curvature_m"])==curvature)
        gap=norm/(2*curvature);distance=norm/curvature**2
        check(rational(p["gap_upper"])==gap)
        check(rational(p["distance_squared_upper"])==distance)
        check(rational(p["loss"])==loss)
        check(p["gap_upper_decimal_60"]==ceil60(gap))
        check(p["distance_squared_upper_decimal_60"]==ceil60(distance))
        points.append({"cue":cue,"kind":kind,"gap_upper_decimal_60":p["gap_upper_decimal_60"],
          "distance_squared_upper_decimal_60":p["distance_squared_upper_decimal_60"],
          "gap":gap,"distance":distance,"loss":loss})
r=json.loads((root/"RESULT.json").read_text())
groups={}
for kind in ("mm64","actual"):
    rows=[p for p in points if p["kind"]==kind];g=r["groups"][kind]
    gap=sum((p["gap"] for p in rows),Fraction())/4
    distance=sum((p["distance"] for p in rows),Fraction())
    loss=sum((p["loss"] for p in rows),Fraction())/4
    check(g["points"]==4)
    check(rational(g["mean_gap_upper"])==gap)
    check(rational(g["joint_output_distance_squared_upper"])==distance)
    check(rational(g["mean_loss"])==loss)
    check(g["mean_gap_upper_decimal_60"]==ceil60(gap))
    groups[kind]={"points":4,"mean_gap_upper_decimal_60":g["mean_gap_upper_decimal_60"]}
out={"schema":"ndu.exact-gap.saved-rational-identities.v1","all_passed":True,"checks":checks,
 "points":[{k:v for k,v in p.items() if k not in ("gap","distance","loss")} for p in points],
 "groups":groups,"new_model_calls":0,"new_optimization_calls":0,"new_target_gradient_evaluations":0,
 "scope":"Stored N/Q, LCM, norm/curvature/gap and eight-point aggregation identities; does not independently recompute J from original target vectors."}
(base/"EXACT_GAP_RATIONAL_IDENTITIES.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(out))
