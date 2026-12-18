"""Non-random CTMC/gauge and sunk-charge audit of the pinned fit53 checkpoint.

Uses one previously exposed catalogue schedule; no fresh entropy or selection.
"""
from pathlib import Path
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import copy,hashlib,importlib.util,json,sys
import numpy as np
from scipy.linalg import expm,expm_frechet
ROOT=Path(__file__).resolve().parent
PACK=Path("/tmp/wsp77ebb_fit53_cloud_input_v3")
sys.path.insert(0,str(PACK))
from run_experiment import Runner,canonical,head
spec=importlib.util.spec_from_file_location("original_joint_law",ROOT/"original_sources/joint_law.py")
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
r=Runner();model=r.model;raw=np.asarray(model["core"]["raw"])
law=module.IndependentLaw(raw,31);physical=law.physical
result=dict(schema="fit53-static-structure-and-full-policy-gauge-v1",new_entropy_draws=0,
    new_fresh_worlds=0,parent_sha256=r.protocol["parent_gzip_sha256"],
    source_joint_deploy_sha256=r.pins["joint_deploy.py"]["sha256"],
    source_joint_law_sha256=r.pins["joint_law.py"]["sha256"],core={},jacobian={},gauge_checks={})
jac=[]
for drive in (-1,0,1):
    q=np.asarray(model["core"]["generators"][str(drive)])
    hit=np.linalg.solve(-q[:31,:31],q[:31,31:]);mean=np.linalg.solve(-q[:31,:31],np.ones(31))
    reset=q[31:,:31]/(-np.diag(q)[31:,None])
    result["core"][str(drive)]=dict(generator_reconstruction_max=float(np.max(np.abs(q-law.generator(drive)))),
        hitting_probability_sum_max_error=float(np.max(abs(hit.sum(1)-1))),
        reset_row_sum_max_error=float(np.max(abs(reset.sum(1)-1))),
        lower_reset_mean=float(reset[0]@law.u[:31]),upper_reset_mean=float(reset[1]@law.u[:31]),
        mean_first_passage_min=float(mean.min()))
    for dt in sorted(set(t["dt"] for t in model["core"]["tables"])):
        cols=[]
        for j in range(8):
            a=raw.copy();b=raw.copy();a[j]+=1e-5;b[j]-=1e-5
            dq=(module.IndependentLaw(a,31).generator(drive)-module.IndependentLaw(b,31).generator(drive))/(2e-5)
            cols.append(expm_frechet(dt*q,dt*dq,compute_expm=False).ravel())
        jac.append(np.stack(cols,axis=1))
jac=np.concatenate(jac);_,s,vt=np.linalg.svd(jac,full_matrices=False)
sigmoid=lambda x:1/(1+np.exp(-x))
gauge_tangent=np.zeros(8)
gauge_tangent[0]=physical["boundary"]/(.4*sigmoid(raw[0])*(1-sigmoid(raw[0])))
gauge_tangent[1]=physical["diffusion"]/(.45*sigmoid(raw[1])*(1-sigmoid(raw[1])))
gauge_tangent[2]=physical["gain"]/(.9*(1-np.tanh(raw[2])**2))
gauge_tangent[3]=physical["drift_bias"]/(.2*(1-np.tanh(raw[3])**2))
gauge_tangent/=np.linalg.norm(gauge_tangent)
result["jacobian"]=dict(shape=list(jac.shape),singular_values=s.tolist(),rank=int(np.linalg.matrix_rank(jac)),
    condition=float(s[0]/s[-1]),analytic_gauge_direction=gauge_tangent.tolist(),
    cosine_with_smallest_singular_direction=float(abs(gauge_tangent@vt[-1])),
    gauge_direction_derivative_norm=float(np.linalg.norm(jac@gauge_tangent)))
