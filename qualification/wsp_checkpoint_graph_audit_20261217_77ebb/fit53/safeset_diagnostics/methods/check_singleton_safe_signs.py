"""All-state singleton-safe-submit signs, using existing design data only."""
from pathlib import Path
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[key]="1"
from fractions import Fraction as F
import datetime,gzip,hashlib,json,time
import numpy as np
from scipy.optimize import linprog
from diagnose_joint196_infeasibility import solve_exact
from joint196_exact_compiler import check_norm
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("x") as f:json.dump(x,f,sort_keys=True,indent=2);f.write("\n")
def main():
    out=ROOT/"singleton_safe_signs_v1";out.mkdir(exist_ok=False)
    cpu=time.process_time();wall=time.perf_counter()
    protocol=json.loads((ROOT/"SINGLETON_SAFE_SIGNS_FROZEN.json").read_text())
    assert sha(__file__)==protocol["source_sha256"]
    for path,pin in protocol["input_pins"].items():assert sha(ROOT/path)==pin
    groups=json.loads((ROOT/"results/design33/REPRESENTATION_GROUPS.json").read_text())["groups"]
    meta=json.loads((ROOT/"diagnostics_v1/STATE_METADATA.json").read_text())
    with np.load(ROOT/"diagnostics_v1/DESIGN_REPRESENTATIONS.npz") as z:H=z["hidden49"].copy()
    first={}
    for i,m in enumerate(meta):first.setdefault(m["old_group"],i)
    rows=[];names=[]
    for g in groups:
        if len(g["joint_safe"])==1 and g["joint_safe"][0] in (4,5):
            sign=-1 if g["joint_safe"][0]==4 else 1
            rows.append(sign*H[first[g["group"]]])
            names.append(dict(group=g["group"],required_action=g["joint_safe"][0]))
    A=np.asarray(rows);np.save(out/"SINGLETON_SAFE_SIGNED_H.npy",A);save(out/"GROUPS_PRIVATE.json",names)
    m=F(protocol["strict_score_margin"]);radius=F(protocol["radius"])
    parent=json.loads(gzip.decompress((ROOT/"private/source/private/fit_53_A.json.gz").read_bytes()))
    center=np.r_[parent["network"]["w2"][3],parent["network"]["b2"][3]]
    start=time.process_time()
    lp=linprog(np.r_[np.zeros(49),-1.],A_ub=np.c_[-A,np.ones(len(A))],b_ub=np.zeros(len(A)),
               bounds=[(-1,1)]*49+[(None,None)],method="highs")
    result=dict(schema="all-state-singleton-safe-submit-sign-diagnostic-v1",
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),rows=len(A),
        success=bool(lp.success),status=int(lp.status),message=lp.message,lp_cpu_seconds=time.process_time()-start,
        normalized_maximum_margin=float(lp.x[49]) if lp.x is not None else None,
        protocol_sha256=sha(ROOT/"SINGLETON_SAFE_SIGNS_FROZEN.json"),source_sha256=sha(__file__),
        candidate_forward_calls=0,new_seed_draws=0,new_worlds=0,test_worlds_read=0,
        scope="All-state singleton common-safe submit groups only. This is necessary for the declared one-step-safe proof, not sufficient for full policy safety.")
    if lp.x is not None:
        np.savez_compressed(out/"STRICT_SEPARATION_LP.npz",belief=lp.x[:49],t=lp.x[49],marginals=lp.ineqlin.marginals)
        vals=[sum((F(float(a))*F(float(b)) for a,b in zip(row,lp.x[:49])),F(0)) for row in A]
        lower=min(vals);result["exact_minimum_logit"]=str(lower);result["certified_strict_separator"]=lower>0
        if lower>0:
            scale=4*m/lower
            witness=np.array([float(scale*F(float(x))) for x in lp.x[:49]])
            wvals=[sum((F(float(a))*F(float(b)) for a,b in zip(row,witness)),F(0)) for row in A]
            nc=check_norm(witness,center,radius)
            result.update(exact_rescaled_minimum=str(min(wvals)),required_logit_margin_exact=str(2*m),
                exact_norm=nc,witness_norm_delta=float(F(nc["squared_norm_exact"]))**.5,
                certified_fixed_margin_inside_ball=min(wvals)>=2*m and nc["passed"])
            np.save(out/"SIGN_WITNESS_ONLY.npy",witness);result["witness_sha256"]=sha(out/"SIGN_WITNESS_ONLY.npy")
            save(out/"RESCALING_EXACT_PRIVATE.json",dict(scale=str(scale),center=[str(F(float(x))) for x in center]))
        else:
            lam=np.maximum(0.,-lp.ineqlin.marginals);support=np.flatnonzero(lam>0).tolist()
            if support:
                mat=[[F(float(A[j,i])) for j in support] for i in range(49)]+[[F(1)]*len(support)]
                t=time.process_time();answer,info=solve_exact(mat,[F(0)]*49+[F(1)])
                result.update(exact_reconstruction=info,exact_reconstruction_cpu_seconds=time.process_time()-t)
                valid=answer is not None and all(v>=0 for v in answer)
                result["certified_no_strict_separator"]=valid
                if answer is not None:
                    balance=[sum((F(float(A[j,i]))*v for j,v in zip(support,answer)),F(0)) for i in range(49)]
                    assert balance==[F(0)]*49 and sum(answer,F(0))==1
                    save(out/"EXACT_GORDAN_CERTIFICATE_PRIVATE.json",dict(indices=support,
                        multipliers=[str(v) for v in answer],matrix_sha256=sha(out/"SINGLETON_SAFE_SIGNED_H.npy"),
                        exact_balance=[str(v) for v in balance],exact_sum="1",certified_no_strict_separator=valid))
    result.update(total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-wall)
    save(out/"RESULT.json",result);print(json.dumps(result))
if __name__=="__main__":main()

