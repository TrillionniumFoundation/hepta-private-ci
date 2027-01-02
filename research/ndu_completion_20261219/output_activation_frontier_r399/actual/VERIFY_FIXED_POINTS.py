"""Independent fixed-point arithmetic checks; no candidate imports or searches."""
import hashlib, itertools, json, os, resource, signal, traceback
from fractions import Fraction as F
from pathlib import Path
ROOT = Path("/home/agent/ndu-r399-recovery/activation_frontier_v1/actual")
CURVES = Path("/home/agent/ndu-r399-recovery/proof/saved_reconstruction_extractor_v3/curves/validation.exact.json")
resource.setrlimit(resource.RLIMIT_CPU, (25, 30))
resource.setrlimit(resource.RLIMIT_AS, (384 << 20, 384 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(35)
R = dict(schema="hepta.activation-frontier.independent-fixed-point-join.v1", passed=False,
         checks=0, modes=[], analytic_cases=[], model_calls=0, optimizer_calls=0,
         candidate_imports=0, square_root_algorithms=0, first_error=None)
def need(value, label):
    if not value:
        raise ValueError(label)
    R["checks"] += 1
def fraction(v):
    if isinstance(v, dict) and set(v) == {"numerator_hex", "denominator_hex"}:
        return F(int(v["numerator_hex"], 16), int(v["denominator_hex"], 16))
    if isinstance(v, dict):
        return {k: fraction(x) for k, x in v.items()}
    if isinstance(v, list):
        return [fraction(x) for x in v]
    return v
def read(path, size, sha):
    raw = path.read_bytes()
    need(len(raw) == size and hashlib.sha256(raw).hexdigest() == sha, "complete fixed input " + path.name)
    return fraction(json.loads(raw))
def average(v):
    return sum(v, F(0)) / len(v)
def limit(a, b, c):
    A, B = average(c), average([y-x for x,y in zip(a,b)])
    return (F(1) if B >= 0 else F(0)) if A == 0 else max(F(0), min(F(1), (A+B)/A))
try:
    actual = read(ROOT/"FULL_ACTUAL.json", 6981007, "6086ab64b51c6ca0358670f7b15d378129f7c5199afa8fe37c1c604f21c4625c")
    menu = read(ROOT/"MODE_QUALITY.json", 23780, "4f9dc7b2654af61fbe985960e5dbd1a0a6c7ff291fbb57a25c4e81eba876a421")
    data = read(CURVES, 44607, "fe330bcbdf48a9e6542d009035a3d204a3b6d7e61af50b293f7b67fde552646f")
    beta = data["beta_hex"]
    a,b,c = [data["vectors"][key] for key in ("old_real","new_real","diversity")]
    need(len(a) == len(b) == len(c) == 128 and 0 <= beta <= F(1,2), "fixed common law and monotonicity profile")
    for x,y,z in zip(a,b,c):
        need(F(-9,4) <= x <= F(-1,4) and F(-9,4) <= y <= F(-1,4) and z >= 0, "endpoints and nonnegative curvature")
        slope=y-x+z
        if z and 0 < slope < 2*z:
            t=slope/(2*z)
            need((1-t)*x+t*y+t*(1-t)*z <= F(-1,4), "whole concave curve upper support")
    limits=[limit(a[s:s+64],b[s:s+64],c[s:s+64]) for s in (0,64)]
    choices=[["O"]+(["N"] if u==1 else [])+(["D"] if u>0 else []) for u in limits]
    names=["".join(m) for m in itertools.product(*choices)]
    need(menu["result"]["mode_order"] == names == ["OO","OD","NO","ND","DO","DD"], "entire feasible mode menu")
    need(menu["result"] == actual["quality"]["result"] and menu["result"]["limits"] == limits, "original complete menu identity")
    need(actual["quality"]["calls_entered"] == actual["quality"]["calls_returned"] == len(names), "all finite mode solves returned")
    need(actual["status"] == "PASS" and actual["model_calls"] == actual["test_calls"] == actual["training_calls"] == 0, "declared arithmetic-only execution")
    for mode,row,entry in zip(names,menu["result"]["rows"],actual["quality"]["modes"]):
        need(row == entry["result"] and entry["mode"] == mode and entry["status"] == "COMPLETE", "per-mode original result")
        aa,bb,cc=[],[],[]
        for i,(x,y,z) in enumerate(zip(a,b,c)):
            kind=mode[i//64]
            aa.append(y if kind=="N" else x)
            bb.append(x if kind=="O" else y)
            cc.append(z if kind=="D" else F(0))
        opt=entry["optimizer"]; point=opt["final_point"]; solved=opt["result"]
        w=solved["weights"]; u=[limit(aa[s:s+64],bb[s:s+64],cc[s:s+64]) for s in (0,64)]
        need(solved["limits"]==u and all(0<=x<=z for x,z in zip(w,u)), "internal complete rectangle")
        physical=[F(0) if k=="O" else F(1) if k=="N" else w[g] for g,k in enumerate(mode)]
        need(row["weights"]==physical and all(0<=x<=z for x,z in zip(physical,limits)), "translated physical feasibility")
        ys=[]; ds=[]
        for i,(x,y,z) in enumerate(zip(aa,bb,cc)):
            t=w[i//64]
            value=(1-t)*x+t*y+t*(1-t)*z
            derivative=(y-x)+(1-2*t)*z
            need(value==point["values"][i] and derivative==point["derivatives"][i], "direct barycentric atom and derivative")
            ys.append(value); ds.append(derivative)
        mu=average(ys); var=average([(x-mu)**2 for x in ys])
        val=point["value"]; lo,hi=val["root_lower"],val["root_upper"]
        need(val["mean"]==mu and val["variance"]==var and val["second"]==average([x*x for x in ys]), "centered second moment")
        need(0<lo<=hi and lo*lo<=1+var<=hi*hi, "squared rational root enclosure")
        L,U=mu-beta*(hi-1),mu-beta*(lo-1)
        need(val["lower"]==L==row["lower"] and val["upper"]==U==row["upper"], "risk value interval")
        gap=F(0)
        for g in range(2):
            ix=range(64*g,64*(g+1))
            mp=sum((ds[i] for i in ix),F(0))/128
            covariance=sum(((ys[i]-mu)*ds[i] for i in ix),F(0))/128
            risk=[beta*covariance/lo,beta*covariance/hi]
            gl,gu=mp-max(risk),mp-min(risk)
            add=max(F(0),-w[g]*gl,(u[g]-w[g])*gu)
            observed=point["gradient_intervals"][g]
            need(observed["lower"]==gl and observed["upper"]==gu and observed["gap_upper"]==add, "gradient and rectangular tangent")
            change=average([ys[i]-aa[i] for i in ix])
            need(change==point["group_mean_changes"][g] and change>=0, "exact transformed mean constraint")
            original_change=average([ys[i]-a[i] for i in ix])
            need(original_change>=0, "original group constraint")
            gap+=add
        need(gap==point["optimality_gap_upper"]==row["mode_gap_upper"] and row["optimal_upper"]==U+gap, "global mode upper bound")
        need(U+gap-L<F(1,10**10), "full optimum minus point lower gap")
        R["modes"].append(dict(mode=mode,weights=[float(x) for x in physical],
            lower=float(L),upper=float(U),optimal_upper=float(U+gap),full_gap=float(U+gap-L)))
    qual=actual["qualification"]
    exact={"OO":F(-21,16),"ON":F(-17,16),"OD":F(-33,32),"DO":F(-41,32),"DN":F(-33,32),"DD":F(-1)}
    qr=qual["quality"]["result"]
    need(qr["mode_order"]==list(exact) and qr["limits"]==[F(1,2),F(1)], "analytic fixture complete rectangle")
    for row in qr["rows"]:
        name=row["mode"]; w=[F(0) if k=="O" else F(1) if k=="N" else F(1,4) if g==0 else F(3,4) for g,k in enumerate(name)]
        value=F(-1)-((w[0]-F(1,4))**2+(w[1]-F(3,4))**2)/2
        need(row["weights"]==w and row["lower"]==row["upper"]==row["optimal_upper"]==value==exact[name], "analytic stationary/end point")
    expected_cases=[(F(0),4,"DD"),(F(1,64),4,"DD"),(F(1,32),4,"ON"),(F(1,16),4,"ON"),(F(0),3,"OD"),(F(0),2,"ON"),(F(0),1,None)]
    need(len(qual["selections"])==7 and len(qual["checks"])==qual["check_count"]==36, "fixed analytic menu count")
    for s,(price,budget,expected) in zip(qual["selections"],expected_cases):
        need(s["prices"]==[price] and s["budget"]==[budget], "fixed price and budget")
        candidates=[(k,v-price*sum(2 if x=="D" else 1 for x in k)) for k,v in exact.items() if sum(2 if x=="D" else 1 for x in k)<=budget]
        chosen=max(candidates,key=lambda x:x[1]) if candidates else None
        need(s["result"]["selected"]==expected==(chosen[0] if chosen else None), "independent complete-envelope argmax")
        if chosen:
            need(s["result"]["net_lower"]==s["result"]["net_upper"]==s["result"]["global_optimal_upper"]==chosen[1] and s["result"]["global_gap_upper"]==0, "analytic exact net envelope")
        R["analytic_cases"].append(dict(price=str(price),budget=budget,selected=expected))
    need(len(qual["rejects"])==2 and all(x["journal"]["status"]=="FAILED" and x["journal"]["first_error"]["type"]=="ValueError" for x in qual["rejects"]), "retained two refusals")
    need(hashlib.sha256(qual["resource_table_original"].encode()).hexdigest()==qual["resource_identity"], "actual complete synthetic resource table")
    need(not menu["costs_bound"] and not menu["prices_selected"], "no fabricated physical resource price")
    R.update(passed=True,copy_quality_upper=-.25,
        copy_statement="For this self-reconstruction payoff COPY attains the quality-only global upper -1/4; no physical cost dominance asserted.")
except BaseException as e:
    R["first_error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
out=(json.dumps(R,sort_keys=True,indent=2)+"\n").encode()
with (ROOT/"INDEPENDENT_FIXED_POINT_JOIN.json").open("xb") as f:
    f.write(out); f.flush(); os.fsync(f.fileno())
print(json.dumps({"passed":R["passed"],"checks":R["checks"],"first_error":R["first_error"],
                  "report":{"bytes":len(out),"sha256":hashlib.sha256(out).hexdigest()}}))
raise SystemExit(0 if R["passed"] else 1)
