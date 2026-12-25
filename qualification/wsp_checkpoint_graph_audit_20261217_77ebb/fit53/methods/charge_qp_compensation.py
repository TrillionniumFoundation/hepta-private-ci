"""Known-world charge invariance plus Q-only convex compensation.
No change to frozen fresh64 experiment; no neural-network backpropagation.
"""
from pathlib import Path
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import copy,hashlib,json,shutil,sys,time
import numpy as np
from scipy.optimize import LinearConstraint,minimize,nnls
BASE=Path("/tmp/wsp77ebb_fit53_cloud_input_v3")
WORK=Path("/tmp/wsp77ebb_fit53_charge_qp_compensation")
shutil.copytree(BASE,WORK);sys.path.insert(0,str(WORK))
from run_experiment import Runner,save,canonical,head
start=time.process_time();wall=time.perf_counter()
r=Runner();parent=r.model;parent_w1=np.asarray(parent["network"]["w1"])
entry=json.loads((WORK/"SIGNATURES.jsonl").read_text().splitlines()[0]);public=json.loads(entry["signature"])
public.update(id="known_world_charge_qp_compensation_0",packets=[f"not_read_{j}.json" for j in range(6)],packet_sha256=["0"*64]*6)
save(WORK/"results/QP_PROTOCOL_BEFORE_RESULTS.json",dict(
    schema="fit53-known-world-charge-invariance-q-compensation-v1",
    world_signature_sha256=entry["sha256"],source_parent_sha256=r.protocol["parent_gzip_sha256"],
    fixed_edit="Set all 48 W1[:,3] charge-input coefficients to exact zero.",
    editable_compensation="Only 147 coordinates W2[0:3,:] and b2[0:3], one global delta.",
    fixed="New hidden representation and Belief row remain frozen; STOP and terminal scores are fixed.",
    objective="Minimize 0.5 times squared Euclidean norm of Q compensation subject to all original legal argmax actions.",
    tie_rule="Original np.argmax selects lower action index. Lower-index competitors require positive separation; higher-index competitors permit equality.",
    numeric_margin_rule="For editable strict constraints use min(2^-20, original positive score gap/4). For editable non-strict constraints with original positive gap use min(2^-30, gap/4) as an explicit FP64 buffer. Original exact ties retain zero margin. Fixed-only STOP/terminal constraints keep the exact tie rule without artificial margin.",
    interpretation="Minimum norm in this explicitly buffered polyhedron; infeasibility would not automatically prove infeasibility of the unbuffered open argmax set.",
    solver=dict(name="SciPy SLSQP convex quadratic with analytic objective derivative and exact linear constraint Jacobian",
                ftol=1e-14,maxiter=1000),
    neural_backpropagation=False,new_worlds=0,new_world_seed_draws=0,
    acceptance="Require solver success, small primal/KKT residuals, original complete FP64 Actor actions equal parent on all 368 states, exact dual-law policy values equal, and all charge-equivalence class output spans zero.",
    no_candidate_grid_or_validation_selection=True,
    source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
w=r.prepare_world({"public":public,"split":"iid"},"known_world",0,True)
oldq=np.asarray([p["q"] for p in w["baseline_predictions"]]);masks=np.asarray(w["masks"],bool)
oldactions=np.where(masks,oldq,-np.inf).argmax(1)
zero=copy.deepcopy(parent);w1=parent_w1.copy();w1[:,3]=0.;zero["network"]["w1"]=w1.tolist()
actor=r.Actor(zero);features=[];zeroq=[]
for state in w["states"]:
    mass,bank,pub=actor.represent(public,state)
    hidden=np.tanh(actor.network["w1"]@np.r_[pub,mass,bank]+actor.network["b1"])
    features.append(np.r_[hidden,1.]);zeroq.append(actor.predict(public,state)["q"])
    r.counter["representation_feature_calls"]+=1;r.counter["full_actor_predict_calls"]+=1
features=np.asarray(features);zeroq=np.asarray(zeroq)
rows=[];rhs=[];metadata=[];fixed=[]
for i,(mask,chosen,h) in enumerate(zip(masks,oldactions,features)):
    chosen=int(chosen)
    for other in np.flatnonzero(mask):
        other=int(other)
        if other==chosen:continue
        strict=other<chosen
        original_gap=float(oldq[i,chosen]-oldq[i,other])
        assert original_gap>=0 and (not strict or original_gap>0)
        c=np.zeros((3,49))
        if chosen in (1,2,3):c[chosen-1]+=h
        if other in (1,2,3):c[other-1]-=h
        base_gap=float(zeroq[i,chosen]-zeroq[i,other])
        if not np.any(c):
            ok=base_gap>0 if strict else base_gap>=0
            fixed.append(dict(state=i,chosen=chosen,other=other,strict=strict,gap=base_gap,passed=bool(ok)))
            continue
        margin=min(2.**-20,original_gap/4) if strict else (min(2.**-30,original_gap/4) if original_gap>0 else 0.)
        rows.append(c.ravel());rhs.append(margin-base_gap)
        metadata.append(dict(state=i,chosen=chosen,other=other,strict=strict,
            original_gap=original_gap,zeroed_gap=base_gap,required_margin=margin))
C=np.asarray(rows);d=np.asarray(rhs)
np.savez_compressed(WORK/"results/QP_INPUTS.npz",C=C,rhs=d,new_hidden=features,old_q=oldq,zeroed_q=zeroq,legal=masks,old_actions=oldactions)
save(WORK/"results/CONSTRAINT_INDEX.json",dict(editable=metadata,fixed=fixed))
if not all(x["passed"] for x in fixed):
    save(WORK/"results/INFEASIBLE_FIXED_CONSTRAINTS.json",[x for x in fixed if not x["passed"]])
    raise SystemExit("fixed STOP/terminal constraints conflict; no Q edit can repair")
solver_start=time.process_time()
sol=minimize(lambda x:.5*float(x@x),np.zeros(147),jac=lambda x:x,
    constraints=[LinearConstraint(C,d,np.full(len(d),np.inf))],method="SLSQP",
    options=dict(ftol=1e-14,maxiter=1000,disp=False))
delta=np.asarray(sol.x);slack=C@delta-d
active=np.flatnonzero(slack<=1e-7)
dual=np.zeros(len(d))
if len(active):dual[active],_ = nnls(C[active].T,delta,maxiter=10000)
stationarity=delta-C.T@dual
primal=.5*float(delta@delta)
dual_objective=float(dual@d)-.5*float((C.T@dual)@(C.T@dual))
solver=dict(success=bool(sol.success),status=int(sol.status),message=str(sol.message),iterations=int(sol.nit),
    constraints=len(d),fixed_constraints=len(fixed),fixed_exact_ties=sum(x["gap"]==0 for x in fixed),
    primal_min_slack=float(slack.min()),stationarity_l2=float(np.linalg.norm(stationarity)),
    complementarity_max=float(np.max(np.abs(dual*slack))),dual_min=float(dual.min()),
    primal_objective=primal,dual_objective=dual_objective,duality_gap=primal-dual_objective,
    active_constraints=active.tolist(),positive_dual_count=int(np.count_nonzero(dual>1e-12)),
    compensation_delta_norm=float(np.linalg.norm(delta)),solver_cpu_seconds=time.process_time()-solver_start)
save(WORK/"results/QP_SOLVER.json",solver)
np.savez_compressed(WORK/"results/QP_SOLUTION.npz",delta_q=delta.reshape(3,49),dual=dual,slack=slack)
if not sol.success or slack.min() < -1e-10 or np.linalg.norm(stationarity)>1e-8:
    raise SystemExit("QP numerical certificate failed; candidate not accepted")
candidate=copy.deepcopy(zero);theta=head(parent);theta[:3]+=delta.reshape(3,49)
candidate["network"]["w2"]=theta[:,:48].tolist();candidate["network"]["b2"]=theta[:,48].tolist()
assert candidate["network"]["w2"][3]==zero["network"]["w2"][3]
assert candidate["network"]["b2"][3]==zero["network"]["b2"][3]
models={"no_edit":parent,"zero_charge_column":zero,"zero_charge_q_compensation":candidate}
save(WORK/"results/CANDIDATE_BEFORE_FULL_REPLAY.json",dict(
    models={k:hashlib.sha256(canonical(v)).hexdigest() for k,v in models.items()},
    changed_first_layer_words=int(np.count_nonzero(parent_w1[:,3])),
    changed_q_words=int(np.count_nonzero(delta)),
    total_delta_norm=float(np.sqrt(np.sum(parent_w1[:,3]**2)+np.sum(delta**2)))))
scores=r.score(w,models,"known_world","compensated")
f=np.load(WORK/"results/known_world/world_00_compensated_forwards.npz")
name="zero_charge_q_compensation"
action_matches=bool(np.array_equal(f[name+"_actions"],f["no_edit_actions"]))
exact_value_policy_identity=action_matches and all(scores["laws"][name][law]["all_state_negative_count"]==0
    and scores["laws"][name][law]["root_delta"]==0 and np.array_equal(f[name+"_"+law+"_values"],f["no_edit_"+law+"_values"])
    for law in ("learned","independent"))
groups={}
for i,state in enumerate(w["states"]):groups.setdefault(r.markov_key(state),[]).append(i)
groups=[ix for ix in groups.values() if np.ptp([w["states"][i]["charges"] for i in ix])>1e-12]
bs=qs=gaps=0.
for ix in groups:
    vals=f[name+"_q"][ix][:,masks[ix[0]]]
    bs=max(bs,float(np.ptp(f[name+"_belief"][ix])))
    qs=max(qs,float(np.max(np.ptp(vals,axis=0))))
    gaps=max(gaps,float(np.max(np.ptp(vals-vals[:,:1],axis=0))))
passed=action_matches and exact_value_policy_identity and bs==qs==gaps==0.
save(WORK/"results/private_compensated_checkpoint.json.gz",candidate,True)
result=dict(schema="fit53-known-world-invariance-qp-result-v1",known_world_gate_passed=passed,
    states=len(w["states"]),equivalence_classes=len(groups),full_fp64_actions_equal_parent=action_matches,
    exact_dual_law_policy_value_identity=exact_value_policy_identity,
    unchanged_belief_relative_to_zeroed_model=bool(np.array_equal(f[name+"_belief"],f["zero_charge_column_belief"])),
    invariance=dict(belief_max_span=bs,legal_q_max_span=qs,action_gap_max_span=gaps),
    solver=solver,scores=scores,full_forward_cost=r.counter,exact_value_counter=r.count,
    total_cpu_seconds=time.process_time()-start,total_wall_seconds=time.perf_counter()-wall,
    source_checkpoint_unchanged=hashlib.sha256(Path(r.protocol["parent"]).read_bytes()).hexdigest()==r.protocol["parent_gzip_sha256"],
    new_worlds=0,new_world_entropy_draws=0,neural_backpropagation=False,
    scope="Complete charge-invariance repair and original policy retention on one exposed world only; equal quality there, no fresh/general NDU or production acceptance claim.",
    minimality_scope="Convex minimum-norm Q compensation inside the predeclared numerically buffered argmax polyhedron, audited by approximate KKT and exact original FP64 policy replay. Not a global nonconvex weight minimum.")
save(WORK/"results/QP_COMPENSATION_RESULTS.json",result)
out=Path("/workspace/scratch/77ebb15844ef/wsp77ebb_fit53/QP_COMPENSATION_RESULTS.json")
with out.open("x") as stream:json.dump(result,stream,indent=2,sort_keys=True,allow_nan=False)
print(json.dumps(dict(passed=passed,solver=solver,invariance=result["invariance"],
    action_matches=action_matches,value_identity=exact_value_policy_identity,
    total_cpu_seconds=result["total_cpu_seconds"],total_wall_seconds=result["total_wall_seconds"])))
if not passed:raise SystemExit("FP64 replay or invariance failed; rollback")
