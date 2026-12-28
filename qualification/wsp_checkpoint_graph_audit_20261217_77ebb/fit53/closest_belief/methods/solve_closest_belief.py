"""One closest-to-parent Belief49 QP on frozen singleton-safe sign rows.
Exact primal/norm checks, exact dual lower bound; no Actor or fresh world.
"""
from pathlib import Path
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
from fractions import Fraction as F
import datetime,gzip,hashlib,json,io,time
import numpy as np
from scipy.optimize import minimize,LinearConstraint
from joint196_exact_compiler import tanh_half_interval,check_norm
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("x") as f:json.dump(d,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
def main():
    cpu=time.process_time();wall=time.perf_counter()
    out=ROOT/"closest_belief_v1";out.mkdir(exist_ok=False)
    protocol=json.loads((ROOT/"CLOSEST_BELIEF_PROTOCOL_FROZEN.json").read_text())
    assert sha(__file__)==protocol["source_sha256"]
    for path,pin in protocol["input_and_code_pins"].items():assert sha(ROOT/path)==pin
    A=np.load(io.BytesIO((ROOT/"singleton_safe_signs_v1/SINGLETON_SAFE_SIGNED_H.npy").read_bytes()),allow_pickle=False)
    existence=np.load(io.BytesIO((ROOT/"singleton_safe_signs_v1/SIGN_WITNESS_ONLY.npy").read_bytes()),allow_pickle=False)
    parent=json.loads(gzip.decompress((ROOT/"private/source/private/fit_53_A.json.gz").read_bytes()))
    center=np.r_[parent["network"]["w2"][3],parent["network"]["b2"][3]]
    margin=F(protocol["score_margin"]);target=F(protocol["minimum_signed_logit"]);robust=F(protocol["solver_robustness_margin"])
    assert target==4*margin and tanh_half_interval(target)[0]>margin
    numeric_target=float(target+robust)
    if F(numeric_target)<target+robust:numeric_target=np.nextafter(numeric_target,np.inf)
    initial=2*existence
    exact_initial=[sum((F(float(a))*F(float(b)) for a,b in zip(row,initial)),F(0)) for row in A]
    initial_norm=check_norm(initial,center,F(protocol["head_radius"]))
    assert min(exact_initial)>target+robust and initial_norm["passed"]
    save(out/"STARTED.json",dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),rows=len(A),dimension=49,
        protocol_sha256=sha(ROOT/"CLOSEST_BELIEF_PROTOCOL_FROZEN.json"),initial_exact_minimum=str(min(exact_initial)),
        initial_exact_norm=initial_norm,target_logit_exact=str(target),certified_terminal_score_lower=str(tanh_half_interval(target)[0]),
        candidate_forward_calls=0,test_worlds_read=0,new_seed_draws=0))
    start=time.process_time()
    opt=minimize(lambda b:.5*float((b-center)@(b-center)),initial,jac=lambda b:b-center,
                 constraints=[LinearConstraint(A,np.full(len(A),numeric_target),np.inf)],
                 method="SLSQP",options=dict(maxiter=200,ftol=1e-12,disp=False))
    b=opt.x
    vals=[sum((F(float(a))*F(float(x)) for a,x in zip(row,b)),F(0)) for row in A]
    norm=check_norm(b,center,F(protocol["head_radius"]))
    primal=F(norm["squared_norm_exact"])/2
    multipliers=getattr(opt,"multipliers",None)
    dual=None
    if multipliers is not None and len(multipliers)==len(A):
        lam=np.maximum(0.,np.asarray(multipliers,float))
        g=[F(0)]*49;dual_linear=F(0)
        for row,number in zip(A,lam):
            y=F(float(number))
            if not y:continue
            exactrow=[F(float(a)) for a in row]
            gap=target-sum((a*F(float(c)) for a,c in zip(exactrow,center)),F(0))
            dual_linear+=y*gap
            for j,a in enumerate(exactrow):g[j]+=y*a
        lower=dual_linear-sum((v*v for v in g),F(0))/2
        dual=dict(lambda_nonnegative=True,dual_lower_bound_exact=str(lower),primal_objective_exact=str(primal),
            optimality_gap_upper_bound_exact=str(primal-lower),optimality_gap_upper_bound=float(primal-lower),
            meaning="For the original declared logit constraints, any nonnegative dual vector gives a rigorous lower bound. Tightened numerical constraints do not change this reference objective.")
    np.savez_compressed(out/"QP_OUTPUT.npz",belief=b,parent_belief=center,initial=initial,
                        multipliers=np.asarray(multipliers) if multipliers is not None else np.array([]))
    passed=bool(opt.success) and min(vals)>=target and norm["passed"]
    if passed:
        np.save(out/"FROZEN_CLOSEST_BELIEF.npy",b)
        save(out/"BELIEF_FREEZE_RECEIPT.json",dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            belief_sha256=sha(out/"FROZEN_CLOSEST_BELIEF.npy"),parent_sha256=sha(ROOT/"private/source/private/fit_53_A.json.gz"),
            exact_norm=norm,exact_minimum_signed_logit=str(min(vals)),minimum_required_logit_exact=str(target),
            scope="One design-only constrained minimum-change Belief vector. No full Q candidate, calibrated-performance or generalization claim."))
    result=dict(schema="closest-parent-belief-design-result-v1",passed=passed,success=bool(opt.success),status=int(opt.status),
        message=opt.message,iterations=int(opt.nit),solver_cpu_seconds=time.process_time()-start,
        numerical_objective=float(opt.fun),numerical_minimum_tightened_slack=float(np.min(A@b-numeric_target)),
        exact_minimum_signed_logit=str(min(vals)),target_logit_exact=str(target),exact_norm=norm,exact_dual_bound=dual,
        belief_delta_norm=float(F(norm["squared_norm_exact"]))**.5,
        source_parent_unchanged=sha(ROOT/"private/source/private/fit_53_A.json.gz")==protocol["parent_sha256"],
        candidate_forward_calls=0,new_seed_draws=0,new_worlds=0,test_worlds_read=0,
        scope="Necessary singleton safe-submit signs only. A feasible near-parent Belief does not establish Q-control safety or improved calibration.",
        total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-wall)
    save(out/"RESULT.json",result);print(json.dumps(result))
if __name__=="__main__":main()

