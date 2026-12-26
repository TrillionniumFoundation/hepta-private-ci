#!/usr/bin/env python3
"""NEW r2 mathematical recovery qualification; never presented as restored v1 bytes.
One LP proposes a positive dependence. Exact integer/Fraction arithmetic checks
and corrects it. No model execution, confirmation set, or production changes.
"""
from __future__ import annotations
import argparse
from fractions import Fraction as F
import gzip, hashlib, io, json, math, os
from pathlib import Path
import platform, resource, struct, sys, time, warnings
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.linalg import qr

ROWS_SHA="9ab31699a202b957494464e0e2d949462c8c2134d6f32fc0e80e15c5a0c66773"
PARENT_SHA="f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033"
MUTABLE=tuple(range(144,192))+(195,)
LP_CALLS=0
def need(ok,message):
    if not ok: raise ValueError(message)
def sha(b): return hashlib.sha256(b).hexdigest()
def write_json(path,obj):
    with path.open("x") as f:
        json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
def frac(v):
    need(type(v) in (int,float),"numeric type")
    x=float(v);need(math.isfinite(x),"nonfinite data")
    return F.from_float(x)
def bounds40(z):
    x=abs(z);need(x<42,"Taylor ratio")
    term=F(1);total=term
    for k in range(1,41):
        term=term*x/k;total+=term
    upper=total+(term*x/41)/(1-x/42)
    lo,hi=total,upper
    if z<0:lo,hi=1/hi,1/lo
    return lo/(1+lo),hi/(1+hi)
def bareiss_solve(matrix,rhs):
    """Fraction-free elimination, with every division checked exactly."""
    n=len(matrix);need(len(rhs)==n and all(len(r)==n for r in matrix),"square solve")
    a=[list(row)+[value] for row,value in zip(matrix,rhs)]
    previous=1;swaps=0;divisions=0
    for k in range(n-1):
        pivot=next((i for i in range(k,n) if a[i][k]),None)
        need(pivot is not None,"singular exact selected matrix")
        if pivot!=k:a[k],a[pivot]=a[pivot],a[k];swaps+=1
        pivot_value=a[k][k]
        for i in range(k+1,n):
            for j in range(k+1,n+1):
                numerator=pivot_value*a[i][j]-a[i][k]*a[k][j]
                value,remainder=divmod(numerator,previous)
                need(remainder==0,"nonexact Bareiss division")
                a[i][j]=value;divisions+=1
            a[i][k]=0
        previous=pivot_value
    need(a[-1][-2]!=0,"singular last pivot")
    solution=[F(0)]*n
    for i in range(n-1,-1,-1):
        solution[i]=(F(a[i][-1])-sum((a[i][j]*solution[j] for j in range(i+1,n)),F(0)))/a[i][i]
    need(all(sum((matrix[i][j]*solution[j] for j in range(n)),F(0))==rhs[i] for i in range(n)),
         "exact solve residual")
    return solution,(-1 if swaps%2 else 1)*a[-1][-2],divisions

