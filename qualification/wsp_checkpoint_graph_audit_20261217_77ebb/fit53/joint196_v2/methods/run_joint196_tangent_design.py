"""Design-set-only joint Q147+Belief49 conservative cell feasibility.
No seed generation, no test partition reads, no neural-network backpropagation.
The solver proposes floating weights; exact rational checks and the original
complete Actor decide whether that proposal qualifies on the design states.
"""
from pathlib import Path
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
import argparse,copy,datetime,gzip,hashlib,io,json,sys,time
from fractions import Fraction as F
import numpy as np
from scipy.optimize import linprog,minimize,LinearConstraint
import scipy
from joint196_tangent_compiler import compile_cell,encode_rows,check_linear,check_norm,norm_separation_certificate
ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/"private/source"
sys.path.insert(0,str(SOURCE/"vendor"))
from original import load_context
from fixed_value_core import prepare_law,evaluate
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def save(p,v,zipped=False):
    p.parent.mkdir(parents=True,exist_ok=True)
    b=canonical(v)+b"\n"
    if zipped:
        with p.open("xb") as f:
            with gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as z:z.write(b)
    else:
        with p.open("xb") as f:f.write(b)
def head(m):return np.c_[np.asarray(m["network"]["w2"],float),np.asarray(m["network"]["b2"],float)].ravel()
def wordkey(h,mask):return np.asarray(h,dtype="<f8").tobytes(),tuple(mask)
def active_q(law,base,i,a):
    if a in (0,4,5):return law["rewards"][i][a]
    return sum((p*(base[ch]-fee) for p,ch,fee in law["edges"][i][a]),F(0))
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--stage",choices=["old","design33"],required=True);a=ap.parse_args()
    protocol=json.loads((ROOT/"METHOD_V2_FROZEN.json").read_text())
    assert sha(Path(__file__))==protocol["runner_sha256"]
    assert sha(ROOT/"src/joint196_tangent_compiler.py")==protocol["compiler_sha256"]
    out=ROOT/"results_v2"/a.stage;out.mkdir(parents=True,exist_ok=False)
    startcpu=time.process_time();startwall=time.perf_counter()
    save(out/"STARTED.json",dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),stage=a.stage,
        protocol_sha256=sha(ROOT/"METHOD_V2_FROZEN.json"),numpy=np.__version__,scipy=scipy.__version__,python=sys.version,
        test_worlds_read=0,new_seed_draws=0,device="CPU"))
    parent_path=SOURCE/"private/fit_53_A.json.gz"
    assert sha(parent_path)==protocol["parent_sha256"]
    parent=json.loads(gzip.decompress(parent_path.read_bytes()))
    pins=json.loads((SOURCE/"original_sources/ORIGINAL_SOURCE_PINS.json").read_text())
    pins={k:{q:v[q] for q in ("bytes","sha256")} for k,v in pins.items()}
    source_cost={};ctx,Actor,planning,law_graph,generator=load_context(np,SOURCE/"original_sources",pins,source_cost)
    actor=Actor(parent);zero=copy.deepcopy(parent);w1=np.asarray(zero["network"]["w1"]);w1[:,3]=0.;zero["network"]["w1"]=w1.tolist()
    zero_actor=Actor(zero);theta0=head(parent);radius=F(protocol["head_delta_radius"])
    rowspec=[("old",0)]
    if a.stage=="design33":rowspec += [(s,i) for s in ("train","validation") for i in range(16)]
    worlds=[];states_all=[];groups={};baseline_forward_calls=0;repr_calls=0;count={}
    for phase,wi in rowspec:
        path=ROOT/"private/worlds"/f"{phase}_{wi:02d}_inputs.json.gz"
        data=json.loads(gzip.decompress(path.read_bytes()))
        states=data["states"];mask=data["masks"];public=data["public"]
        predictions=[];hidden=[];inputs=[]
        for s in states:
            prediction=actor.predict(public,s);baseline_forward_calls+=1
            mass,bank,pub=actor.represent(public,s);repr_calls+=1
            x=np.r_[pub,mass,bank];h=np.r_[np.tanh(zero_actor.network["w1"]@x+zero_actor.network["b1"]),1.]
            assert np.isfinite(x).all() and np.isfinite(h).all() and np.isfinite(prediction["q"]).all()
            predictions.append(prediction);hidden.append(h);inputs.append(x)
        parent_q=np.asarray([p["q"] for p in predictions]);pa=np.where(mask,parent_q,-np.inf).argmax(1).astype(int).tolist()
        if phase=="old":
            with np.load(ROOT/"private/worlds/old_00_original_forwards.npz") as old:
                assert np.array_equal(pa,old["no_edit_actions"])
                original_parent_q_delta=float(np.max(np.abs(parent_q-old["no_edit_q"])))
        laws={};base={};qs={}
        for name,raw in data["raw_laws"].items():
            law=prepare_law(raw,states,mask,count);laws[name]=law
            v=evaluate(law,pa,count,10000,10000000);base[name]=v
            qs[name]=[[active_q(law,v,i,j) if mask[i][j] else None for j in range(6)] for i in range(len(states))]
        world=dict(phase=phase,index=wi,public=public,states=states,masks=mask,root=data["root"],
            input_sha256=sha(path),parent_actions=pa,parent_q=parent_q,laws=laws,base=base,qs=qs)
        worldidx=len(worlds);worlds.append(world)
        for i,s in enumerate(states):
            safe=set(j for j,m in enumerate(mask[i]) if m)
            for law in laws:safe&={j for j in safe if qs[law][i][j]>=base[law][i]}
            row=dict(world=worldidx,state=i,h=np.asarray(hidden[i]),x=np.asarray(inputs[i]),mask=mask[i],
                parent_action=pa[i],parent_logit=float(predictions[i]["logit"]),safe=safe)
            k=wordkey(row["h"],row["mask"]);groups.setdefault(k,[]).append(len(states_all));states_all.append(row)
        print(json.dumps(dict(prepared=phase,index=wi,states=len(states),test_worlds_read=0)),flush=True)
    targets=[];group_metadata=[];conflicts=[]
    for gi,member_ids in enumerate(groups.values()):
        members=[states_all[j] for j in member_ids];safe=set.intersection(*(m["safe"] for m in members))
        if not safe:
            conflicts.append(dict(group=gi,members=[dict(world=m["world"],state=m["state"],safe=sorted(m["safe"])) for m in members],
                true_terminal_obstruction=all(not any(m["mask"][1:4]) for m in members)))
            continue
        parents={m["parent_action"] for m in members}
        if len(parents)==1 and next(iter(parents)) in safe:chosen=next(iter(parents))
        else:
            def worst(action):
                return min(worlds[m["world"]]["qs"][law][m["state"]][action]-worlds[m["world"]]["base"][law][m["state"]]
                           for m in members for law in worlds[m["world"]]["laws"])
            chosen=min(safe,key=lambda j:(-worst(j),j))
        anchor=float(np.median([m["parent_logit"] for m in members]))
        U=F(abs(anchor))+F(protocol["terminal_upper_addend"])
        if U>32:raise ValueError("declared exact-constant domain exceeded; no implicit clipping")
        target=dict(group=gi,h=members[0]["h"],mask=members[0]["mask"],action=chosen,anchor=anchor,U=U,members=member_ids)
        targets.append(target)
        group_metadata.append(dict(group=gi,members=[dict(world=m["world"],state=m["state"],safe=sorted(m["safe"]),parent_action=m["parent_action"]) for m in members],
            chosen=chosen,joint_safe=sorted(safe),anchor=anchor,terminal_upper_exact=str(U)))
    save(out/"REPRESENTATION_GROUPS.json",dict(groups=group_metadata,conflicts=conflicts))
    if conflicts:
        save(out/"RESULT.json",dict(status="empty_group_safe_intersection",conflicts=conflicts,
            scope="Infeasible shared one-step-safe policy assignment; terminal conflicts imply actual terminal value obstruction, other conflicts do not exclude all nonlinear policies.",
            new_seed_draws=0,test_worlds_read=0))
        return
    constraints=[];target_by_state={}
    for t in targets:
        constraints += compile_cell(t["h"],t["action"],t["mask"],z_anchor=t["anchor"],terminal_upper=t["U"],
            strict_margin=F(protocol["strict_lower_index_margin"]),tag=t["group"])
        for j in t["members"]:target_by_state[j]=t["action"]
    save(out/"COMPILED_CONSTRAINTS.json.gz",encode_rows(constraints),True)
    save(out/"PRE_SOLVER_RECEIPT.json",dict(groups=len(groups),states=len(states_all),worlds=len(worlds),
        constraints=len(constraints),compiler_sha256=protocol["compiler_sha256"],test_worlds_read=0,new_seed_draws=0,
        strict_margin=protocol["strict_lower_index_margin"],norm_radius=str(radius),
        original_old_parent_max_q_numeric_difference=original_parent_q_delta,
        inputs=[dict(phase=w["phase"],index=w["index"],sha256=w["input_sha256"]) for w in worlds]))
    C=np.zeros((len(constraints),196));rhs=[];robust=F(protocol["solver_robustness_margin"])
    for i,r in enumerate(constraints):
        for k,v in r["coeff"].items():C[i,k]=float(v)
        # Equal STOP terminal ties are not tightened into an impossible strict condition.
        eqtie=r["kind"].startswith("stop_vs_submit")
        value=r["rhs"]+(0 if eqtie else robust)
        x=float(value)
        if F(x)<value:x=np.nextafter(x,np.inf)
        rhs.append(x)
    rhs=np.asarray(rhs)
    lp_start=time.process_time()
    phase1=linprog(np.r_[np.zeros(196),1.],A_ub=np.c_[-C,-np.ones(len(C))],b_ub=-rhs,
        bounds=[(float(t-radius),float(t+radius)) for t in theta0]+[(0.,None)],method="highs")
    phase_record=dict(success=bool(phase1.success),status=int(phase1.status),message=str(phase1.message),
        objective=float(phase1.fun) if phase1.fun is not None else None,cpu_seconds=time.process_time()-lp_start)
    if phase1.x is not None:np.savez_compressed(out/"PHASE1_OUTPUT.npz",theta=phase1.x[:196],slack=phase1.x[196],marginals=getattr(phase1.ineqlin,"marginals",np.array([])))
    if not phase1.success or phase1.fun>5e-8:
        if phase1.success:
            multipliers=np.maximum(0.,-phase1.ineqlin.marginals)
            certificate=norm_separation_certificate(constraints,theta0,radius,multipliers)
            save(out/"EXACT_NORM_INFEASIBILITY_CHECK.json",certificate)
            np.save(out/"INFEASIBILITY_MULTIPLIERS.npy",multipliers)
        else:certificate=None
        save(out/"PHASE1_SOLVER.json",phase_record)
        save(out/"RESULT.json",dict(status="phase1_infeasible_or_failed",phase1=phase_record,exact_certificate=certificate,
            scope="Only declared action selection, inner bounds and radius; not full nonlinear196 infeasibility.",
            test_worlds_read=0,new_seed_draws=0,total_cpu_seconds=time.process_time()-startcpu,total_wall_seconds=time.perf_counter()-startwall))
        return
    save(out/"PHASE1_SOLVER.json",phase_record)
    def fun(t):d=t-theta0;return .5*float(d@d)
    opt_start=time.process_time()
    solved=minimize(fun,phase1.x[:196],jac=lambda t:t-theta0,
        constraints=[LinearConstraint(C,rhs,np.inf)],method="SLSQP",
        options=dict(ftol=1e-12,maxiter=200,disp=False))
    theta=solved.x
    linear=check_linear(theta,constraints);norm=check_norm(theta,theta0,radius)
    qp=dict(success=bool(solved.success),status=int(solved.status),message=str(solved.message),
        iterations=int(solved.nit),objective=float(solved.fun),cpu_seconds=time.process_time()-opt_start,
        numerical_minimum_slack=float(np.min(C@theta-rhs)),exact_linear_check=linear,exact_norm_check=norm)
    save(out/"QP_SOLVER.json",qp);np.savez_compressed(out/"QP_OUTPUT.npz",theta=theta,center=theta0,delta=theta-theta0)
    if not solved.success or not linear["passed"] or not norm["passed"]:
        save(out/"RESULT.json",dict(status="solver_or_exact_candidate_check_failed",solver=qp,
            test_worlds_read=0,new_seed_draws=0,total_cpu_seconds=time.process_time()-startcpu,total_wall_seconds=time.perf_counter()-startwall))
        return
    candidate=copy.deepcopy(zero);t=theta.reshape(4,49)
    candidate["network"]["w2"]=t[:,:48].tolist();candidate["network"]["b2"]=t[:,48].tolist()
    cp=out/"private_candidate_before_replay.json.gz";save(cp,candidate,True)
    save(out/"CANDIDATE_BEFORE_REPLAY.json",dict(gzip_sha256=sha(cp),canonical_sha256=hashlib.sha256(canonical(candidate)).hexdigest(),
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),source_parent_sha256=sha(parent_path),source_changed=False,
        head_delta_norm=float(np.linalg.norm(theta-theta0)),fixed_w1_charge_column_exact_zero=True,stage=a.stage,
        no_test_or_fresh_evaluation=True))
    new_actor=Actor(candidate);result=[];candidate_calls=0;flat_index=0;all_safe=True;all_target=True
    for wi,w in enumerate(worlds):
        pred=[new_actor.predict(w["public"],s) for s in w["states"]];candidate_calls+=len(pred)
        q=np.asarray([p["q"] for p in pred]);assert np.isfinite(q).all()
        actions=np.where(w["masks"],q,-np.inf).argmax(1).astype(int).tolist()
        arrays=dict(parent_actions=w["parent_actions"],candidate_actions=actions,parent_q=w["parent_q"],candidate_q=q,
            candidate_belief=np.asarray([p["belief"] for p in pred]))
        safe_flags=[];target_flags=[]
        for i,action in enumerate(actions):
            row=states_all[flat_index+i];safe_flags.append(action in row["safe"]);target_flags.append(action==target_by_state[flat_index+i])
        flat_index+=len(actions);all_safe &= all(safe_flags);all_target &= all(target_flags)
        laws={}
        for name,law in w["laws"].items():
            v=evaluate(law,actions,count,10000,10000000);delta=[x-y for x,y in zip(v,w["base"][name])]
            laws[name]=dict(root_delta=float(delta[w["root"]]),root_delta_exact=str(delta[w["root"]]),
                negative_states=sum(x<0 for x in delta),positive_states=sum(x>0 for x in delta),
                minimum_delta=float(min(delta)),maximum_delta=float(max(delta)))
            arrays[name+"_parent_values"]=np.asarray(list(map(float,w["base"][name])))
            arrays[name+"_candidate_values"]=np.asarray(list(map(float,v)))
        np.savez_compressed(out/f"{w['phase']}_{w['index']:02d}_full_replay.npz",**arrays)
        result.append(dict(phase=w["phase"],index=w["index"],states=len(actions),laws=laws,
            changed_actions=int(np.count_nonzero(np.asarray(actions)!=w["parent_actions"])),
            all_actual_actions_safe=all(safe_flags),all_actual_actions_match_compiled=all(target_flags)))
    passed=all_safe and all_target and all(z["negative_states"]==0 for r in result for z in r["laws"].values())
    save(out/"RESULT.json",dict(status="design_certificate_passed" if passed else "actual_forward_or_value_gate_failed",
        schema="joint196-design-result-v1",stage=a.stage,worlds=len(worlds),states=len(states_all),groups=len(groups),
        compiled_constraints=len(constraints),solver=qp,all_actual_actions_safe=all_safe,all_actual_actions_match_compiled=all_target,
        results=result,parent_source_unchanged=sha(parent_path)==protocol["parent_sha256"],candidate_sha256=sha(cp),
        head_delta_norm=float(np.linalg.norm(theta-theta0)),baseline_forward_calls=baseline_forward_calls,
        separate_representation_calls=repr_calls,candidate_forward_calls=candidate_calls,value_counter=count,
        no_neural_backpropagation=True,test_worlds_read=0,new_seed_draws=0,new_worlds=0,
        scientific_scope="Training/design finite worlds and fixed laws only; no independent generalization claim.",
        total_cpu_seconds=time.process_time()-startcpu,total_wall_seconds=time.perf_counter()-startwall))
    print(json.dumps(dict(stage=a.stage,passed=passed,head_delta_norm=float(np.linalg.norm(theta-theta0)),
        worlds=len(worlds),states=len(states_all),changes=sum(x["changed_actions"] for x in result),
        cpu_seconds=time.process_time()-startcpu,wall_seconds=time.perf_counter()-startwall)),flush=True)
if __name__=="__main__":main()

