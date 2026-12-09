"""Exact largest simultaneous relative slope margin on each observed 6x3 matrix."""
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path
import hashlib, json, os, struct, time
BASE=Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCE=BASE/"native_same_cut_conditional_jacobian_v1/results/RESULT.json"
OUT=BASE/"native_same_cut_normalized_margin_root_v1"
ROWS=["J","risk_0_0","risk_0_1","risk_1_0","risk_1_1","mesh"]
AXES=["conditional_post_cut_self","conditional_post_cut_cross","conditional_post_cut_log_rate"]
def dot(a,b): return sum(u*v for u,v in zip(a,b,strict=True))
def save(path,b):
    with path.open("xb") as f:
        if f.write(b)!=len(b):raise OSError("short original")
        f.flush();os.fsync(f.fileno())
    assert path.read_bytes()==b
def encode(obj):return (json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
def solve_eq(a,b):
    t=[list(map(F,row))+[F(v)] for row,v in zip(a,b,strict=True)]
    for j in range(4):
        q=next((i for i in range(j,4) if t[i][j]),None)
        if q is None:return None
        t[j],t[q]=t[q],t[j];p=t[j][j];t[j]=[v/p for v in t[j]]
        for i in range(4):
            if i==j or not t[i][j]:continue
            p=t[i][j];t[i]=[u-p*v for u,v in zip(t[i],t[j],strict=True)]
    return [row[-1] for row in t]
def margin(rows):
    scales=[sum(map(abs,r)) for r in rows]
    # The source has no zero row. If that changes, keep the undefined
    # row normalization explicit rather than silently dropping a protector.
    assert all(scales)
    normalized=[[x/s for x in row] for row,s in zip(rows,scales,strict=True)]
    a=[r+[F(1)] for r in normalized]; b=[F(0)]*6
    names=ROWS[:]
    for i in range(3):
        for sign in (-1,1):
            r=[F(0)]*4;r[i]=F(sign);a.append(r);b.append(F(1))
            names.append(("minus_" if sign<0 else "plus_")+AXES[i])
    examined=0
    for subset in combinations(range(12),4):
        examined+=1
        active=[a[i] for i in subset];x=solve_eq(active,[b[i] for i in subset])
        if x is None or any(dot(r,x)>bound for r,bound in zip(a,b,strict=True)):continue
        weights=solve_eq(list(zip(*active,strict=True)),[0,0,0,1])
        if weights is None or min(weights)<0:continue
        dual=[F(0)]*12
        for j,w in zip(subset,weights):dual[j]=w
        assert sum(dual[:6])==1
        v=[sum(w*r[j] for w,r in zip(dual[:6],normalized,strict=True)) for j in range(3)]
        d,t=x[:3],x[3]
        slopes=[-dot(r,d) for r in normalized]
        assert max(map(abs,d))<=1 and min(slopes)==t and t>=0
        assert dot(dual,b)==sum(map(abs,v))==t
        assert all(sum(w*r[j] for w,r in zip(dual,a,strict=True))==[0,0,0,1][j] for j in range(4))
        return {"exact_margin":str(t),"margin_approx":float(t),"direction":list(map(str,d)),
            "normalized_descent_by_row":list(map(str,slopes)),"original_derivatives":list(map(str,[dot(r,d) for r in rows])),
            "positive_row_scales":list(map(str,scales)),"risk_mix":list(map(str,dual[:6])),
            "mixture_gradient":list(map(str,v)),"box_multipliers":list(map(str,dual[6:])),
            "active_basis":[names[i] for i in subset],"bases_examined":examined,
            "primal_and_dual_exact_match":True}
    raise ArithmeticError("no certified primal-dual pair; do not infer margin")
def main():
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    source=SOURCE.read_bytes();digest=hashlib.sha256(source).hexdigest()
    assert digest=="cfae7476e026b4b5614e93d9088a901657791116ca73500b5173c7f55bccc844"
    outcome=json.loads(source);assert outcome["status"]=="FULL64_SAME_CUT_CONDITIONAL_JACOBIAN_RETURNED" and len(outcome["rows"])==12
    OUT.mkdir(mode=0o700)
    intent={"purpose":"exploratory conditioning after the 10/12 sign result, before seeing margin optima",
        "source_sha256":digest,"axis_order":AXES,"row_order":ROWS,"row_scale":"original row L1",
        "parameter_budget":"fixed native self/cross/log-rate coordinates, infinity norm at most one",
        "objective":"maximize minimum of six row-normalized first-order decreases, separately at every point",
        "dual":"minimize L1 norm of a simplex mixture of six normalized gradients",
        "scope":"rounded recorded gradients only; no error estimate, finite step, adopted direction or system outcome"}
    save(OUT/"INTENT.json",encode(intent));reports=[]
    for item in outcome["rows"]:
        c=item["contraction"];assert c["axis_order"]==AXES and c["row_order"]==ROWS
        words=c["jacobian_fp64_le"];assert words==[[struct.pack("<d",x).hex() for x in r] for r in c["jacobian"]]
        rows=[[F.from_float(struct.unpack("<d",bytes.fromhex(x))[0]) for x in r] for r in words]
        reports.append({"point":item["point"],"jacobian_fp64_le":words,**margin(rows)})
    result={"schema":"hepta.exact.same-cut-normalized-margin.v1","intent":intent,"rows":reports,
        "adoption":False,"new_integrations":0,"scientific_task_samples":0,
        "wall_before_output_ns":time.perf_counter_ns()-wall,"cpu_before_output_ns":time.process_time_ns()-cpu}
    body=encode(result);save(OUT/"MARGINS.json",body)
    print(json.dumps({"file":str(OUT/"MARGINS.json"),"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest(),
        "rows":[[r["point"],r["margin_approx"]] for r in reports],"bases":sum(r["bases_examined"] for r in reports),
        "cpu_ns":time.process_time_ns()-cpu,"wall_ns":time.perf_counter_ns()-wall}))
if __name__=="__main__":main()
