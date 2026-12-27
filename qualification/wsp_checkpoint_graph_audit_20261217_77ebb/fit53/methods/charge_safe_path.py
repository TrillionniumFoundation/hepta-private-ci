"""Fixed 65-point known-world charge attenuation scan; no fresh-world claim."""
from pathlib import Path
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import copy,hashlib,json,shutil,sys,time
import numpy as np
from fractions import Fraction as F
BASE=Path("/tmp/wsp77ebb_fit53_cloud_input_v3")
WORK=Path("/tmp/wsp77ebb_fit53_charge_safe_path")
shutil.copytree(BASE,WORK);sys.path.insert(0,str(WORK))
from run_experiment import Runner,save,canonical
from fixed_value_core import evaluate
start=time.process_time();wall=time.perf_counter()
r=Runner();parent=r.model;weights=np.asarray(parent["network"]["w1"]);column=weights[:,3]
entry=json.loads((WORK/"SIGNATURES.jsonl").read_text().splitlines()[0]);public=json.loads(entry["signature"])
public.update(id="known_world_charge_safe_path_0",packets=[f"not_read_{j}.json" for j in range(6)],packet_sha256=["0"*64]*6)
save(WORK/"results/GRID_PROTOCOL_BEFORE_RESULTS.json",dict(
    schema="fit53-known-world-charge-attenuation-grid-v1",source_parent_sha256=r.protocol["parent_gzip_sha256"],
    exposed_signature_sha256=entry["sha256"],alpha_grid=[k/64 for k in range(65)],
    candidate_rule="Only W1[:,3] becomes (1-alpha) times its source value; all other words fixed.",
    gate="Exact all-state value of a candidate must not fall below parent under either fixed law.",
    scope="Maximum safe tested grid point, not a continuous global optimum or fresh quality guarantee.",
    exact_invariance_constraint="Structural W1[:,3]=0 requires alpha=1 because original column is nonzero.",
    no_seed_draw=True,no_policy_or_protocol_change_to_fresh64=True,
    fixed_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
w=r.prepare_world({"public":public,"split":"iid"},"known_world",0,True)
models={"no_edit":parent}
for k in range(1,65):
    model=copy.deepcopy(parent);matrix=weights.copy();matrix[:,3]*=1-k/64
    model["network"]["w1"]=matrix.tolist();models[f"alpha_{k:02d}"]=model
scores=r.score(w,models,"known_world","grid65")
arrays=np.load(WORK/"results/known_world/world_00_grid65_forwards.npz")
groups={}
for i,state in enumerate(w["states"]):groups.setdefault(r.markov_key(state),[]).append(i)
groups=[ix for ix in groups.values() if np.ptp([w["states"][i]["charges"] for i in ix])>1e-12]
rows=[]
for k,name in enumerate(models):
    legal=np.asarray(w["masks"]);q=arrays[name+"_q"];belief=arrays[name+"_belief"]
    pspan=gspan=0.
    for ix in groups:
        x=q[ix][:,legal[ix[0]]];gaps=x-x[:,:1]
        pspan=max(pspan,float(np.ptp(belief[ix])));gspan=max(gspan,float(np.max(np.ptp(gaps,axis=0))))
    a=scores["laws"][name]
    rows.append(dict(alpha=k/64,arm=name,delta_norm=float(k/64*np.linalg.norm(column)),
        exact_all_state_nonregression=all(a[law]["all_state_negative_count"]==0 for law in ("learned","independent")),
        belief_class_max_span=pspan,action_gap_class_max_span=gspan,laws=a))
safe=[row for row in rows if row["exact_all_state_nonregression"]]
maximum=max(safe,key=lambda row:row["alpha"])
first_unsafe=next((row["alpha"] for row in rows if not row["exact_all_state_nonregression"]),None)
# State 68 was observed in the prior exposed-world causal experiment; this
# does not select or filter the 65 candidate evaluation rows.
index=68;state=w["states"][index];values={}
base_actions=arrays["no_edit_actions"].astype(int).tolist()
for lawname,law in w["laws"].items():
    v=evaluate(law,base_actions,r.count,100000,1000000000)
    qa=[]
    for a in range(6):
        if not law["masks"][index][a]:qa.append(None);continue
        q=law["rewards"][index][a] if a in (0,4,5) else sum((p*(v[ch]-fee) for p,ch,fee in law["edges"][index][a]),F(0))
        qa.append(q)
    values[lawname]=dict(parent_value=float(v[index]),parent_value_exact=str(v[index]),
        read_Q_to_parent_future=float(qa[2]),read_Q_exact=str(qa[2]),
        wait_Q_to_parent_future=float(qa[1]),wait_Q_exact=str(qa[1]),
        read_minus_wait=float(qa[2]-qa[1]),read_minus_wait_exact=str(qa[2]-qa[1]))
margin_trace=[dict(alpha=row["alpha"],
    predicted_read_minus_wait=float(arrays[row["arm"]+"_q"][index,2]-arrays[row["arm"]+"_q"][index,1]),
    chosen_action=int(arrays[row["arm"]+"_actions"][index])) for row in rows]
# A real-arithmetic Lipschitz bound is reported separately, not presented as
# a binary64 certified maximum. Exact candidate acceptance uses the saved
# original full forwards plus exact task values above.
q0=arrays["no_edit_q"];masks=np.asarray(w["masks"])
w2=np.asarray(parent["network"]["w2"])
row_lipschitz=np.r_[0.,np.sum(np.abs(w2[:3]*column),axis=1),
                    .5*np.sum(np.abs(w2[3]*column)),.5*np.sum(np.abs(w2[3]*column))]
limits=[]
for i,s in enumerate(w["states"]):
    old=int(base_actions[i]);charge=abs(s["charges"])
    for other in np.flatnonzero(masks[i]):
        if other==old:continue
        lip=charge*(row_lipschitz[old]+row_lipschitz[other])
        margin=q0[i,old]-q0[i,other]
        if lip>0:limits.append((float(margin/lip),i,old,int(other),float(margin),float(lip)))
limit=min(limits)
result=dict(schema="fit53-known-world-charge-safe-path-v1",states=len(w["states"]),grid_points=len(rows),
    exposed_signature_sha256=entry["sha256"],all_rows=rows,maximum_tested_safe=maximum,
    first_unsafe_grid_alpha=first_unsafe,all_safe_alphas=[row["alpha"] for row in safe],
    exact_structural_invariance_and_all_state_safety_feasible_on_this_path=False,
    infeasibility_reason="Exact structural charge invariance requires alpha=1; that candidate failed the exact all-state retention check.",
    critical_state=dict(index=index,state=state,baseline_action=int(base_actions[index]),
        true_action_values_to_parent_future=values,predicted_margin_trace=margin_trace),
    conservative_real_arithmetic_action_preservation_bound=dict(alpha_below=limit[0],state=limit[1],base_action=limit[2],
        competitor=limit[3],baseline_margin=limit[4],lipschitz_bound=limit[5],
        caveat="Real arithmetic tanh/sigmoid Lipschitz bound using stored input/weights; not a complete outward-rounded binary64 certificate."),
    cost=r.counter,exact_value_cost=r.count,cpu_seconds=time.process_time()-start,wall_seconds=time.perf_counter()-wall,
    fresh_worlds=0,new_world_seed_draws=0,continuum_maximum_claim=False,ndu_global_guarantee=False)
save(WORK/"results/SAFE_PATH_RESULTS.json",result)
out=Path("/workspace/scratch/77ebb15844ef/wsp77ebb_fit53/CHARGE_SAFE_PATH_RESULTS.json")
with out.open("x") as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False)
print(json.dumps(dict(maximum_safe_alpha=maximum["alpha"],first_unsafe=first_unsafe,
    safe_grid_points=len(safe),baseline_invariance=rows[0]["belief_class_max_span"],
    maximum_safe_invariance=maximum["belief_class_max_span"],critical_values=values,
    baseline_predicted_margin=margin_trace[0],real_bound=limit,
    cpu_seconds=result["cpu_seconds"],wall_seconds=result["wall_seconds"])))
