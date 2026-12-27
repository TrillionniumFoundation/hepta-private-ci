"""Charge invariance repaired with exact baseline-policy safe action constraints.
One previously exposed world, two fixed laws, no fresh64 data and no neural BP.
"""
from pathlib import Path
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import copy,hashlib,json,shutil,sys,time
import numpy as np
from fractions import Fraction as F
from scipy.optimize import LinearConstraint,minimize,nnls
BASE=Path("/tmp/wsp77ebb_fit53_cloud_input_v3")
WORK=Path("/tmp/wsp77ebb_fit53_charge_value_safe_qp")
shutil.copytree(BASE,WORK);sys.path.insert(0,str(WORK))
from run_experiment import Runner,save,canonical,head
from fixed_value_core import evaluate
start=time.process_time();wall=time.perf_counter()
r=Runner();parent=r.model;entry=json.loads((WORK/"SIGNATURES.jsonl").read_text().splitlines()[0])
public=json.loads(entry["signature"]);public.update(id="known_world_charge_value_safe_qp_0",
    packets=[f"not_read_{j}.json" for j in range(6)],packet_sha256=["0"*64]*6)
save(WORK/"results/VALUE_SAFE_PROTOCOL_BEFORE_RESULTS.json",dict(
    schema="fit53-known-world-charge-value-safe-qp-v1",parent_sha256=r.protocol["parent_gzip_sha256"],
    exposed_world_signature_sha256=entry["sha256"],
    fixed_edit="W1 charge column index3 set to exact zero. New hidden representation and Belief output frozen.",
    safe_set="For each state intersect the legal actions whose exact Q_base under each of the two laws is >= exact V_base. Q_base uses parent-policy continuation values, never optimal/oracle Q.",
    grouping="Exact binary64 new augmented hidden vector plus legal mask; fixed Belief/terminal scores verified equal within every group.",
    group_selection="Intersect all member safe sets. Preserve a common parent action where present. Otherwise maximize the minimum exact advantage across group states and both laws, break ties by smaller action index.",
    empty_group="Retain complete conflict evidence and stop without editing or retuning.",
    qp="Single minimum 0.5||delta_Q147||^2 convex program for the fixed group actions; no disjunctive/global nonlinear optimum claim.",
    margins="Only constraints involving editable continuation Q receive margins: lower-index competitors use min(2^-20,positive old gap/4) when retaining parent, otherwise2^-20; higher-index competitors use min(2^-30,positive old gap/4) when retaining parent, zero for exact original ties, otherwise2^-30. Pure fixed STOP/terminal scores use exact argmax tie rule without uniform margin.",
    solver=dict(name="SciPy SLSQP",ftol=1e-14,maxiter=1000,analytic_quadratic_derivative=True),
    acceptance="Numerical QP certificate; original FP64 Actor exactly selects compiled actions; every actual action belongs to its exact safe set; exact full dual-law value nonregression and charge invariance.",
    new_worlds=0,new_world_seed_draws=0,neural_backpropagation=False,
    source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
w=r.prepare_world({"public":public,"split":"iid"},"known_world",0,True)
states=w["states"];masks=np.asarray(w["masks"],bool)
oldq=np.asarray([p["q"] for p in w["baseline_predictions"]]);oldactions=np.where(masks,oldq,-np.inf).argmax(1)
base_values={};action_values={}
for lawname,law in w["laws"].items():
    values=evaluate(law,oldactions.astype(int).tolist(),r.count,100000,1000000000);base_values[lawname]=values
    qs=[]
    for i in range(len(states)):
        row=[]
        for a in range(6):
            if not law["masks"][i][a]:row.append(None);continue
            q=law["rewards"][i][a] if a in (0,4,5) else sum((p*(values[ch]-fee) for p,ch,fee in law["edges"][i][a]),F(0))
            row.append(q)
        assert row[int(oldactions[i])]==values[i];qs.append(row)
    action_values[lawname]=qs
safe=[]
for i in range(len(states)):
    row={a for a in range(6) if masks[i,a] and all(action_values[law][i][a]>=base_values[law][i] for law in base_values)}
    assert int(oldactions[i]) in row;safe.append(row)
save(WORK/"results/EXACT_BASELINE_ACTION_VALUES.json.gz",dict(values=base_values,action_values=action_values,safe_actions=[sorted(s) for s in safe]),True)
zero=copy.deepcopy(parent);w1=np.asarray(parent["network"]["w1"]).copy();charge_column=w1[:,3].copy();w1[:,3]=0.;zero["network"]["w1"]=w1.tolist()
actor=r.Actor(zero);features=[];zeroq=[]
for state in states:
    mass,bank,pub=actor.represent(public,state)
    h=np.r_[np.tanh(actor.network["w1"]@np.r_[pub,mass,bank]+actor.network["b1"]),1.]
    features.append(h);zeroq.append(actor.predict(public,state)["q"])
    r.counter["representation_feature_calls"]+=1;r.counter["full_actor_predict_calls"]+=1
features=np.asarray(features);zeroq=np.asarray(zeroq)
groups={}
for i in range(len(states)):
    key=features[i].astype("<f8").tobytes()+masks[i].astype(np.uint8).tobytes()
    groups.setdefault(key,[]).append(i)
chosen=np.zeros(len(states),dtype=int);group_reports=[];conflicts=[]
for indices in groups.values():
    for i in indices:assert np.array_equal(zeroq[i],zeroq[indices[0]])
    shared=set.intersection(*(safe[i] for i in indices))
    parents=set(int(oldactions[i]) for i in indices)
    if not shared:
        conflicts.append(dict(states=indices,parent_actions=sorted(parents),safe_sets=[sorted(safe[i]) for i in indices]));continue
    if len(parents)==1 and next(iter(parents)) in shared:action=next(iter(parents));reason="preserve_common_parent"
    else:
        def worst(a):return min(action_values[law][i][a]-base_values[law][i] for i in indices for law in base_values)
        action=max(sorted(shared),key=lambda a:(worst(a),-a));reason="max_min_exact_advantage"
    for i in indices:chosen[i]=action
    group_reports.append(dict(states=indices,parent_actions=sorted(parents),shared_safe_actions=sorted(shared),
        chosen_action=action,reason=reason,
        worst_exact_advantage=str(min(action_values[law][i][action]-base_values[law][i] for i in indices for law in base_values))))
save(WORK/"results/REPRESENTATION_GROUPS_AND_CHOICES.json",group_reports)
if conflicts:
    save(WORK/"results/EMPTY_SAFE_SET_CONFLICTS.json",conflicts)
    raise SystemExit("empty group safe-action intersection; no retuning")
C=[];rhs=[];meta=[];fixed=[]
for i,(mask,a,h) in enumerate(zip(masks,chosen,features)):
    a=int(a)
    for b in np.flatnonzero(mask):
        b=int(b)
        if b==a:continue
        strict=b<a;coef=np.zeros((3,49))
        if a in (1,2,3):coef[a-1]+=h
        if b in (1,2,3):coef[b-1]-=h
        base_gap=float(zeroq[i,a]-zeroq[i,b])
        if not np.any(coef):
            fixed.append(dict(state=i,chosen=a,other=b,strict=strict,gap=base_gap,
                passed=bool(base_gap>0 if strict else base_gap>=0)));continue
        retained=a==int(oldactions[i]);old_gap=float(oldq[i,a]-oldq[i,b])
        if strict:margin=min(2.**-20,old_gap/4) if retained and old_gap>0 else 2.**-20
        else:margin=(min(2.**-30,old_gap/4) if old_gap>0 else 0.) if retained else 2.**-30
        C.append(coef.ravel());rhs.append(margin-base_gap)
        meta.append(dict(state=i,chosen=a,other=b,strict=strict,retained_parent=retained,required_margin=margin))
C=np.asarray(C);rhs=np.asarray(rhs)
save(WORK/"results/CONSTRAINT_INDEX.json",dict(editable=meta,fixed=fixed))
np.savez_compressed(WORK/"results/QP_INPUTS.npz",C=C,rhs=rhs,new_hidden=features,old_actions=oldactions,compiled_actions=chosen,zeroed_q=zeroq)
if not all(x["passed"] for x in fixed):
    save(WORK/"results/FIXED_SCORE_CONFLICTS.json",[x for x in fixed if not x["passed"]])
    raise SystemExit("selected safe actions not realizable by fixed terminal scores")
solver_start=time.process_time()
sol=minimize(lambda x:.5*float(x@x),np.zeros(147),jac=lambda x:x,
    constraints=[LinearConstraint(C,rhs,np.full(len(rhs),np.inf))],method="SLSQP",options=dict(ftol=1e-14,maxiter=1000,disp=False))
delta=np.asarray(sol.x);slack=C@delta-rhs;active=np.flatnonzero(slack<=1e-7)
dual=np.zeros(len(rhs))
if len(active):dual[active],_=nnls(C[active].T,delta,maxiter=10000)
stationarity=delta-C.T@dual;primal=.5*float(delta@delta);dobj=float(dual@rhs)-.5*float((C.T@dual)@(C.T@dual))
solver=dict(success=bool(sol.success),status=int(sol.status),message=str(sol.message),iterations=int(sol.nit),
    constraints=len(rhs),fixed_constraints=len(fixed),primal_min_slack=float(slack.min()),stationarity_l2=float(np.linalg.norm(stationarity)),
    complementarity_max=float(np.max(np.abs(dual*slack))),dual_min=float(dual.min()),primal_objective=primal,
    dual_objective=dobj,duality_gap=primal-dobj,compensation_delta_norm=float(np.linalg.norm(delta)),
    positive_dual_count=int(np.count_nonzero(dual>1e-12)),active_constraints=active.tolist(),solver_cpu_seconds=time.process_time()-solver_start)
save(WORK/"results/QP_SOLVER.json",solver)
np.savez_compressed(WORK/"results/QP_SOLUTION.npz",delta_q=delta.reshape(3,49),dual=dual,slack=slack)
if not sol.success or slack.min()<-1e-10 or np.linalg.norm(stationarity)>1e-8:
    raise SystemExit("value-safe QP failed numerical certificate; no acceptance")
candidate=copy.deepcopy(zero);theta=head(parent);theta[:3]+=delta.reshape(3,49)
candidate["network"]["w2"]=theta[:,:48].tolist();candidate["network"]["b2"]=theta[:,48].tolist()
assert candidate["network"]["w2"][3]==zero["network"]["w2"][3] and candidate["network"]["b2"][3]==zero["network"]["b2"][3]
save(WORK/"results/CANDIDATE_BEFORE_REPLAY.json",dict(canonical_sha256=hashlib.sha256(canonical(candidate)).hexdigest(),
    q_delta_norm=float(np.linalg.norm(delta)),total_delta_norm=float(np.sqrt(np.sum(charge_column**2)+np.sum(delta**2))),
    changed_q_words=int(np.count_nonzero(delta)),changed_first_layer_words=int(np.count_nonzero(charge_column))))
scores=r.score(w,{"no_edit":parent,"zero_charge_column":zero,"value_safe_compensation":candidate},"known_world","value_safe")
arrays=np.load(WORK/"results/known_world/world_00_value_safe_forwards.npz");name="value_safe_compensation";actual=arrays[name+"_actions"]
labels_match=bool(np.array_equal(actual,chosen));actual_all_safe=all(int(a) in safe[i] for i,a in enumerate(actual))
bs=qs=gs=0.
for indices in groups.values():
    b=arrays[name+"_belief"][indices];q=arrays[name+"_q"][indices][:,masks[indices[0]]];gap=q-q[:,:1]
    bs=max(bs,float(np.ptp(b)));qs=max(qs,float(np.max(np.ptp(q,axis=0))));gs=max(gs,float(np.max(np.ptp(gap,axis=0))))
law_summary={}
for law in base_values:
    d=arrays[name+"_"+law+"_values"]-arrays["no_edit_"+law+"_values"]
    law_summary[law]=dict(root_delta=scores["laws"][name][law]["root_delta"],
        exact_negative_state_count=scores["laws"][name][law]["all_state_negative_count"],
        positive_state_count=int(np.count_nonzero(d>0)),minimum_delta=scores["laws"][name][law]["all_state_min_delta"],maximum_delta=float(d.max()))
passed=labels_match and actual_all_safe and bs==qs==gs==0 and all(x["exact_negative_state_count"]==0 for x in law_summary.values())
save(WORK/"results/private_value_safe_checkpoint.json.gz",candidate,True)
result=dict(schema="fit53-known-world-charge-invariance-value-safe-qp-result-v1",known_world_certificate_passed=passed,
    states=len(states),representation_groups=len(groups),multiple_member_groups=sum(len(g)>1 for g in groups.values()),
    parent_action_conflict_groups=[g for g in group_reports if len(g["parent_actions"])>1],
    compiled_changed_actions=int(np.count_nonzero(chosen!=oldactions)),actual_changed_actions=int(np.count_nonzero(actual!=oldactions)),
    actual_actions_match_compiled=labels_match,actual_actions_all_in_exact_safe_sets=actual_all_safe,
    unchanged_belief_from_zeroed_model=bool(np.array_equal(arrays[name+"_belief"],arrays["zero_charge_column_belief"])),
    invariance=dict(belief_max_span=bs,legal_q_max_span=qs,action_gap_max_span=gs),
    solver=solver,law_summary=law_summary,scores=scores,
    proof="Backward induction on the finite DAG: actual chosen actions in safe sets imply Q_base(s,a_new)>=V_base(s); improved child values imply V_new(s)>=Q_base(s,a_new)>=V_base(s), separately for each fixed law.",
    scope="One exposed world and two fixed declared laws; exact finite-law state-value preservation, no fresh generalization or nonlinear NDU/production acceptance.",
    parent_source_unchanged=hashlib.sha256(Path(r.protocol["parent"]).read_bytes()).hexdigest()==r.protocol["parent_gzip_sha256"],
    new_worlds=0,new_world_seed_draws=0,neural_backpropagation=False,
    full_forward_cost=r.counter,exact_value_counter=r.count,total_cpu_seconds=time.process_time()-start,total_wall_seconds=time.perf_counter()-wall)
save(WORK/"results/VALUE_SAFE_QP_RESULTS.json",result)
out=Path("/workspace/scratch/77ebb15844ef/wsp77ebb_fit53/VALUE_SAFE_QP_RESULTS.json")
with out.open("x") as stream:json.dump(result,stream,indent=2,sort_keys=True,allow_nan=False)
print(json.dumps(dict(passed=passed,groups=len(groups),conflicting_groups=result["parent_action_conflict_groups"],
    changed_actions=result["actual_changed_actions"],solver=solver,invariance=result["invariance"],laws=law_summary,
    cpu_seconds=result["total_cpu_seconds"],wall_seconds=result["total_wall_seconds"])))
if not passed:raise SystemExit("full original FP64 replay or exact nonregression certificate failed")
