"""Known-world causal charge-column edit; excluded from frozen fresh64 protocol."""
from pathlib import Path
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import copy,hashlib,json,shutil,sys
import numpy as np
BASE=Path("/tmp/wsp77ebb_fit53_cloud_input_v3")
WORK=Path("/tmp/wsp77ebb_fit53_charge_causal")
shutil.copytree(BASE,WORK)
sys.path.insert(0,str(WORK))
import run_experiment as experiment
from run_experiment import Runner,save,canonical
r=Runner();parent=r.model
entry=json.loads((WORK/"SIGNATURES.jsonl").read_text().splitlines()[0])
public=json.loads(entry["signature"])
public.update(id="known_world_charge_column_causal_0",packets=[f"not_read_{j}.json" for j in range(6)],packet_sha256=["0"*64]*6)
w=r.prepare_world({"public":public,"split":"iid"},"known_world",0,True)
states=w["states"];groups={}
for i,s in enumerate(states):groups.setdefault(r.markov_key(s),[]).append(i)
equivalent=[]
max_other_input_difference=0.
for key,ix in groups.items():
    if np.ptp([states[i]["charges"] for i in ix])<=1e-12:continue
    x=w["inputs"][ix]
    max_other_input_difference=max(max_other_input_difference,float(np.max(np.ptp(np.delete(x,3,axis=1),axis=0))))
    assert np.all(x[:,3]==np.asarray([states[i]["charges"] for i in ix]))
    equivalent.append(ix)
assert max_other_input_difference==0.
weights=np.asarray(parent["network"]["w1"])
delta=-weights[:,3].copy();norm=float(np.linalg.norm(delta))
direct=copy.deepcopy(parent);dw=weights.copy();dw[:,3]=0.;direct["network"]["w1"]=dw.tolist()
seed=202612170803
rng=np.random.default_rng(seed)
random_delta=rng.normal(size=48);random_delta*=norm/np.linalg.norm(random_delta)
random=copy.deepcopy(parent);rw=weights.copy();rw[:,3]+=random_delta;random["network"]["w1"]=rw.tolist()
models={"no_edit":parent,"zero_charge_column":direct,"random_same_charge_column":random}
save(WORK/"results/INTERVENTION_BEFORE_SCORING.json",dict(
    scope="Previously exposed physical schedule; causal mechanism experiment, no fresh quality evidence.",
    world_signature_sha256=entry["sha256"],candidate_count=2,no_candidate_selection=True,
    edit="W1[:,3] only; 48 charge-input coefficients. No bias or other tensor changes.",
    direct_delta_norm=norm,random_delta_norm=float(np.linalg.norm(random_delta)),random_seed=seed,
    raw_parent_sha256=r.protocol["parent_gzip_sha256"],
    model_canonical_sha256={k:hashlib.sha256(canonical(m)).hexdigest() for k,m in models.items()},
    new_world_entropy_draws=0,all_state_gate="Reject any candidate with any negative exact all-state value under either fixed law. No optimization on this gate result."))
score=r.score(w,models,"known_world","interventions")
invariance={}
for name,model in models.items():
    actor=r.Actor(model);pred=[actor.predict(public,s) for s in states]
    q=np.asarray([p["q"] for p in pred]);belief=np.asarray([p["belief"] for p in pred])
    masks=np.asarray(w["masks"],bool);actions=np.where(masks,q,-np.inf).argmax(1)
    belief_span=qspan=gapspan=0.;mismatches=0
    for ix in equivalent:
        mask=masks[ix[0]]
        local=q[ix][:,mask];gaps=local-local[:,:1]
        belief_span=max(belief_span,float(np.ptp(belief[ix])))
        qspan=max(qspan,float(np.max(np.ptp(local,axis=0))))
        gapspan=max(gapspan,float(np.max(np.ptp(gaps,axis=0))))
        mismatches+=int(len(set(actions[ix].tolist()))>1)
    invariance[name]=dict(belief_max_span=belief_span,legal_q_max_span=qspan,
        action_gap_max_span=gapspan,action_disagreement_classes=mismatches)
    if name=="zero_charge_column":assert belief_span==qspan==gapspan==0. and mismatches==0
decisions={}
for name in models:
    a=score["laws"][name]
    passed=all(a[law]["all_state_negative_count"]==0 for law in ("learned","independent"))
    decisions[name]=dict(all_state_nonregression_passed=passed,
        verdict="parent_reference" if name=="no_edit" else ("known_world_gate_pass_only" if passed else "reject_and_rollback"),
        laws=a)
result=dict(schema="fit53-known-world-charge-causal-v1",parent_source_unchanged=
    hashlib.sha256(Path(r.protocol["parent"]).read_bytes()).hexdigest()==r.protocol["parent_gzip_sha256"],
    new_worlds=0,new_world_entropy_draws=0,states=len(states),nontrivial_equivalent_classes=len(equivalent),
    max_noncharge_input_difference=max_other_input_difference,
    changed_charge_column_words=int(np.count_nonzero(delta)),
    direct_delta_norm=norm,random_delta_norm=float(np.linalg.norm(random_delta)),
    invariance=invariance,decisions=decisions,full_forward_cost=r.counter,
    all_state_value_counter=r.count,
    causal_claim="With all other 84 input coordinates identical within these classes, zeroing W1 charge column removes the only differing neural input. Globally the network is independent of charges holding other inputs fixed.",
    limitations="One exposed world and two fixed declared laws; no fresh generalization, actual trading or wealth-sensitive NDU claim. Gate failures are not overridden by successful invariance repair.")
save(WORK/"results/CAUSAL_RESULTS.json",result)
out=Path("/workspace/scratch/77ebb15844ef/wsp77ebb_fit53/CHARGE_CAUSAL_RESULTS.json")
with out.open("x") as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False)
print(json.dumps(dict(states=len(states),equivalent=len(equivalent),delta_norm=norm,invariance=invariance,decisions=decisions)))
