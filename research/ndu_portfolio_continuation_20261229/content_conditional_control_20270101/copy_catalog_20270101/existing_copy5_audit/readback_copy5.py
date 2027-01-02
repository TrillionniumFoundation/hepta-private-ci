"""Reconcile existing records. Zero model, owner, native, score, or inverse calls."""
import argparse, ast, hashlib, json, struct
from fractions import Fraction as F
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def canon(x): return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def main():
    p=argparse.ArgumentParser(); p.add_argument("--input",type=Path,required=True); p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(); raw=a.input.read_bytes(); packet=json.loads(raw); checks=[]; docs={}; sources={}; pins=[]
    def ck(name,ok):
        checks.append(dict(name=name,passed=bool(ok)))
        if not ok: raise ValueError(name)
    ck("fixed_commit",packet["fixed_ref"]=="3513db35a4f91abf17fc1883e82f6083d9768e73")
    for r in packet["entries"]:
        b=r["text"].encode(); ck("raw_identity:"+r["path"],len(b)==r["bytes"] and sha(b)==r["sha256"] and blob(b)==r["git_blob"])
        docs[r["path"]]=r["text"]; pins.append({k:r[k] for k in ("path","bytes","sha256","git_blob")})
        if r["path"].endswith(".py"): sources[Path(r["path"]).name]=r["text"]
    r=packet["new28_result"]; b=r["text"].encode()
    ck("28c6_original_identity",len(b)==r["bytes"] and sha(b)==r["sha256"] and blob(b)==r["git_blob"])
    new=json.loads(r["text"])
    def read(n): return json.loads(docs["actual_originals/"+n])
    v=read("results/prefix/PAID_VALUE.json"); prefix=read("results/prefix/PHASE_RESULT.json")
    suffix=read("results/suffix/PHASE_RESULT.json"); state=read("results/suffix/PHASE_STATE.json")
    failure=read("results/charged_failure/PHASE_RESULT.json"); final=read("results/THREE_PHASE_RESULT.json")
    validation=read("results/normal_owner/native/00/VALIDATION.json"); receipt=read("results/normal_owner/native/00/RECEIPT.json")
    output=docs["actual_originals/results/normal_owner/native/00/OUTPUT.tsv"]
    # Evaluate only literal prices plus the three reviewed pure catalog functions.
    # No module imports or adapter/planner execution entries are evaluated.
    wanted={"AXES","HORIZON","PROFILE","COSTS","PRICE_SPEC"}; env={}
    for n in ast.parse(sources["portfolio_catalog.py"]).body:
        if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in wanted:
            env[n.targets[0].id]=ast.literal_eval(n.value)
    ck("five_literal_constants",set(env)==wanted); env["LEGACY_COSTS"]=env["COSTS"]; body=[]
    for n in ast.parse(sources["copy_catalog.py"]).body:
        if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in {"IMAGE_MODES","COPY_COST","FULL_LIMITS"}: body.append(n)
        if isinstance(n,ast.FunctionDef) and n.name in {"action_cost","physical","all_plans"}: body.append(n)
    exec(compile(ast.Module(body=body,type_ignores=[]),"archived_pure_catalog","exec"),env)
    old=env["all_plans"](); ck("15_plans_each",len(old)==len(new["plans"])==15); deltas=[]
    modes={"absent":"omit","learned":"neural","copy":"known_copy"}
    for o in old:
        n=next(p for p in new["plans"] if p["image_mode"]==modes[o["image_mode"]] and p["video"]==o["video"])
        ck(o["key"]+":physical",o["physical_cost"]==n["physical_cost"])
        ck(o["key"]+":generation",o["generation_owner_operations"]==n["generation_owner_operations"])
        ck(o["key"]+":cleanup",n["cleanup_owner_operations"]==o["cleanup_owner_operations"]+1 and n["close_owner_operations"]==o["close_owner_operations"])
        for x,y in zip(o["steps"],n["steps"]):
            mapped=[["image" if k=="image_copy" else k,z] for k,z in y["actions"]]
            ck(o["key"]+":slot"+str(x["slot"]),x["actions"]==mapped and x["physical_cost"]==y["physical_cost"] and x["cumulative_physical"]==y["cumulative_physical"] and x["cumulative_owner_operations"]==y["cumulative_owner_operations"] and x["progress_after"]==[sum(y["progress_after"][:2]),y["progress_after"][2]] and y["fee_rate_ticks"]-x["fee_rate_ticks"]==(100000 if x["slot"]==7 else 0))
        deltas.append(dict(old=o["key"],new=n["key"],physical_equal=True,additional_owner_operations=1,additional_slot7_ticks=100000))
    plan=next(x for x in old if x["key"]==v["selected_key"])
    ck("selected_original_plan",plan==v["selected_plan"])
    ck("full15_evaluated5",v["full_feasible_catalog_keys"]==[x["key"] for x in old] and v["evaluated_catalog_keys"]==[x["key"] for x in old if x["image_mode"]=="copy"])
    ck("limited_claims",v["authority"]=="DENY_ALL" and v["full_setup_ndu_value"] is None and v["statistical_or_natural_global_optimality_claim"] is False and v["proof_and_validation_host_work_priced_by_original_tariff"] is False)
    axes=env["AXES"]; price=env["PRICE_SPEC"]; total=dict.fromkeys(axes,0); ops=3
    for i,r in enumerate(suffix["stage_costs"]):
        actions=r["operations"]+r.get("cleanup_close_operations",[])
        costs={k:sum(o["ticket"]["cost"][k] for o in actions) for k in axes}
        fee=sum(costs[k]*q for k,q in zip(axes,price["resource_ticks_per_unit"]))+len(actions)*price["owner_operation_ticks"]
        ck("actual_fee:"+str(i),r["slot"]==i and fee==r["fee_rate_ticks"]==plan["steps"][i]["fee_rate_ticks"])
        ck("actual_physical:"+str(i),r["physical_cost"]==costs and list(costs.values())==plan["steps"][i]["physical_cost"])
        for k in axes: total[k]+=costs[k]
        ops+=len(actions)
    ck("23_owner_ops",ops==23==final["actual_normal_owner_operations"]==state["owner_run"]["used_operations"])
    ck("physical_totals",total==suffix["total_reservations"]==final["actual_normal_reservations"])
    roots=[x.split("\t") for x in output.splitlines() if x.startswith("ROOT\t")]; ck("one_native_ROOT",len(roots)==1); work=int(roots[0][-1])
    ck("work_record_distinction",work==55810==v["native_completed_work"]==validation["native_completed_work"] and receipt["native_completed_work"] is None)
    ck("native_output_identity",sha(output.encode())==validation["output_sha256"]==v["native_evidence"][0]["output_sha256"]==receipt["OUTPUT.tsv"]["sha256"])
    ck("native_input_identity",validation["input_sha256"]==receipt["input_sha256"]==v["native_evidence"][0]["input_sha256"])
    setup=price["selector_fixed_ticks"]+work*price["native_tick_price"]+3*price["owner_operation_ticks"]
    ck("setup1355810",setup==1355810==v["setup_fee_ticks"])
    def num(x): return F.from_float(struct.unpack(">d",bytes.fromhex(x))[0])
    iv={k:tuple(map(num,z)) for k,z in v["evaluated_generation_intervals_f64_bits"].items()}
    lo,hi=iv[v["selected_key"]]; gap=lo-max(z[1] for k,z in iv.items() if k!=v["selected_key"])
    ck("recorded_intervals_strictly_separate",gap>0)
    ck("lower_bound_choice",max(iv,key=lambda k:iv[k][0])==v["selected_key"])
    ck("three_normal_fresh_children",final["passed"] and len(set(final["phase_pids"].values())|{final["pid"]})==4 and all(r["returncode"]==0 and not r["timed_out"] for r in final["phase_receipts"]))
    events=[e for e in state["actual_observation"]["owner"]["events"] if e["kind"]=="restore_portfolio"]; ck("one_restore",len(events)==1)
    rows={r["process_id"]:r for r in events[0]["payload"]["frontiers"]}
    for k,f in prefix["current"]["frontiers"].items(): ck("restore_epoch_only:"+k,rows[k]==dict(f,epoch=f["epoch"]+1))
    ck("raw_free_resume",suffix["restored_raw_calls"]==suffix["restored_native_calls"]==0 and suffix["restored_forward_calls"]==6 and state["bank_read_log"]==[])
    ck("paid_value_digest",sha(canon(v))==prefix["value_sha256"])
    ck("logical_vs_serialized_prefix",sum(plan["steps"][i]["physical_cost"][3] for i in (0,1))==15424 and prefix["current"]["retained"]["unacknowledged_emission_bytes"]==15480)
    ck("24_refusals_inclusive",prefix["refusal_count"]==19 and suffix["refusal_count"]==22 and failure["refusal_count"]==2 and final["actual_total_refusals"]==24)
    ck("charged_failure",failure["passed"] and failure["actual"]["owner"]["run"]["used_operations"]==3 and failure["actual"]["owner"]["run"]["remaining"]==failure["actual"]["owner"]["run"]["initial"] and failure["actual_model_calls"]==failure["actual_native_calls"]==0)
    ck("11_retained_prefixes",len(suffix["prefixes"])==11)
    freeze=read("transport/SOURCE_FREEZE_V2.json"); before=read("results/SOURCE_BEFORE_full.json")
    snap={p.split("/science_repo/",1)[1]:r for p,r in before.items()}
    ck("165_source_snapshot_pins",len(snap)==len(freeze["files"])==165 and all(snap[r["relative_path"]]==dict(bytes=r["bytes"],sha256=r["sha256"]) for r in freeze["files"]))
    ck("input_readback_unchanged",sha(a.input.read_bytes())==sha(raw))
    report=dict(schema="hepta.copy5-reuse-independent-readback.v1",passed=True,fixed_ref=packet["fixed_ref"],check_count=len(checks),checks=checks,original_identities=pins,catalog_deltas=deltas,new_28c6_result={k:packet["new28_result"][k] for k in ("bytes","sha256","git_blob")},
        actual=dict(owner_processes=4,noncontroller_members=3,plans=15,evaluated_native_plans=5,selected=v["selected_key"],native_calls=1,native_completed_work=work,native_spawn_receipt_work=None,setup_fee_ticks=setup,full_setup_ndu_value=None,owner_operations=ops,physical=total,restored_native_calls=0,restored_raw_calls=0,restored_neural_calls=6,refusals=24,retained_prefixes=11,logical_slot1_prefix_bytes=15424,serialized_slot1_outbox_bytes=15480,recorded_root_interval_separation_ratio=[str(gap.numerator),str(gap.denominator)]),
        this_readback_work=dict(candidate_module_imports=0,native_calls=0,inverse_solves=0,model_calls=0,owner_calls=0,scores=0,pure_catalog_enumerations=1),
        scope=dict(recorded_native_endpoints_reconciled_not_recomputed=True,full_165_source_bytes_not_all_downloaded_here=True,private_owner_db_not_read=True,private_media_or_weights_not_read=True,clean_process_handoff_not_injected_postcommit_crash=True))
    with a.output.open("x") as f: json.dump(report,f,sort_keys=True,indent=2); f.write("\n")
    print(json.dumps(dict(passed=True,checks=len(checks),bytes=a.output.stat().st_size,sha256=sha(a.output.read_bytes()),new_model_calls=0,new_inverse_solves=0)))

if __name__=="__main__": main()

