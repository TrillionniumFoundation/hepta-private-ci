"""Frozen 2x2 design ablation: existence vs near-parent Belief, two witness rules.
Reuses old/old result and old actual carrier. Exactly one new carrier Actor pass.
"""
from pathlib import Path
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
import copy,datetime,gzip,hashlib,io,json,time,sys
from fractions import Fraction as F
import numpy as np
from scipy.optimize import linprog,minimize,LinearConstraint
from run_safeset_q147 import save,sha,canonical,head,action_q
from joint196_exact_compiler import encode_rows,check_linear
from joint196_outer_compiler import sqrt_upper
from safeset_q147_compiler import compile_safe_witness as highest, norm_separation_squared
from safeset_orderaware_compiler import compile_safe_witness as orderaware
ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/"private/source"
sys.path.insert(0,str(SOURCE/"vendor"))
from original import load_context
from fixed_value_core import prepare_law,evaluate
class BudgetExceeded(RuntimeError):pass

def main():
    start=time.perf_counter();cpu=time.process_time()
    p=json.loads((ROOT/"FACTORIAL_SAFESET_PROTOCOL_FROZEN.json").read_text())
    out=ROOT/"factorial_safeset_v1";out.mkdir(exist_ok=False)
    assert sha(__file__)==p["runner_sha256"]
    for path,pin in p["input_and_code_pins"].items():assert sha(ROOT/path)==pin
    deadline=start+p["budgets"]["total_wall_seconds"]
    def budget():
        if time.perf_counter()>deadline:raise BudgetExceeded("total scientific wall budget")
    save(out/"STARTED.json",dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        protocol_sha256=sha(ROOT/"FACTORIAL_SAFESET_PROTOCOL_FROZEN.json"),new_seed_draws=0,test_worlds_read=0,
        budgets=p["budgets"],original_eight_arm_and_ninth_test_not_read=True))
    parent_path=SOURCE/"private/fit_53_A.json.gz";parent=json.loads(gzip.decompress(parent_path.read_bytes()))
    theta0=head(parent);q0=theta0[:147];b0=theta0[147:]
    oldB=np.load(io.BytesIO((ROOT/"singleton_safe_signs_v1/SIGN_WITNESS_ONLY.npy").read_bytes()),allow_pickle=False)
    newB=np.load(io.BytesIO((ROOT/"closest_belief_v1/FROZEN_CLOSEST_BELIEF.npy").read_bytes()),allow_pickle=False)
    oldarrays=np.load(io.BytesIO((ROOT/"safeset_q147_v1/FROZEN_FULL_CALIBRATION_FORWARD.npz").read_bytes()),allow_pickle=False)
    parentQ=oldarrays["parent_q"].copy();parentA=oldarrays["parent_actions"].astype(int).tolist();oldHQ=oldarrays["hybrid_q"].copy()
    cache=np.load(io.BytesIO((ROOT/"diagnostics_v1/DESIGN_REPRESENTATIONS.npz").read_bytes()),allow_pickle=False)
    H=cache["hidden49"].copy();Masks=cache["masks"].copy()
    meta=json.loads((ROOT/"diagnostics_v1/STATE_METADATA.json").read_text())
    groups=json.loads((ROOT/"results/design33/REPRESENTATION_GROUPS.json").read_text())["groups"]
    inputlist=json.loads((ROOT/"results/design33/PRE_SOLVER_RECEIPT.json").read_text())["inputs"]
    groupindices={}
    for i,m in enumerate(meta):groupindices.setdefault(m["old_group"],[]).append(i)
    joint_safe={}
    for g in groups:
        for j in groupindices[g["group"]]:joint_safe[j]=set(g["joint_safe"])
    pins=json.loads((SOURCE/"original_sources/ORIGINAL_SOURCE_PINS.json").read_text())
    pins={k:{q:v[q] for q in ("bytes","sha256")} for k,v in pins.items()}
    ctx,Actor,*_=load_context(np,SOURCE/"original_sources",pins,{})
    count={};worlds=[];offset=0
    for wi,entry in enumerate(inputlist):
        budget();path=ROOT/"private/worlds"/f"{entry['phase']}_{entry['index']:02d}_inputs.json.gz"
        assert sha(path)==entry["sha256"]
        d=json.loads(gzip.decompress(path.read_bytes()));n=len(d["states"]);pa=parentA[offset:offset+n]
        assert all(a==meta[offset+i]["parent_action"] for i,a in enumerate(pa))
        assert np.array_equal(np.asarray(d["masks"]),Masks[offset:offset+n])
        laws={};baseline={};Qs={}
        for name,raw in d["raw_laws"].items():
            law=prepare_law(raw,d["states"],d["masks"],count);laws[name]=law
            v=evaluate(law,pa,count,264,200000);baseline[name]=v
            Qs[name]=[[action_q(law,v,i,a) if d["masks"][i][a] else None for a in range(6)] for i in range(n)]
        for i in range(n):
            safe={a for a in range(6) if d["masks"][i][a]}
            for name in laws:safe&={a for a in safe if Qs[name][i][a]>=baseline[name][i]}
            assert safe==set(meta[offset+i]["safe"])
        worlds.append(dict(entry=entry,data=d,offset=offset,parent_actions=pa,laws=laws,baseline=baseline));offset+=n
    assert offset==len(H)==13452
    def carrier(B):
        model=copy.deepcopy(parent);w1=np.asarray(model["network"]["w1"],float);w1[:,3]=0.;model["network"]["w1"]=w1.tolist()
        model["network"]["w2"][3]=B[:48].tolist();model["network"]["b2"][3]=float(B[48])
        return model
    oldcarrier=carrier(oldB);newcarrier=carrier(newB)
    priorcarrier=json.loads(gzip.decompress((ROOT/"safeset_q147_v1/FIXED_BELIEF_HYBRID_BEFORE_FORWARD.json.gz").read_bytes()))
    assert canonical(oldcarrier)==canonical(priorcarrier)
    # Only B49 differs. The previously verified full representations are unchanged.
    for field in ("w1","b1"):assert np.array_equal(np.asarray(newcarrier["network"][field]).view(np.uint64),np.asarray(oldcarrier["network"][field]).view(np.uint64))
    save(out/"NEW_B_CARRIER_BEFORE_FORWARD.json.gz",newcarrier,True)
    save(out/"NEW_B_CARRIER_FREEZE.json",dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        gzip_sha256=sha(out/"NEW_B_CARRIER_BEFORE_FORWARD.json.gz"),belief_sha256=sha(ROOT/"closest_belief_v1/FROZEN_CLOSEST_BELIEF.npy")))
    newactor=Actor(newcarrier);newHQ=[];new_carrier_calls=0
    for w in worlds:
        for s in w["data"]["states"]:
            budget();pred=newactor.predict(w["data"]["public"],s);new_carrier_calls+=1;newHQ.append(pred["q"])
    newHQ=np.asarray(newHQ);assert np.isfinite(newHQ).all()
    np.savez_compressed(out/"NEW_B_ACTUAL_CALIBRATION_FORWARD.npz",parent_q=parentQ,hybrid_q=newHQ,parent_actions=parentA)
    for g in groups:
        ids=groupindices[g["group"]];first=ids[0]
        assert all(np.array_equal(newHQ[j].view(np.uint64),newHQ[first].view(np.uint64)) for j in ids)
    save(out/"CACHE_RECEIPTS.json",dict(old_actor_cache_sha256=sha(ROOT/"safeset_q147_v1/FROZEN_FULL_CALIBRATION_FORWARD.npz"),
        new_actor_cache_sha256=sha(out/"NEW_B_ACTUAL_CALIBRATION_FORWARD.npz"),new_carrier_calls=new_carrier_calls,
        parent_actor_calls=0,old_carrier_actor_calls=0,hidden_reused_after_unchanged_input_weights_check=True))
    # Calibration is descriptive, never used to tune this run or select the winning cell.
    calibration=[]
    for bname,HQ in (("existence",oldHQ),("closest",newHQ)):
        probs=(HQ[:,5]+1)/2;assert np.all((probs>0)&(probs<1))
        for w in worlds:
            o=w["offset"];n=len(w["data"]["states"]);v=probs[o:o+n];basep=(parentQ[o:o+n,5]+1)/2
            for law,raw in w["data"]["raw_laws"].items():
                t=np.asarray(raw["posterior"])
                calibration.append(dict(belief=bname,phase=w["entry"]["phase"],world=w["entry"]["index"],law=law,states=n,
                    parent_brier=float(np.mean((basep-t)**2+t*(1-t))),brier=float(np.mean((v-t)**2+t*(1-t))),
                    parent_logloss=float(np.mean(-t*np.log(basep)-(1-t)*np.log1p(-basep))),
                    logloss=float(np.mean(-t*np.log(v)-(1-t)*np.log1p(-v)))))
    save(out/"DESIGN_CALIBRATION_DESCRIPTIVE.json",dict(rows=calibration,
        scope="Uniform per-state expected proper losses under frozen design posteriors; not fresh generalization and not a cell-selection input."))
    oldresult=json.loads((ROOT/"safeset_q147_v1/RESULT.json").read_text())
    results=[dict(cell="existence_highest",reused=True,status=oldresult["status"],
                  source_result_sha256=sha(ROOT/"safeset_q147_v1/RESULT.json"),
                  source_protocol_sha256=sha(ROOT/"SAFESET_Q147_PROTOCOL_FROZEN.json"),
                  phase1_slack=oldresult["details"]["phase1_slack"],candidate_forward_calls=0,qualified=False)]
    attempted=[("existence_orderaware",oldB,oldHQ,oldcarrier,orderaware),
               ("closest_highest",newB,newHQ,newcarrier,highest),
               ("closest_orderaware",newB,newHQ,newcarrier,orderaware)]
    all_candidate_calls=0
    for cell,B,HQ,model,compile_fn in attempted:
        co=out/cell;co.mkdir(exist_ok=False);cellcpu=time.process_time();cellwall=time.perf_counter()
        def finish(status,detail=None):
            record=dict(cell=cell,reused=False,status=status,qualified=False,detail=detail,
                cpu_seconds=time.process_time()-cellcpu,wall_seconds=time.perf_counter()-cellwall,
                new_seed_draws=0,test_worlds_read=0)
            save(co/"RESULT.json",record);results.append(record);print(json.dumps(dict(cell=cell,status=status)),flush=True)
            return record
        try:
            budget();dB2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(B,b0)),F(0));r2=F(16)-dB2
            assert r2>0
            rows=[];choices=[];target={}
            for g in groups:
                ids=groupindices[g["group"]];j=ids[0]
                witness,newrows=compile_fn(H[j],g["joint_safe"],Masks[j].tolist(),HQ[j],
                                          strict_margin=F(p["strict_score_margin"]),tag=g["group"])
                rows+=newrows;choices.append(dict(group=g["group"],safe=g["joint_safe"],witness=witness,members=ids))
                for k in ids:target[k]=witness
            save(co/"WITNESS_CHOICES_PRIVATE.json",choices);save(co/"CONSTRAINTS.json.gz",encode_rows(rows),True)
            bad=[i for i,r in enumerate(rows) if not r["coeff"] and r["rhs"]>0]
            variable=[r for r in rows if r["coeff"]]
            save(co/"PRE_SOLVER.json",dict(constraints=len(rows),variable_constraints=len(variable),constant_failures=len(bad),
                belief_delta_squared_exact=str(dB2),remaining_q_squared_radius_exact=str(r2),head_radius=4,
                fixed_w1_charge_column_deletion_squared_exact=str(sum((F(float(x))**2 for x in np.asarray(parent["network"]["w1"])[:,3]),F(0))),
                scope="Radius4 is the output head only; shared fixed W1 deletion is accounted separately."))
            if bad:save(co/"CONSTANT_FAILURES_PRIVATE.json",bad);finish("fixed_comparison_failed",dict(count=len(bad)));continue
            C=np.zeros((len(variable),147));rhs=[];robust=F(p["solver_robustness_margin"])
            for i,r in enumerate(variable):
                for j,value in r["coeff"].items():C[i,j]=float(value)
                bound=r["rhs"]+robust;num=float(bound)
                if F(num)<bound:num=np.nextafter(num,np.inf)
                rhs.append(num)
            rhs=np.asarray(rhs);rad=sqrt_upper(r2);bounds=[]
            for x in q0:
                lo=F(float(x))-rad;hi=F(float(x))+rad;a=float(lo);b=float(hi)
                if F(a)>lo:a=np.nextafter(a,-np.inf)
                if F(b)<hi:b=np.nextafter(b,np.inf)
                bounds.append((a,b))
            budget();solvestart=time.perf_counter()
            lp=linprog(np.r_[np.zeros(147),1.],A_ub=np.c_[-C,-np.ones(len(C))],b_ub=-rhs,
                bounds=bounds+[(0,None)],method="highs",options=dict(time_limit=p["budgets"]["per_lp_wall_seconds"]))
            lrec=dict(success=bool(lp.success),status=int(lp.status),message=lp.message,
                phase1_slack=float(lp.fun) if lp.fun is not None else None,wall_seconds=time.perf_counter()-solvestart)
            if lp.x is not None:
                np.savez_compressed(co/"PHASE1_OUTPUT.npz",theta=lp.x[:147],slack=lp.x[147],marginals=lp.ineqlin.marginals)
                if lp.success and lp.fun>5e-8:
                    lam=np.maximum(0.,-lp.ineqlin.marginals);np.save(co/"MULTIPLIERS.npy",lam)
                    lrec["exact_norm_certificate"]=norm_separation_squared(variable,q0,r2,lam)
            save(co/"PHASE1_SOLVER.json",lrec)
            if not lp.success or lp.fun>5e-8:finish("phase1_infeasible_or_failed",lrec);continue
            budget();solvestart=time.perf_counter();last=[lp.x[:147].copy()]
            def callback(x):
                last[0]=x.copy();budget()
                if time.perf_counter()-solvestart>p["budgets"]["per_qp_wall_seconds"]:raise BudgetExceeded("cell QP wall budget")
            try:
                opt=minimize(lambda q:.5*float((q-q0)@(q-q0)),lp.x[:147],jac=lambda q:q-q0,
                     constraints=[LinearConstraint(C,rhs,np.inf)],method="SLSQP",callback=callback,
                     options=dict(maxiter=p["budgets"]["qp_max_iterations"],ftol=1e-12,disp=False))
            except BudgetExceeded:
                np.save(co/"QP_PARTIAL_NOT_CANDIDATE.npy",last[0]);raise
            q=opt.x;primal=check_linear(q,rows);q2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(q,q0)),F(0))
            qr=dict(success=bool(opt.success),status=int(opt.status),message=opt.message,iterations=int(opt.nit),
                objective=float(opt.fun),wall_seconds=time.perf_counter()-solvestart,exact_constraints=primal,
                exact_q_delta_squared=str(q2),exact_belief_delta_squared=str(dB2),
                exact_joint_head_delta_squared=str(q2+dB2),exact_head_norm_pass=q2<=r2,
                numerical_minimum_tightened_slack=float(np.min(C@q-rhs)))
            save(co/"QP_SOLVER.json",qr);np.savez_compressed(co/"QP_OUTPUT.npz",theta=q,center=q0,belief=B)
            if not opt.success or not primal["passed"] or q2>r2:finish("qp_or_exact_check_failed",qr);continue
            candidate=copy.deepcopy(model);qm=q.reshape(3,49)
            for j in range(3):candidate["network"]["w2"][j]=qm[j,:48].tolist();candidate["network"]["b2"][j]=float(qm[j,48])
            cp=co/"PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz";save(cp,candidate,True)
            save(co/"CANDIDATE_FREEZE.json",dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                gzip_sha256=sha(cp),canonical_sha256=hashlib.sha256(canonical(candidate)).hexdigest(),
                protocol_sha256=sha(ROOT/"FACTORIAL_SAFESET_PROTOCOL_FROZEN.json"),
                exact_joint_head_delta_squared=str(q2+dB2),scope="Design candidate only. No holdout or deployment."))
            actor=Actor(candidate);world_results=[];safe_all=True;fixed_all=True;calls=0
            for w in worlds:
                d=w["data"];o=w["offset"];n=len(d["states"]);cq=[]
                for s in d["states"]:
                    budget();cq.append(actor.predict(d["public"],s)["q"]);calls+=1;all_candidate_calls+=1
                    assert all_candidate_calls<=p["budgets"]["max_candidate_actor_calls"]
                cq=np.asarray(cq);assert np.isfinite(cq).all()
                ca=np.where(d["masks"],cq,-np.inf).argmax(1).astype(int).tolist()
                flags=[a in joint_safe[o+i] for i,a in enumerate(ca)]
                fixed=np.array_equal(cq[:,4:].view(np.uint64),HQ[o:o+n,4:].view(np.uint64))
                safe_all&=all(flags);fixed_all&=fixed
                arrays=dict(parent_q=parentQ[o:o+n],hybrid_q=HQ[o:o+n],candidate_q=cq,parent_actions=w["parent_actions"],
                    candidate_actions=ca,witness_actions=[target[o+i] for i in range(n)],actual_safe=flags)
                law_results={};exact={}
                for name,law in w["laws"].items():
                    v=evaluate(law,ca,count,264,200000);baseline=w["baseline"][name];delta=[x-y for x,y in zip(v,baseline)]
                    law_results[name]=dict(root_delta_exact=str(delta[d["root"]]),root_delta=float(delta[d["root"]]),
                         negative_states=sum(x<0 for x in delta),positive_states=sum(x>0 for x in delta),
                         minimum_delta=float(min(delta)),maximum_delta=float(max(delta)))
                    arrays[name+"_parent_values"]=np.asarray(list(map(float,baseline)))
                    arrays[name+"_candidate_values"]=np.asarray(list(map(float,v)))
                    exact[name]=dict(parent_values=[str(x) for x in baseline],candidate_values=[str(x) for x in v],delta=[str(x) for x in delta])
                stem=f"{w['entry']['phase']}_{w['entry']['index']:02d}"
                np.savez_compressed(co/(stem+"_full_replay.npz"),**arrays);save(co/(stem+"_exact_values.json.gz"),exact,True)
                world_results.append(dict(phase=w["entry"]["phase"],world=w["entry"]["index"],states=n,laws=law_results,
                    actual_all_safe=all(flags),fixed_terminal_words_identical=fixed,
                    changed_from_parent=sum(a!=b for a,b in zip(ca,w["parent_actions"])),
                    actual_different_from_witness=sum(a!=target[o+i] for i,a in enumerate(ca))))
            passed=safe_all and fixed_all and all(x["negative_states"]==0 for w in world_results for x in w["laws"].values())
            record=dict(cell=cell,reused=False,status="design_safe_set_passed" if passed else "actual_forward_or_value_failed",
                qualified=passed,candidate_sha256=sha(cp),exact_joint_head_delta_squared=str(q2+dB2),
                head_delta_norm=float(q2+dB2)**.5,solver=qr,actual_all_safe=safe_all,all_terminal_words_fixed=fixed_all,
                candidate_forward_calls=calls,worlds=world_results,
                cpu_seconds=time.process_time()-cellcpu,wall_seconds=time.perf_counter()-cellwall,new_seed_draws=0,test_worlds_read=0)
            save(co/"RESULT.json",record);results.append(record);print(json.dumps(dict(cell=cell,status=record["status"])),flush=True)
        except BudgetExceeded as e:
            finish("budget_exhausted",dict(error=str(e),no_retry=True))
        except Exception as e:
            save(co/"EXCEPTION.json",dict(type=type(e).__name__,message=str(e)))
            finish("execution_failed",dict(type=type(e).__name__,message=str(e),no_retry=True))
    qualified=[r for r in results if r.get("qualified")]
    rank={name:i for i,name in enumerate(p["selection_tie_order"])}
    selected=min(qualified,key=lambda r:(F(r["exact_joint_head_delta_squared"]),rank[r["cell"]])) if qualified else None
    final=dict(schema="frozen-belief-witness-2x2-design-ablation-v1",cells=results,
        selected_for_future_plan=selected["cell"] if selected else None,
        selection_rule=p["selection_rule"],new_carrier_actor_calls=new_carrier_calls,total_candidate_actor_calls=all_candidate_calls,
        parent_actor_calls=0,old_carrier_actor_calls=0,value_counter=count,source_parent_unchanged=sha(parent_path)==p["parent_sha256"],
        new_seed_draws=0,new_worlds=0,test_worlds_read=0,total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-start,
        scope="Only already exposed33design worlds. No automatic deployment or new holdout. All four cells, including failures and reused old result, retained.")
    save(out/"RESULT.json",final);print(json.dumps(dict(selected=final["selected_for_future_plan"],
        new_carrier_actor_calls=new_carrier_calls,candidate_actor_calls=all_candidate_calls,
        total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-start)))
if __name__=="__main__":main()

