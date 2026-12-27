"""Frozen fixed-B mandatory-subset diagnostic, with exact order-aware fixed-safe union."""
from pathlib import Path
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
from fractions import Fraction as F
import datetime,gzip,hashlib,json,io,time
import numpy as np
from scipy.optimize import linprog
from joint196_exact_compiler import encode_rows,check_linear,check_norm
from joint196_outer_compiler import sqrt_upper
from safeset_q147_compiler import compile_safe_witness,norm_separation_squared
from diagnose_joint196_infeasibility import solve_exact
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x,zipped=False):
    b=(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    p.parent.mkdir(parents=True,exist_ok=True)
    if zipped:
        with p.open("xb") as f:
            with gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0) as z:z.write(b)
    else:
        with p.open("xb") as f:f.write(b)
def main():
    out=ROOT/"mandatory_fixed_b_v1";out.mkdir(exist_ok=False);cpu=time.process_time();wall=time.perf_counter()
    p=json.loads((ROOT/"MANDATORY_FIXED_B_PROTOCOL_FROZEN.json").read_text());assert sha(__file__)==p["source_sha256"]
    for name,digest in p["input_and_code_pins"].items():assert sha(ROOT/name)==digest
    source=ROOT/"safeset_q147_v1";choices=json.loads((source/"SAFE_WITNESS_CHOICES_PRIVATE.json").read_text())
    arrays=np.load(io.BytesIO((ROOT/"diagnostics_v1/DESIGN_REPRESENTATIONS.npz").read_bytes()),allow_pickle=False)
    H=arrays["hidden49"];masks=arrays["masks"]
    parent=json.loads(gzip.decompress((ROOT/"private/source/private/fit_53_A.json.gz").read_bytes()))
    q0=np.c_[parent["network"]["w2"],parent["network"]["b2"]].ravel()[:147]
    pre=json.loads((source/"PRE_SOLVER_RECEIPT.json").read_text());r2=F(pre["remaining_q_squared_radius_exact"]);m=F(p["strict_score_margin"])
    rows=[];counts=dict(singleton_groups=0,fixed_score_only_multiple_groups=0,continuation_choice_dependent_groups=0,
                       fixed_safe_union_chooses_STOP=0,fixed_safe_union_chooses_submit=0)
    metadata=[]
    for g in choices:
        safe=set(g["safe"]);h=H[g["members"][0]];legal=masks[g["members"][0]].tolist();scores=[F(float(x)) for x in g["hybrid_scores"]]
        if len(safe)==1:
            w,new=compile_safe_witness(h,safe,legal,scores,m,g["group"]);counts["singleton_groups"]+=1
            for row in new:row["necessary_category"]="singleton_safe"
            rows+=new;metadata.append(dict(group=g["group"],category="singleton_safe",witness=w))
        elif not safe&{1,2,3}:
            if safe!={0,4,5}:raise ValueError("unexpected fixed-only safe pattern; no unproved union relaxation")
            counts["fixed_score_only_multiple_groups"]+=1
            submit=min((4,5),key=lambda a:(-scores[a],a));c=scores[submit];K=max(F(0),c-m)
            w=submit if c-m>0 else 0
            counts["fixed_safe_union_chooses_submit" if w else "fixed_safe_union_chooses_STOP"]+=1
            for u in range(6):
                if not legal[u] or u in safe:continue
                assert u in (1,2,3)
                rows.append(dict(coeff={(u-1)*49+j:-F(float(x)) for j,x in enumerate(h) if x},rhs=-K,
                    tag=g["group"],kind="order_aware_fixed_safe_union",witness=w,unsafe=u,
                    strict_lower_index=u<w,necessary_category="only_fixed_safe"))
            metadata.append(dict(group=g["group"],category="only_fixed_safe",witness=w,threshold_exact=str(K),
                                 original_witness=g["witness"],witness_changed=w!=g["witness"]))
        else:counts["continuation_choice_dependent_groups"]+=1
    save(out/"MANDATORY_CONSTRAINTS.json.gz",encode_rows(rows),True);save(out/"GROUP_CLASSIFICATION_PRIVATE.json",metadata)
    bad=[i for i,row in enumerate(rows) if not row["coeff"] and row["rhs"]>0]
    assert not bad
    variable=[row for row in rows if row["coeff"]];C=np.zeros((len(variable),147));rhs=[]
    for i,row in enumerate(variable):
        for j,v in row["coeff"].items():C[i,j]=float(v)
        rhs.append(float(row["rhs"]))
    rad=sqrt_upper(r2);bounds=[]
    for x in q0:
        l=F(float(x))-rad;u=F(float(x))+rad;lf=float(l);uf=float(u)
        if F(lf)>l:lf=np.nextafter(lf,-np.inf)
        if F(uf)<u:uf=np.nextafter(uf,np.inf)
        bounds.append((lf,uf))
    t=time.process_time()
    lp=linprog(np.r_[np.zeros(147),1.],A_ub=np.c_[-C,-np.ones(len(C))],b_ub=-np.asarray(rhs),
               bounds=bounds+[(0,None)],method="highs")
    result=dict(schema="fixed-B-mandatory-safe-set-diagnostic-v1",categories=counts,total_constraints=len(rows),
        variable_constraints=len(variable),success=bool(lp.success),status=int(lp.status),message=lp.message,
        phase1_slack=float(lp.fun) if lp.fun is not None else None,lp_cpu_seconds=time.process_time()-t,
        protocol_sha256=sha(ROOT/"MANDATORY_FIXED_B_PROTOCOL_FROZEN.json"),source_sha256=sha(__file__),
        scope="Necessary subset of the declared fixed-m safe-witness union under this fixed Belief, not all arbitrarily small true action margins.",
        correction="For S={STOP,SUBMIT0,SUBMIT1}, highest score alone is not strongest fixed-margin witness. The exact common upper bound is max(0,c-m); one STOP or submit witness attains all unsafe-continuation bounds.",
        new_model_calls=0,new_seed_draws=0,new_worlds=0,test_worlds_read=0)
    if lp.x is not None:
        np.savez_compressed(out/"PHASE1_OUTPUT.npz",theta=lp.x[:147],slack=lp.x[147],marginals=lp.ineqlin.marginals)
        lam=np.maximum(0.,-lp.ineqlin.marginals);np.save(out/"MULTIPLIERS.npy",lam)
        result["exact_norm_certificate"]=norm_separation_squared(variable,q0,r2,lam)
        result["exact_point_constraints"]=check_linear(lp.x[:147],rows)
        q2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(lp.x[:147],q0)),F(0))
        result["exact_point_q_squared_norm"]=str(q2);result["exact_point_norm_passed"]=q2<=r2
        result["certified_mandatory_subset_ball_feasible"]=result["exact_point_constraints"]["passed"] and q2<=r2
        support=np.flatnonzero(lam>0).tolist()
        if result["exact_norm_certificate"]["certified_infeasible_within_remaining_ball"] and support:
            matrix=[[variable[j]["coeff"].get(i,F(0)) for j in support] for i in range(147)]+[[F(1)]*len(support)]
            t=time.process_time();answer,info=solve_exact(matrix,[F(0)]*147+[F(1)])
            result["exact_reconstruction"]=info;result["exact_reconstruction_cpu_seconds"]=time.process_time()-t
            if answer is not None:
                rhs_exact=sum((v*variable[j]["rhs"] for j,v in zip(support,answer)),F(0))
                good=all(v>=0 for v in answer) and rhs_exact>0
                save(out/"EXACT_FARKAS_PRIVATE.json",dict(indices=support,multipliers=[str(v) for v in answer],
                    rhs_exact=str(rhs_exact),exact_balance=["0"]*147,exact_sum="1",certified=good,
                    constraints_sha256=sha(out/"MANDATORY_CONSTRAINTS.json.gz")))
                result["certified_mandatory_subset_any_norm_infeasible"]=good;result["exact_Farkas_rhs"]=str(rhs_exact)
    result.update(total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-wall)
    save(out/"RESULT.json",result)
    summary={k:v for k,v in result.items() if k not in ("exact_point_constraints","exact_Farkas_rhs")}
    print(json.dumps(summary))
if __name__=="__main__":main()

