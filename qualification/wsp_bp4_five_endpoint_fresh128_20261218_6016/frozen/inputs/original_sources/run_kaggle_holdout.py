"""Standalone prospective Kaggle CPU runner; no private checkpoint uploads.

Strictly reconstruct and qualify old candidates before generating new schedules.
This file has not been used to score the new schedules locally.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse
import datetime
import gzip
import hashlib
import importlib
import json
import os
import sys
import tempfile
import time
import traceback

for _thread_variable in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[_thread_variable]="1"

from fetch_source_bundle import materialize

HERE=Path(__file__).resolve().parent

def sha(data):return hashlib.sha256(data).hexdigest()

def save(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    data=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False,
        default=lambda x:x.tolist() if hasattr(x,"tolist") else x.item())+"\n").encode()
    with path.open("xb") as stream:stream.write(data)
    return sha(data)

def read_gzip(path):return json.loads(gzip.decompress(Path(path).read_bytes()))

def reconstruct(root,protocol,output,check_budget):
    import numpy as np
    from scipy.optimize import minimize,LinearConstraint
    sys.path.insert(0,str(root/"guard_weight_compile"))
    compile_module=importlib.import_module("run_compile")
    audit=compile_module.audit
    from task_graph import TrainWorld
    first=json.loads((root/"fresh_law_audit/PROTOCOL_FROZEN.json").read_text())
    base_bytes=gzip.decompress((audit.SOURCE/"inputs/fit_53_A.json.gz").read_bytes())
    if sha(base_bytes)!=protocol["candidates"]["A_raw_sha256"]:
        raise ValueError("baseline A original-byte identity mismatch")
    base=json.loads(base_bytes)
    for relative,expected in first["source_sha256"].items():
        if sha((audit.SOURCE/relative).read_bytes())!=expected:raise ValueError("historical source mismatch: "+relative)
    train_path=audit.SOURCE/"inputs/fit_53_TRAIN_PUBLICS.json.gz"
    if sha(train_path.read_bytes())!=first["training"]["input_gzip_sha256"]:
        raise ValueError("original TRAIN identity mismatch")
    public_train=read_gzip(train_path)
    ctx=audit.p.load_context(audit.SOURCE/"vendor/frozen_joint")
    policy=ctx.NumpyPolicy(base);theta=ctx.head(base)
    train_worlds=[]
    for i in first["training"]["selected_indices"]:
        check_budget()
        train_worlds.append(TrainWorld(ctx,public_train[i],policy,theta,
            len(first["training"]["selected_indices"]),first))
    if [w.public["id"] for w in train_worlds]!=first["training"]["selected_ids"]:
        raise ValueError("old TRAIN subset drift")
    _heads,fitting=audit.fit_candidates(ctx,{"A":base},train_worlds,first)
    save(output/"RECONSTRUCTION_FITTING.json",fitting)
    models={"A":base};identities={"A":dict(raw_sha256=sha(base_bytes))}
    for arm in ("direct_ridge","gd_20000"):
        data=gzip.decompress((root/"fresh_law_audit/private"/(arm+"_checkpoint.json.gz")).read_bytes())
        actual=sha(data);expected=protocol["candidates"]["expected_serialized_sha256"][arm]
        identities[arm]=dict(serialized_sha256=actual,expected_sha256=expected,exact_match=actual==expected)
        if actual!=expected:
            save(output/"RECONSTRUCTION_IDENTITY_FAILURE.json",identities)
            raise RuntimeError("rebuilt "+arm+" coefficient identity differs; no new schedules generated")
        models[arm]=json.loads(data)
    stage3=json.loads((root/"guard_weight_compile/PROTOCOL_FROZEN.json").read_text())
    previous=json.loads((root/"robust_law_followup/RESULTS.json").read_text())
    exposed=json.loads((root/"fresh_law_audit/FRESH_SCHEDULES.json").read_text())
    exposed_map={x["public"]["id"]:x["public"] for x in exposed}
    ActualPolicy=compile_module.actual_policy_class(ctx)
    worlds=[compile_module.prepare_world(ctx,ActualPolicy,base,exposed_map[row["world_id"]],row)
            for row in previous["worlds"]]
    if sum(len(w["states"]) for w in worlds)!=1004 or any(w["baseline_arithmetic_action_mismatches"] for w in worlds):
        raise RuntimeError("old1004 baseline arithmetic qualification failed")
    margin=F(stage3["solver"]["strict_margin"]);cap=F(stage3["solver"]["cap_frobenius"])
    A,b,strict,_meta,_terms,fixed=compile_module.constraints(worlds,ctx.head(base)[:3],margin)
    options=dict(primal_feasibility_tolerance=stage3["solver"]["feasibility_tolerance"],
        dual_feasibility_tolerance=stage3["solver"]["feasibility_tolerance"],
        time_limit=stage3["solver"]["linprog_time_limit_seconds"],maxiter=stage3["solver"]["linprog_maxiter"])
    lp_A=np.vstack([np.c_[A,np.zeros(len(A))],np.c_[np.eye(147),-np.ones(147)],np.c_[-np.eye(147),-np.ones(147)]])
    lp_b=np.r_[b,np.zeros(294)]
    primary,primary_record=compile_module.run_lp(np.r_[np.zeros(147),1.],lp_A,lp_b,
        [(None,None)]*147+[(0.,None)],options)
    save(output/"RECONSTRUCTION_LP.json",primary_record)
    if not primary.success:raise RuntimeError("old compilation LP failed; no tuning or new evaluation")
    failed_or_passed_lp=compile_module.inspect_candidate("uncapped_min_linf",primary.x[:147],base,ctx,
        ActualPolicy,worlds,A,b,cap)
    save(output/"RECONSTRUCTION_LP_FORWARD.json",failed_or_passed_lp)
    check_budget();qp_start=time.process_time()
    def callback(_delta):
        check_budget()
        if time.process_time()-qp_start>45.:raise TimeoutError("old fixed QP CPU budget exceeded")
    qp=minimize(lambda d:.5*float(d@d),primary.x[:147],jac=lambda d:d,
        constraints=[LinearConstraint(A,-np.inf,b)],method="SLSQP",callback=callback,
        options=dict(maxiter=400,ftol=1e-12,disp=False))
    save(output/"RECONSTRUCTION_QP_SOLVER.json",dict(success=bool(qp.success),status=int(qp.status),
        message=str(qp.message),iterations=int(qp.nit),objective=float(qp.fun)))
    if not np.isfinite(qp.x).all():raise RuntimeError("nonfinite reconstructed QP")
    qualification=compile_module.inspect_candidate("minimum_frobenius_qp",qp.x,base,ctx,ActualPolicy,worlds,A,b,cap)
    save(output/"OLD_1004_ACTUAL_FORWARD_QUALIFICATION.json",qualification)
    if not qualification["accepted_as_capped_compile"] or qualification["changed_binary64_words"]!=98:
        raise RuntimeError("old1004 actual actor qualification failed; no repair or new evaluation")
    data=gzip.decompress((root/"guard_weight_compile/private/minimum_frobenius_qp_checkpoint.json.gz").read_bytes())
    actual=sha(data);expected=protocol["candidates"]["expected_serialized_sha256"]["compiled_qp"]
    identities["compiled_qp"]=dict(serialized_sha256=actual,expected_sha256=expected,exact_match=actual==expected)
    if actual!=expected:
        save(output/"RECONSTRUCTION_IDENTITY_FAILURE.json",identities)
        raise RuntimeError("QP bits differ despite possible old-policy match; no coefficient substitution or new evaluation")
    models["compiled_qp"]=json.loads(data)
    save(output/"CANDIDATES_FROZEN.json",dict(identities=identities,old1004_qualification_passed=True,
        frozen_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        before_new_schedule_generation=True,new_test_results_used=False))
    return ctx,ActualPolicy,models,public_train,exposed,audit


def schedule_signature(public):
    return json.dumps({k:v for k,v in public.items() if k not in ("id","packets","packet_sha256")},sort_keys=True,separators=(",",":"))


def generate_schedules(protocol,ctx,public_train,exposed,audit):
    import numpy as np
    d=protocol["schedule"]
    known={schedule_signature(p) for p in public_train}
    known.update(schedule_signature(x["public"]) for x in exposed)
    for split in ("iid","ood"):
        history=read_gzip(audit.SOURCE/f"inputs/history/fit_53_{split}_WORLDS.json.gz")
        known.update(schedule_signature(x.get("public",x)) for x in history)
    seen=set();rows=[]
    for split in ("iid","ood"):
        domain=d[split+"_domain"]
        rng=np.random.default_rng(d["seed"]+(d["ood_seed_offset"] if split=="ood" else 0))
        for i in range(d["worlds_per_split"]):
            public=dict(schema=ctx.ns["SCHEMA"],id=f'{d["namespace"]}/{split}/{i}',
                deadline=6,initial_budget=3,target_tick=6,
                duration=rng.choice(domain["durations"],6).tolist(),drive=rng.choice(domain["drives"],6).tolist(),
                reliability=rng.choice(domain["reliabilities"],6).tolist(),read_price=rng.choice(domain["prices"],6).tolist(),
                read_delay=rng.choice(domain["delays"],6).tolist(),prior_distance=float(rng.choice(d["prior_distances"])),
                latency_price=domain["latency_price"],repair_price=domain["repair_price"],failure_probability=domain["failure_probability"],
                packets=[f"not_read_{j}.json" for j in range(6)],packet_sha256=["0"*64]*6)
            ctx.ns["validate_public"](public)
            signature=schedule_signature(public)
            if signature in known or signature in seen:raise RuntimeError("frozen new schedule duplicates prior/peer schedule; no redraw")
            seen.add(signature);rows.append(dict(split=split,public=public))
    return rows


def evaluate_world(ctx,ActualPolicy,models,public,split,audit,protocol):
    import numpy as np
    from task_graph import backward_values
    cpu,wall=time.process_time(),time.perf_counter()
    state_map=audit.p.enumerate_states(ctx,public,True,protocol["evaluation"]["state_cap_per_world"])
    keys,states=list(state_map),list(state_map.values())
    indices={key:i for i,key in enumerate(keys)}
    initial_index=indices[audit.canonical(ctx.initial(public))]
    order=sorted(range(len(states)),key=lambda i:states[i]["tick"])
    masks=np.asarray([ctx.legal(public,s) for s in states])
    actions={}
    for name in protocol["candidates"]["arms"]:
        actor=ActualPolicy(models[name])
        selected=[]
        for state,mask in zip(states,masks):
            scores=np.asarray(actor.predict(public,state)["q"])
            if not np.isfinite(scores).all():raise ArithmeticError("nonfinite actual actor output")
            selected.append(int(np.argmax(np.where(mask,scores,-np.inf))))
        actions[name]=np.asarray(selected,dtype=np.int64)
    model=ctx.NumpyPolicy(models["A"])
    laws={"learned":audit.p.OwnTableLaw(model,ctx),"independent":ctx.law}
    reports={}
    for law_name,law in laws.items():
        graph=audit.law_graph(ctx,public,states,indices,ctx.Oracle(public,law,model.confusion))
        base=backward_values(order,actions["A"],graph["terminal_rewards"],graph["edges"])
        arms={}
        for name in protocol["candidates"]["arms"]:
            values=backward_values(order,actions[name],graph["terminal_rewards"],graph["edges"])
            delta=values-base
            arms[name]=dict(root_utility=float(values[initial_index]),root_delta_from_A=float(delta[initial_index]),
                all_state_min_delta=float(delta.min()),all_state_mean_delta=float(delta.mean()),
                all_state_negative_count=int(np.count_nonzero(delta < -protocol["evaluation"]["negative_tolerance"])),
                changed_actions_from_A=int(np.count_nonzero(actions[name]!=actions["A"])),
                selected_actions_sha256=sha(actions[name].tobytes()),all_state_values_sha256=sha(values.tobytes()))
        reports[law_name]=dict(arms=arms,probability_sum_error_max=graph["probability_sum_error_max"])
    return dict(world_id=public["id"],split=split,full_states=len(states),
        public_sha256=sha(audit.canonical(public).encode()),state_order_sha256=sha(audit.canonical(keys).encode()),
        results=reports,cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall)


def aggregate(rows,protocol):
    import numpy as np
    out={}
    for split in ("iid","ood"):
        group=[r for r in rows if r["split"]==split]
        if len(group)!=protocol["schedule"]["worlds_per_split"]:raise ValueError("incomplete split")
        laws={}
        for law in ("learned","independent"):
            arms={}
            for name in protocol["candidates"]["arms"]:
                data=[r["results"][law]["arms"][name] for r in group]
                arms[name]=dict(mean_root_utility=float(np.mean([x["root_utility"] for x in data])),
                    mean_root_delta_from_A=float(np.mean([x["root_delta_from_A"] for x in data])),
                    min_world_root_delta=min(x["root_delta_from_A"] for x in data),
                    negative_root_worlds=sum(x["root_delta_from_A"] < -protocol["evaluation"]["negative_tolerance"] for x in data),
                    all_state_negative_count=sum(x["all_state_negative_count"] for x in data),
                    worst_all_state_delta=min(x["all_state_min_delta"] for x in data),
                    changed_actions_from_A=sum(x["changed_actions_from_A"] for x in data),
                    tested_state_nonregression=all(x["all_state_negative_count"]==0 for x in data))
            laws[law]=arms
        out[split]=dict(worlds=len(group),full_states=sum(r["full_states"] for r in group),laws=laws)
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-commit",default="01487bc6076a23e72d5a447d37a15752ef4efe8b")
    parser.add_argument("--bundle-dir",type=Path,help="Optional existing public neuron bundle; every required file hash is checked.")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--prepare-only",action="store_true",help="Reconstruct/qualify only; do not generate or score new schedules.")
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    started_wall,started_cpu=time.perf_counter(),time.process_time()
    protocol_data=(HERE/"PROTOCOL_FROZEN.json").read_bytes();protocol=json.loads(protocol_data)
    progress="environment"
    try:
        binding=json.loads((HERE/"PUBLIC_RUNTIME_BINDING.json").read_text())
        if binding["protocol_sha256"]!=sha(protocol_data) or args.runtime_commit!=binding["runtime_commit"]:
            raise ValueError("public Runtime binding differs from the frozen source commitment")
        import numpy as np
        import scipy
        expected=protocol["execution"]["environment"]
        actual=dict(python=f"{sys.version_info.major}.{sys.version_info.minor}",numpy=np.__version__,scipy=scipy.__version__)
        save(args.output/"RUN_STARTED.json",dict(protocol_sha256=sha(protocol_data),runner_sha256=sha(Path(__file__).read_bytes()),
            fetch_helper_sha256=sha((HERE/"fetch_source_bundle.py").read_bytes()),runtime_commit=args.runtime_commit,
            utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),environment=actual,prepare_only=args.prepare_only))
        if actual!=expected:raise RuntimeError("frozen environment versions differ; install requirements before executing")
        def check_budget():
            if time.perf_counter()-started_wall>protocol["execution"]["total_work_wall_limit_seconds"]:
                raise TimeoutError("frozen complete-stage wall budget exceeded")
        # The model-bearing temporary tree is deliberately outside /kaggle/working.
        with tempfile.TemporaryDirectory(prefix="hepta_fit53_private_",dir="/tmp") as scratch:
            root=Path(scratch)/"neuron"
            progress="public_source_fetch"
            receipt=materialize(protocol,args.runtime_commit,root,args.bundle_dir)
            save(args.output/"PUBLIC_SOURCE_BINDING.json",receipt)
            progress="old_candidate_reconstruction_and_qualification"
            ctx,ActualPolicy,models,train,exposed,audit=reconstruct(root,protocol,args.output,check_budget)
            check_budget()
            if args.prepare_only:
                save(args.output/"PREPARED_ONLY.json",dict(status="qualified_no_new_schedules_generated_or_scored",protocol_sha256=sha(protocol_data)))
                return
            progress="new_schedule_generation"
            schedules=generate_schedules(protocol,ctx,train,exposed,audit)
            schedules_sha=save(args.output/"FRESH_SCHEDULES.json",schedules)
            progress="new_schedule_evaluation"
            rows=[]
            for item in schedules:
                check_budget()
                row=evaluate_world(ctx,ActualPolicy,models,item["public"],item["split"],audit,protocol)
                rows.append(row)
                save(args.output/"worlds"/(item["split"]+"_"+item["public"]["id"].rsplit("/",1)[1]+".json"),row)
                print(json.dumps(dict(stage="world_complete",id=row["world_id"],states=row["full_states"])),flush=True)
            if len(rows)!=32:raise ArithmeticError("incomplete declared experiment")
            summary=dict(status="complete_all32_worlds_four_arms_two_laws",protocol_sha256=sha(protocol_data),
                schedules_sha256=schedules_sha,candidate_seal_sha256=sha((args.output/"CANDIDATES_FROZEN.json").read_bytes()),
                aggregate=aggregate(rows,protocol),total_cpu_seconds=time.process_time()-started_cpu,
                total_wall_seconds=time.perf_counter()-started_wall,scope=protocol["scope"],new_weights_uploaded=False)
            save(args.output/"RESULTS.json",summary)
            print(json.dumps(dict(stage="complete",wall_seconds=summary["total_wall_seconds"])),flush=True)
    except BaseException as error:
        save(args.output/"FAILURE.json",dict(status="incomplete_fail_closed",stage=progress,error_type=type(error).__name__,
            message=str(error),traceback=traceback.format_exc(),protocol_sha256=sha(protocol_data),
            no_parameter_repair_or_retuning=True,total_wall_seconds=time.perf_counter()-started_wall))
        raise

if __name__=="__main__":main()