def run(root,freeze_sha):
    global LP_CALLS
    wall,cpu=time.perf_counter(),time.process_time()
    frozen_raw=(root/"SOURCE_FREEZE.json").read_bytes()
    need(sha(frozen_raw)==freeze_sha,"freeze pin")
    frozen=json.loads(frozen_raw)
    for name,pin in frozen["files"].items():
        need(sha((root/name).read_bytes())==pin["sha256"],"frozen file "+name)
    raw=(root/"inputs/contract_rows.json.gz").read_bytes()
    body=(root/"inputs/parent.f64le").read_bytes()
    need(sha(raw)==ROWS_SHA and sha(body)==PARENT_SHA,"immutable input pins")
    rows=json.loads(gzip.decompress(raw))
    need(len(rows)==466 and len(body)==1568,"input size")
    flat=struct.unpack("<196d",body);need(all(math.isfinite(x) for x in flat),"finite body")
    theta=[F.from_float(flat[j]) for j in MUTABLE]
    phi=[];signs=[];gaps=[];widths=[]
    for row in rows:
        values=list(map(frac,row["phi"]));need(len(values)==49 and values[-1]==1,"phi layout")
        qlo,qhi=frac(row["q_lower"]),frac(row["q_upper"]);need(0<=qlo<=qhi<=1,"q interval")
        z=sum((a*b for a,b in zip(values,theta)),F(0));lo,hi=bounds40(z)
        if hi<qlo:sign,gap=-1,qlo-hi
        elif lo>qhi:sign,gap=1,lo-qhi
        else:raise ValueError("parent sign not certified")
        phi.append(values);signs.append(sign);gaps.append(gap);widths.append(hi-lo)
    C=np.asarray([[float(v)*s for v in row] for row,s in zip(phi,signs)],dtype=np.float64)
    m,n=C.shape;need((m,n)==(466,49),"C shape")
    Aeq=np.zeros((50,467));Aeq[:49,:466]=C.T;Aeq[49,:466]=1
    beq=np.zeros(50);beq[-1]=1
    Aub=np.column_stack((-np.eye(466),np.ones(466)))
    objective=np.zeros(467);objective[-1]=-1
    options={"time_limit":30.0,"primal_feasibility_tolerance":1e-10,
             "dual_feasibility_tolerance":1e-10,"threads":1}
    write_json(root/"LP_PROTOCOL_BEFORE_SOLVE.json",{
        "revision":"r2-new-mathematical-qualification",
        "freeze_sha256":freeze_sha,"source_sha256":sha(Path(__file__).read_bytes()),
        "input_sha256":ROWS_SHA,"parent_sha256":PARENT_SHA,"LP_calls_planned":1,
        "objective":"maximize t; C.T lambda=0; sum lambda=1; lambda_i>=t>=0",
        "options":options,"sign_source":"40-term rational real-parent sigmoid enclosure",
        "model_forwards":0,"confirmation_reads":0,"gradient_steps":0,"production_writes":0})
    lp_cpu,lp_wall=time.process_time(),time.perf_counter()
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always")
        LP_CALLS+=1
        result=linprog(objective,A_ub=Aub,b_ub=np.zeros(466),A_eq=Aeq,b_eq=beq,
                       bounds=[(0,None)]*467,method="highs",options=options)
    numeric={"revision":"r2","LP_calls":LP_CALLS,"status":int(result.status),
             "success":bool(result.success),"message":str(result.message),
             "warnings":[str(w.message) for w in recorded],
             "iterations":int(result.nit),"cpu_seconds":time.process_time()-lp_cpu,
             "wall_seconds":time.perf_counter()-lp_wall,
             "numpy":np.__version__,"scipy":scipy.__version__}
    if result.x is not None:
        need(np.isfinite(result.x).all(),"nonfinite LP output")
        with (root/"NUMERIC_SOLUTION.npz").open("xb") as out:
            np.savez_compressed(out,C=C,lambda_float=result.x[:466],t=result.x[-1],
                                signs=np.asarray(signs,dtype=np.int8))
        numeric.update(minimum_lambda=float(result.x[:466].min()),t=float(result.x[-1]),
                       max_equality_residual=float(np.max(np.abs(Aeq@result.x-beq))),
                       numeric_solution_sha256=sha((root/"NUMERIC_SOLUTION.npz").read_bytes()))
    write_json(root/"NUMERIC_SUMMARY.json",numeric)
    need(result.success and result.x is not None,"LP failed; no retry authorized")
    pivots=[int(v) for v in qr(np.vstack((C.T,np.ones(466))),pivoting=True,mode="economic")[2][:50]]
    need(len(pivots)==50 and len(set(pivots))==50,"pivots")
    feature_den=max(v.denominator for row in phi for v in row)
    need(all(feature_den%v.denominator==0 for row in phi for v in row),"feature denominator")
    ci=[[s*v.numerator*(feature_den//v.denominator) for v in row] for row,s in zip(phi,signs)]
    augmented=[[ci[i][j] for i in range(466)] for j in range(49)]+[[feature_den]*466]
    initial=[F.from_float(float(v)) for v in result.x[:466]]
    den=math.lcm(*(v.denominator for v in initial))
    initial_int=[v.numerator*(den//v.denominator) for v in initial]
    target=[0]*49+[feature_den]
    residual=[den*b-sum(a*v for a,v in zip(row,initial_int)) for row,b in zip(augmented,target)]
    selected=[[row[i] for i in pivots] for row in augmented]
    exact_cpu=time.process_time()
    correction,determinant,divisions=bareiss_solve(selected,residual)
    lam=initial.copy()
    for j,i in enumerate(pivots):lam[i]+=correction[j]/den
    need(min(lam)>0,"exact lambda not strictly positive")
    common=math.lcm(*(v.denominator for v in lam))
    li=[v.numerator*(common//v.denominator) for v in lam]
    need(sum(li)==common,"normalization")
    need(all(sum(row[i]*li[i] for i in range(466))==target[j]*common
             for j,row in enumerate(augmented)),"exact dependence")
    proof={
        "schema":"hepta.wsp.exact-real-brier-proof.r2",
        "origin":"NEW proof generation after original local workspace replacement made v1 complete proof bytes unavailable; not restored v1",
        "rows":466,"dimensions":49,"input_sha256":ROWS_SHA,"parent_body_sha256":PARENT_SHA,
        "source_freeze_sha256":freeze_sha,"generator_source_sha256":sha(Path(__file__).read_bytes()),
        "mutable_body_indices":list(MUTABLE),"signs":signs,"lambda":[str(v) for v in lam],
        "augmented_pivot_columns":pivots,"scaled_augmented_minor_determinant":str(determinant),
        "feature_common_denominator":str(feature_den),"exact_rank_C":49,
        "minimum_lambda":str(min(lam)),"minimum_real_parent_q_gap":str(min(gaps)),
        "maximum_real_sigmoid_enclosure_width":str(max(widths)),"sigmoid_bound_terms":40,
        "identities":["C.T lambda=0 exactly","sum lambda=1 exactly","all lambda>0 exactly"],
        "scope":"consistent exact-real fixed phi and affine readout; same real-sigmoid parent; statewise robust Brier",
        "excludes":["hardware F64 uniqueness","full Actor equivalence","all parameter domains",
                    "unseen-state quality","NDU/CVaR global optimality","impossibility of local tradeoffs"]}
    encoded=json.dumps(proof,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
    with (root/"EXACT_PROOF.json").open("xb") as f:f.write(encoded)
    with (root/"EXACT_PROOF.json.gz").open("xb") as rawout:
        with gzip.GzipFile(filename="",mode="wb",fileobj=rawout,mtime=0) as z:z.write(encoded)
    summary={"schema":"hepta.wsp.exact-real-brier-proof-summary.r2","status":"passed",
        "source_freeze_sha256":freeze_sha,"generator_source_sha256":sha(Path(__file__).read_bytes()),
        "proof_json_sha256":sha(encoded),"proof_gzip_sha256":sha((root/"EXACT_PROOF.json.gz").read_bytes()),
        "proof_json_bytes":len(encoded),"minimum_lambda_float":float(min(lam)),
        "minimum_real_parent_q_gap_float":float(min(gaps)),
        "maximum_sigmoid_enclosure_width_float":float(max(widths)),
        "maximum_exact_coefficient_correction":float(max(abs(v/den) for v in correction)),
        "exact_rank_C":49,"bareiss_exact_divisions":divisions,
        "scaled_augmented_minor_determinant_nonzero":determinant!=0,
        "exact_correction_cpu_seconds":time.process_time()-exact_cpu,
        "new_LP_calls":LP_CALLS,"model_forwards":0,"confirmation_reads":0,"gradient_steps":0,"production_writes":0,
        "cpu_seconds":time.process_time()-cpu,"wall_seconds":time.perf_counter()-wall,
        "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "python":sys.version,"platform":platform.platform()}
    write_json(root/"EXACT_SUMMARY.json",summary)
    print(json.dumps(summary,sort_keys=True))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path(__file__).resolve().parent)
    p.add_argument("--freeze-sha256",required=True)
    a=p.parse_args()
    try:run(a.root,a.freeze_sha256)
    except Exception as e:
        failure=a.root/"GENERATION_FAILURE.json"
        if not failure.exists():write_json(failure,{"exception":type(e).__name__,"message":str(e),"LP_calls":LP_CALLS})
        raise
