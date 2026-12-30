"""Audit original baseline artifacts only. Never import candidate models or launch a solver."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_bookkeeping_v1_2 import (AXES,KINDS,MAX,LIMITS,POLICIES,WORDS,F,
    canonical,digest,vec,trajectory,inspect_native,inspect_reference,cumulative)

BASE = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
ROOT = BASE/"execution/four_modal_baseline_setup_actual_rog_v1/public_review"
OUT = Path(__file__).resolve().parent
BUNDLE = BASE/"execution/four_modal_baseline_setup_bundle_v1"
checks=[];summary={};read_identities={}
def check(name,passed,detail=None):
    row=dict(check=name,passed=bool(passed))
    if detail is not None:
        row["detail"]=detail
    checks.append(row)
    if not passed:
        raise AssertionError(name)
def identity(path):
    path=Path(path);h=hashlib.sha256();n=0
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):
            h.update(b);n+=len(b)
    return dict(bytes=n,sha256=h.hexdigest())
def projection(row):
    return {k:row[k] for k in ("bytes","sha256")}
def raw(name):
    p=ROOT/name;b=p.read_bytes();read_identities[name]=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest());return b
def j(name):
    return json.loads(raw(name))
def exact(path,expected,name):
    actual=identity(path);check(name,actual==projection(expected));return actual
def inspect_sources(q,run,artifact):
    expected={"results/QUALIFICATION.json":(125584,"412bab7c56c5f737bedccc6f6550376cabb577e3cf58e9bd0f70dd57244f1a91"),
        "RUN_RECEIPT.json":(33623,"4dc78e6fdbb948f00108a4686261615633d0e5c7b0995c605b22e1defc6c86c0"),
        "ROG_RUN_RECEIPT.json":(3156,"0c6768576ccb47f30123d763d7a829273824ef06e2d7af7262b5ac1f8211a4da"),
        "ARTIFACT_REVIEW.json":(83111,"9d75f56ee4c16c9390f7f70309061646157a10dc4e2cf4b570430bfb952a93d5")}
    for name,(size,sha) in expected.items():
        exact(ROOT/name,dict(bytes=size,sha256=sha),"original/"+name)
    check("sources/count",len(run["source_before"])==96 and run["sources_unchanged"])
    check("freeze/science-and-input",q["source_freeze_sha256"]=="045ac8cdb16feb58caf7208392c644cee7ac2ce6af089273b7f727ffb405e979"
        and q["actual_inputs_sha256"]=="5e96d25ff7537a95219f7dc067204e06a40903bd24305ae7af7e19d7449a11c5")
    for name,expected in run["source_before"].items():
        exact(ROOT/"sources"/name,expected,"source/"+name)
    before=j("results/SOURCE_BEFORE.json")
    check("sources/scientific79",len(before)==79 and before==j("results/SOURCE_AFTER.json"))
    check("sources/subset",all(run["source_before"][k]==v for k,v in before.items()))
    frozen=json.loads((BUNDLE/"SOURCE_FREEZE.json").read_bytes())
    for name,row in before.items():
        check("scientific-bound/"+name,row==run["source_before"][name])
    original=json.loads((BUNDLE/"ACTUAL_INPUTS_ORIGINAL_V1.json").read_bytes())["files"]
    relocated=json.loads((BUNDLE/"ACTUAL_INPUTS_EXECUTION_V1.json").read_bytes())["files"]
    check("inputs/14",len(original)==len(relocated)==14 and set(original)==set(run["prerequisite_before"]))
    for name,row in original.items():
        exact(row["path"],row,"prerequisite/original/"+name)
        exact(relocated[name]["path"],row,"prerequisite/relocated/"+name)
        check("prerequisite/runtime/"+name,projection(row)==run["prerequisite_before"][name]["identity"]
            ==artifact["actual_prerequisite_checks"][name]["identity"])
    model=json.loads((BUNDLE/"RUN_INPUTS_V1.json").read_bytes()) if (BUNDLE/"RUN_INPUTS_V1.json").exists() else None
    check("inputs/15",len(run["input_before"])==len(artifact["private_input_checks"])==15)
    input_base=ROOT.parent/"four_modal_baseline_setup_work/private_inputs"
    for name,row in run["input_before"].items():
        matches=list(input_base.glob("*/"+name))
        check("input/unique/"+name,len(matches)==1)
        exact(matches[0],row["identity"],"input/staged/"+name)
        check("input/runtime/"+name,artifact["private_input_checks"][name]["identity"]==row["identity"])
    summary["identities"]=dict(packet_sources=96,scientific_sources=79,model_inputs=15,
        actual_prerequisites=14,private_input_deserialization=False)
    return before,original

def inspect_archives(artifact,run):
    public=[]
    for group in artifact["archives"]:
        p=Path(group["archive"]["path"]);exact(p,group["archive"],"archive/hash/"+p.name)
        with zipfile.ZipFile(p) as z:
            names=z.namelist()
            check("archive/central/"+p.name,len(names)==len(set(names))==group["members"]
                and names==group["member_names"] and all(not n.startswith("/") and ".." not in Path(n).parts for n in names))
            if group["visibility"]=="public":
                check("archive/public-crc",z.testzip() is None)
                public=names
                for name in names:
                    b=z.read(name)
                    check("public/member/"+name,raw(name)==b)
                    check("public/no-private-extension/"+name,Path(name).suffix.lower() not in
                        (".pt",".pth",".npz",".npy",".sqlite",".db",".wav",".png",".jpg",".u8",".s16le",".zip"))
    check("public/count",len(public)==478 and len(list(ROOT.rglob("*")))>478)
    actual={str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file()}
    check("public/exact-file-set",actual==set(public)|{"ROG_RUN_RECEIPT.json","ARTIFACT_REVIEW.json"})
    manifest_path=Path(artifact["original_artifact_manifest"]["path"])
    exact(manifest_path,artifact["original_artifact_manifest"],"artifact-manifest")
    summary["archives"]=dict(public_zip_members=478,public_files=480,
        private_archive_hashes_checked=2,private_archive_payloads_decoded=False,
        public_crc_independently_checked=True,private_crc_from_exact_runtime_receipt=True)

def inspect_runtime(q,run,rog):
    check("execution/once",run["scientific_launch_count"]==1 and run["scientific_exit_code"]==0
        and run["scientific_passed"] and not run["scientific_timeout"] and run["launch_error"] is None)
    check("execution/budgets",run["scientific_deadline_seconds"]==600 and 0<run["scientific_seconds"]<600
        and run["inherited_per_process_rlimit_as"]==[2147483648,2147483648]
        and len(run["affinity"]) in (1,2))
    for name in ("whole_tree_memory_enforcement","whole_tree_memory_after"):
        r=run[name];check("resource/"+name,r["memory_max_bytes"]==2147483648 and r["driver_present_in_cgroup"])
    s=run["supervision"]
    check("tree/quiescent",s["all_reaped"] and s["complete_tree_quiescent"] and s["passed"]
        and run["process_tree_quiescent_before_artifact_io"] and rog["tree_quiescent_before_artifact_review"])
    check("route/ROG",rog["authoritative_state"]=="succeeded" and rog["authoritative_exit_code"]==0
        and rog["job_id"]=="1a2c39fde97-49c7-1a083" and rog["cloud_allocation"] is False
        and rog["cloud_collect_or_release_claimed"] is False)
    check("science/scope",q["passed"] and q["execution_complete"] and q["policies"]==27
        and q["new_actual_baseline_paths"]==26 and q["native_deployment_calls"]==0
        and q["offline_native_calls"]==3 and q["training_updates"]==0 and q["conditional_variance"]==0
        and q["original_A_rerun"] is False and q["superiority_is_not_a_success_gate"]
        and q["same_semantic_multimodal_context_claim"] is False
        and q["natural_quality_or_new_holdout_claim"] is False)
    summary["execution"]=dict(job_id=rog["job_id"],scientific_seconds=run["scientific_seconds"],
        transport_seconds=rog["transport_seconds"],affinity=run["affinity"],cgroup_bytes=2147483648,
        whole_tree_quiescent=True,original_A_rerun=False,new_baseline_paths=26,
        offline_native_calls=3,training_updates=0)

def inspect_paths(q,before,prerequisites):
    summaries=[];records=j("results/FIXED_AUDIT_RECORDS.json");seal=j("results/SEALED_TRAJECTORIES.json")
    common=j("results/COMMON_PROBLEM.json");check("common/digest",digest(common)==q["common_problem_digest"])
    check("common/full-source",common["checked_graph_states"]==2478
        and common["identity_match_remains_required"] and common["explicit_fields"]["deterministic_quotient_variance"]==0)
    reuse=j("results/A_REUSE.json")
    check("A/not-rerun",reuse["new_model_calls"]==reuse["new_native_calls"]==0
        and reuse["original_native_work"]==2313211 and reuse["original_coverage_complete"] is False
        and reuse["original_tail_recovery_observed"] is False)
    check("trajectories/order",[r["policy"] for r in records]==POLICIES and len(seal["files"])==28
        and seal["all_actual_paths_complete"] and not seal["numerical_reference_opened"])
    pids=[];all_prefix=[]
    for i,policy in enumerate(POLICIES):
        rel="results/A_TRAJECTORY.json" if i==0 else "results/baseline_%02d/TRAJECTORY.json"%(i-1)
        t=j(rel);row=trajectory(t,check);summaries.append(row)
        expected=dict(policy=policy,setup_fee_ticks=12313211 if i==0 else 10000000,
            slots=[{k:s[k] for k in ("slot","fee_ticks")} for s in t["slots"]],
            terminal_loss_ticks=t["terminal_loss_ticks"],trajectory_sha256=identity(ROOT/rel)["sha256"])
        check(policy+"/fixed-audit-row",records[i]==expected and t["setup_fee_ticks"]==expected["setup_fee_ticks"])
        check(policy+"/sealed-trajectory",projection(seal["files"][policy])==identity(ROOT/rel))
        if i==0:
            check("A/physical-progress",row["progress"]==[32,2,2,0])
            continue
        base="results/baseline_%02d/"%(i-1);r=j(base+"RESULT.json")
        entry=j(base+"ENTRY_RECEIPT.json");proc=j("results/baseline_%02d.PROCESS_RECEIPT.json"%(i-1))
        pids.append(entry["pid"]);summary_row=q["baseline_summaries"][i-1]
        check(policy+"/result-summary",r["passed"] and r["policy"]==policy
            and summary_row["policy"]==policy and identity(ROOT/(base+"RESULT.json"))==summary_row["result_identity"]
            and r["physical_work"]==t["physical_work"] and r["owner"]==t["owner"]
            and r["trajectory_identity"]==identity(ROOT/rel))
        check(policy+"/execution",proc["returncode"]==0 and not proc["timed_out"] and proc["timeout_seconds"]==45
            and entry["mode"]=="baseline" and entry["training_updates"]==0 and entry["torch_threads"]==2
            and entry["interop_threads"]==1 and entry["sources_unchanged"] and entry["inputs_unchanged"]
            and entry["per_process_rlimit_as"]==[2147483648,2147483648])
        check(policy+"/all-source-before-after",j(base+"SOURCE_BEFORE.json")==before==j(base+"SOURCE_AFTER.json"))
        check(policy+"/no-native-training",r["native_deployment_calls"]==r["declared_native_work"]==r["training_updates"]==0
            and r["selector_calls"]==1 and r["model_parameters_unchanged"] and r["global_rng_unchanged"]
            and r["total_planning_computation_zero_claim"] is False and r["full_setup_value"] is None)
        expected_ad=row["admissions"];observed=r["admission_observations"]
        check(policy+"/root-admission-count",len(observed)==len(expected_ad)==row["physical_work"]["neural_calls"])
        for a,b in zip(expected_ad,observed):
            check(policy+"/pending-before-root/"+str(a["slot"]),b["kind"]==a["kind"]
                and b["batch_id"]=="four-baseline-slot-%02d"%a["slot"] and b["ticket_count"]==2
                and b["used_operations"]==a["used"] and b["remaining"]==a["remaining"])
        for k,p in zip(KINDS,row["progress"]):
            m=r["meter"][k];c=cumulative(k,p)
            check(policy+"/meter/"+k,tuple(m[x] for x in AXES[:3])==c[:3]
                and r["raw_attempts"][k]==r["raw_returns"][k]==int(p>0))
        check(policy+"/output-bytes",r["logical_output_bytes"]==row["physical_work"]["output_bytes"])
        correspondence=r["correspondence"];obj=r["objective"];obj_digest=digest(obj)
        check(policy+"/separate-binding",obj["common_problem"]==common and obj["policy"]==policy
            and correspondence["no_ignored_identity_guard"] and obj["native_optimal_table_claim"] is False
            and correspondence["baseline_controller_binding"]==t["full_bindings"]["controller"]
            and correspondence["original_controller_binding"]!=correspondence["baseline_controller_binding"]
            and t["owner"]["run"]["objective"]==obj_digest)
        for k in KINDS:
            old=correspondence["original_member_bindings"][k];new=correspondence["baseline_member_bindings"][k]
            check(policy+"/identity-correspondence/"+k,new==t["full_bindings"][k] and new["objective_digest"]==obj_digest
                and old["objective_digest"]!=new["objective_digest"]
                and all(old[n]==new[n] for n in ("model_generation","legal_actions_digest","support_digest","resource_profile_digest")))
        pc=j(base+"PREFIX_COMPARISONS.json")
        check(policy+"/prefix-scope",pc["passed"] and pc["A_intermediate_hidden_states_not_reconstructed"]
            and not pc["full_payload_bitwise_identity_claim"] and pc["unmatched_state_prefixes_reported_as_unavailable"])
        all_prefix.extend(pc["rows"])
    check("children/26-fresh-pids",len(set(pids))==26)
    prefix=j("results/ALL_PREFIX_COMPARISONS.json")
    check("prefix/concatenation",len(prefix)==1008 and prefix[4:]==all_prefix and all(x["reference_seed"] for x in prefix[:4]))
    cache={};equal=0;history=0;rng=0
    for i,row in enumerate(prefix):
        key=(row["kind"],row["service_progress"],row["phase"],row["action_index"])
        previous=cache.get(key);available=previous is not None
        check("prefix/projection/"+str(i),row["passed"] and row["equal_state_prefix_passed"]
            and row["original_A_output_prefix_passed"] and row["rng_passed"]
            and row["actual_equal_state_prefix_available"]==available
            and row["previous_policy"]==(previous[0] if previous else None)
            and (not available or row["numerical_projection_sha256"]==previous[1]))
        if not available:
            cache[key]=(row["policy"],row["numerical_projection_sha256"])
        if i>=4:
            equal+=available;history+=row["original_A_output_prefix_count"]
            rng+=row["original_A_rng_at_equal_readout_count_compared"]
    check("prefix/summary",equal==955 and history==5688 and rng==26 and q["prefix_checks"]["records"]==1004
        and q["prefix_checks"]["unavailable_A_intermediate_states_not_reconstructed"]
        and not q["prefix_checks"]["full_payload_identity_claim"])
    summary["paths"]=[{k:v for k,v in r.items() if k!="admissions"} for r in summaries]
    summary["prefix"]=dict(records=1004,original_seed_rows=4,equal_state_checks=equal,
        repeated_history_elements=history,rng_comparisons=rng,private_tensors_not_reloaded_by_reviewer=True)
    return records

def inspect_values(q,records):
    interval_rows=j("results/value_audit/ALL_POLICY_INTERVALS.json")
    check("values/identity",interval_rows==q["values"]["intervals"] and [x["policy"] for x in interval_rows]==POLICIES)
    input_seal=j("results/value_audit/AUDIT_INPUTS_SEALED.json")
    output_seal=j("results/value_audit/NATIVE_OUTPUTS_SEALED.json")
    check("value/order-seals",input_seal["all_27_actual_paths_sealed"]
        and input_seal["trajectory_seal_sha256"]==identity(ROOT/"results/SEALED_TRAJECTORIES.json")["sha256"]
        and output_seal["all_three_calls_completed"] and output_seal["reference_opened"] is False
        and output_seal["input_seal"]==identity(ROOT/"results/value_audit/AUDIT_INPUTS_SEALED.json"))
    for k,row in input_seal["files"].items():
        exact(row["path"],row,"audit-input-seal/"+k)
    for k,row in output_seal["files"].items():
        exact(row["path"],row,"native-output-seal/"+k)
    works=[];walls=[]
    for b in range(3):
        base="results/value_audit/batch_"+str(b)+"/";doc=j(base+"LAYOUT.json")
        graph=doc["graph"];layout=doc["layout"];sub=records[b*9:b*9+9]
        check("audit-graph/"+str(b),len(graph["nodes"])==334 and len(graph["actions"])==333
            and graph["layer_count"]==38 and graph["initial_state_id"]==0
            and graph["profile_words"]==WORDS and graph["ticks_per_cu"]==10000000000
            and doc["state_map"]["records"]==sub and digest(doc["state_map"])==graph["bindings"]["state_map_digest"])
        for i,r in enumerate(sub):
            lay=layout[i]
            check("audit-layout/"+str(b)+"/"+str(i),lay==dict(policy=r["policy"],root_action=i,
                generation_state_id=1+i,terminal_state_id=325+i,trajectory_sha256=r["trajectory_sha256"]))
            root_edge=graph["actions"][i]
            check("audit-setup/"+str(b)+"/"+str(i),root_edge==dict(state_id=0,local_index=i,
                next_state_id=1+i,fee_ticks=r["setup_fee_ticks"],count=1))
            for k in range(37):
                n=graph["nodes"][1+9*k+i]
                check("audit-chain-node/"+str(b)+"/"+str(i)+"/"+str(k),n==dict(id=1+9*k+i,
                    layer=k+1,terminal_value_ticks=-r["terminal_loss_ticks"] if k==36 else None))
                if k<36:
                    a=graph["actions"][9+9*k+i]
                    check("audit-chain-fee/"+str(b)+"/"+str(i)+"/"+str(k),a==dict(state_id=1+9*k+i,
                        local_index=0,next_state_id=1+9*(k+1)+i,fee_ticks=r["slots"][k]["fee_ticks"],count=1))
        raw_input=raw(base+"native/input.tsv");raw_output=raw(base+"native/stdout.tsv")
        check("audit-input-identical/"+str(b),raw_input==raw(base+"prepared_input.tsv"))
        parsed=inspect_native(raw_output,graph,raw_input,check,"native"+str(b))
        receipt=j(base+"native/NATIVE_RECEIPT.json");works.append(parsed["work"]);walls.append(receipt["wall_seconds"])
        check("native-success/"+str(b),receipt["returncode"]==0 and not receipt["timed_out"]
            and receipt["launch_attempt"]==b+1 and receipt["leaf_stopped"] and receipt["process_started"]
            and receipt["feedback_into_policy"] is False and receipt["audit_cost_not_added_to_deployed_setup"]
            and receipt["native_deadline_seconds"]==30 and receipt["native_max_operations"]==10000000
            and receipt["external_deadline_seconds"]==45 and receipt["completed_operations"]==parsed["work"])
        for i,r in enumerate(sub):
            v=interval_rows[b*9+i]
            check("native-values/"+r["policy"],v["full_setup"]==parsed["actions"][i]
                and v["generation"]==parsed["states"][1+i]["policy"]
                and v["audit_work"]==parsed["work"] and v["root_action"]==i and v["audit_batch"]==b)
    check("native/exact-work",works==[465776,466040,465450])
    reference=inspect_reference(j("results/value_audit/DECIMAL_REFERENCE.json"),
        j("results/value_audit/DECIMAL_COMPARISONS.json"),records,interval_rows,check)
    ndu=interval_rows[0];best=max(interval_rows[1:],key=lambda x:x["full_setup"][0]);differences=[]
    for row in interval_rows[1:]:
        lo=F.from_float(ndu["full_setup"][0])-F.from_float(row["full_setup"][1])
        hi=F.from_float(ndu["full_setup"][1])-F.from_float(row["full_setup"][0])
        differences.append(dict(policy=row["policy"],lower_exact=str(lo),upper_exact=str(hi),
            lower=float(lo),upper=float(hi),strict_ndu_win=lo>0,strict_ndu_loss=hi<0))
    wins=[x["policy"] for x in differences if x["strict_ndu_win"]]
    losses=[x["policy"] for x in differences if x["strict_ndu_loss"]]
    check("advantage/all-preserved",len(wins)==23 and len(losses)==3
        and best["policy"]=="priority_speech_image_text_video"
        and q["values"]["strict_advantage_is_not_a_pass_gate"])
    summary["values"]=dict(ndu=ndu,best_baseline=best,ndu_full_setup_strict_wins=23,
        ndu_full_setup_strict_losses=3,differences=differences,offline_native_work=works,
        offline_native_wall_seconds=walls,reference=reference,conditional_variance=0,
        semantic_quality_claim=False,full_setup_global_optimality_claim=False)

def main():
    started=time.monotonic();error=None
    try:
        q=j("results/QUALIFICATION.json");run=j("RUN_RECEIPT.json");rog=j("ROG_RUN_RECEIPT.json");artifact=j("ARTIFACT_REVIEW.json")
        before,prerequisites=inspect_sources(q,run,artifact)
        inspect_archives(artifact,run);inspect_runtime(q,run,rog)
        records=inspect_paths(q,before,prerequisites);inspect_values(q,records)
    except BaseException as e:
        error=dict(type=type(e).__name__,message=str(e)[:2048],traceback=traceback.format_exc()[-8192:])
    report=dict(schema="hepta.four-baseline-independent-readonly-audit.v1",all_passed=error is None,
        checks=checks,check_count=len(checks),summary=summary,error=error,
        scope="Original public metadata, exact file identities, integer/rational bookkeeping and stored numeric evidence only",
        model_calls=0,native_calls=0,decimal_root_calls=0,private_tensor_deserialization=False,
        original_artifacts_modified=False,source_identity=identity(__file__),
        helper_identity=identity(OUT/"audit_bookkeeping_v1_2.py"),read_public_identities=read_identities,
        elapsed_seconds=time.monotonic()-started)
    path=OUT/"ACTUAL_PUBLIC_AUDIT_V1_2.json"
    with path.open("x") as f:
        json.dump(report,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())
    print(json.dumps(dict(path=str(path),identity=identity(path),all_passed=report["all_passed"],
        checks=len(checks),error=error,summary=summary),ensure_ascii=False,sort_keys=True))
    if error:
        raise SystemExit(1)
if __name__=="__main__":
    main()