entry=json.loads((PACK/"SIGNATURES.jsonl").read_text().splitlines()[0]);public=json.loads(entry["signature"])
public.update(id="static_gauge_prior_exposed_0",packets=[f"not_read_{j}.json" for j in range(6)],packet_sha256=["0"*64]*6)
states=sorted(r.planning["enumerate_states"](r.ctx,public,True,25000).values(),key=lambda x:x["tick"])
masks=np.asarray([r.ctx.legal(public,state) for state in states])
base=[r.baseactor.predict(public,state) for state in states]
base_q=np.asarray([x["q"] for x in base])
base_actions=np.where(masks,base_q,-np.inf).argmax(1)
logit=lambda x:np.log(x/(1-x))
for scale in (.99,.999,1.001,1.01):
    new=raw.copy()
    new[0]=logit((scale*physical["boundary"]-.8)/.4)
    new[1]=logit((scale*physical["diffusion"]-.35)/.45)
    new[2]=np.arctanh(scale*physical["gain"]/.9)
    new[3]=np.arctanh(scale*physical["drift_bias"]/.2)
    transformed=module.IndependentLaw(new,31)
    artifact=copy.deepcopy(model);artifact["core"]["raw"]=new.tolist()
    artifact["core"]["physical"]=transformed.physical
    artifact["core"]["generators"]={str(d):transformed.generator(d).tolist() for d in (-1,0,1)}
    artifact["core"]["tables"]=[dict(dt=t["dt"],drive=t["drive"],
        matrix=expm(t["dt"]*transformed.generator(t["drive"])).tolist()) for t in model["core"]["tables"]]
    actor=r.Actor(artifact);pred=[actor.predict(public,state) for state in states]
    q=np.asarray([x["q"] for x in pred]);actions=np.where(masks,q,-np.inf).argmax(1)
    result["gauge_checks"][str(scale)]=dict(raw_delta_l2=float(np.linalg.norm(new-raw)),
        generator_max_difference=max(float(np.max(abs(law.generator(d)-transformed.generator(d)))) for d in (-1,0,1)),
        stored_transition_max_difference=max(float(np.max(abs(np.asarray(a["matrix"])-b["matrix"])))
            for a,b in zip(artifact["core"]["tables"],model["core"]["tables"])),
        full_forward_q_max_difference=float(np.max(abs(q-base_q))),
        full_forward_belief_max_difference=max(abs(a["belief"]-b["belief"]) for a,b in zip(pred,base)),
        full_forward_mass_max_difference=max(float(np.max(abs(np.asarray(a["mass"])-b["mass"]))) for a,b in zip(pred,base)),
        full_forward_bank_max_difference=max(float(np.max(abs(np.asarray(a["bank"])-b["bank"]))) for a,b in zip(pred,base)),
        changed_actions=int(np.count_nonzero(actions!=base_actions)))
groups={}
for i,state in enumerate(states):groups.setdefault(r.markov_key(state),[]).append(i)
oracle=r.ctx.Oracle(public,r.ownlaw,model["confusion"])
charge=dict(nontrivial_classes=0,action_disagreement_classes=0,max_target_q_span=0.,
            max_belief_span=0.,max_q_span=0.,max_action_gap_span=0.)
witness=[]
for key,indices in groups.items():
    if np.ptp([states[i]["charges"] for i in indices])<=1e-12:continue
    qs=base_q[indices];p=np.asarray([base[i]["belief"] for i in indices])
    target=np.asarray([oracle.q(states[i]) for i in indices]);mask=masks[indices[0]]
    target_span=float(np.max(np.ptp(target[:,mask],axis=0)))
    gaps=qs[:,mask]-qs[:,mask][:,:1]
    charge["nontrivial_classes"]+=1
    mismatch=len(set(base_actions[indices].tolist()))>1
    charge["action_disagreement_classes"]+=int(mismatch)
    charge["max_target_q_span"]=max(charge["max_target_q_span"],target_span)
    charge["max_belief_span"]=max(charge["max_belief_span"],float(np.ptp(p)))
    charge["max_q_span"]=max(charge["max_q_span"],float(np.max(np.ptp(qs[:,mask],axis=0))))
    charge["max_action_gap_span"]=max(charge["max_action_gap_span"],float(np.max(np.ptp(gaps,axis=0))))
    if mismatch:witness.append(dict(state_indices=indices,charges=[states[i]["charges"] for i in indices],
        actions=base_actions[indices].tolist(),beliefs=p.tolist()))
result["sunk_charge_old_world"]=charge
result["old_world"]=dict(catalogue_signature_sha256=entry["sha256"],states=len(states))
result["sunk_charge_scope"]="Original Oracle.q labels utility-to-go and charges only incremental future fees; actual past charges are excluded. A shared shift of all six Q values would preserve policy, but action-gap and Belief variation are separately audited. This is not a statement about wealth-dependent nonlinear NDU tasks."
result["gauge_scope"]="Actor renewal branch uses fixed normalized coordinates, prior distance, stored transitions, public43 and heads only; no raw/physical scalar input. Exact real-arithmetic scale invariance extends to the full predict function. Floating point and exact action ties need separate measured verification; no universal binary64 action-invariance claim."
out=ROOT/"STATIC_STRUCTURAL_RESULTS.json"
with out.open("x") as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False)
with (ROOT/"STATIC_CHARGE_WITNESSES.json").open("x") as f:json.dump(witness,f,indent=2)
print(json.dumps(dict(jacobian=result["jacobian"],gauge_checks=result["gauge_checks"],sunk_charge=charge)))
