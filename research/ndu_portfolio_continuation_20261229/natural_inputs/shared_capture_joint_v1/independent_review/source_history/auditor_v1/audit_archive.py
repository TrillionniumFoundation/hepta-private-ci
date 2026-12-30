"""Opaque byte/CRC checks, source/input retention and partial-record consistency."""
import hashlib
import json
from pathlib import PurePosixPath
import zipfile
from audit_support import A, P, W, AXES, FULL, RAW, FREEZE_SHA, INPUT_SHA, identity, canonical

def archive_checks(a,q,run):
    a.stage="opaque-artifacts-and-source-retention"
    manifest_path=W/"artifacts/shared_capture_artifact_manifest.json"
    m=a.load(manifest_path,{"bytes":30582,"sha256":"1318e6b11d5078120c1709c3af16544b2a8dfa5e553c9ccce05ea7111b939906"})
    a.check("archive-groups",sorted(m["archives"]),["inputs","owners","public","tensors"])
    public_allowed=set("sources/"+name for name in run["source_before"])
    public_allowed.update("results/"+name for name in run["public_names_present"])
    public_allowed.update(("CHILD_COMMAND.json","CHILD_PREFLIGHT.json","RESOURCES.json","RUN_RECEIPT.json",
        "SUPERVISOR_COMMAND.json","SUPERVISOR_RECEIPT.json","logs/qualification.stderr.log",
        "logs/qualification.stdout.log","logs/supervisor.stderr.log","logs/supervisor.stdout.log"))
    tensors=set("results/"+name for name in run["private_names_present"]["tensors"])
    owners=set("results/"+name for name in run["private_names_present"]["owners"])
    inputs=set("inputs/"+name for name in run["input_before"])
    inputs.update("results/"+name for name in run["fresh_input_after"])
    sets={"public":public_allowed,"tensors":tensors,"owners":owners,"inputs":inputs}
    sizes={"public":93,"tensors":4,"owners":2,"inputs":20}
    actual_original_total=0
    for kind,row in m["archives"].items():
        archive=W/row["original_relative_path"]
        wanted={k:row[k] for k in ("bytes","sha256")}
        a.track(archive,wanted);actual_original_total+=wanted["bytes"]
        a.check("archive-member-count:"+kind,len(row["members"]),sizes[kind])
        a.check("archive-whitelist:"+kind,sorted(row["members"]),sorted(sets[kind]))
        a.check("archive-privacy:"+kind,row["is_private"],kind!="public")
        with zipfile.ZipFile(archive) as z:
            names=z.namelist()
            a.check("zip-unique:"+kind,len(names),len(set(names)))
            a.check("zip-set:"+kind,sorted(names),sorted(row["members"]))
            a.check("zip-crc:"+kind,z.testzip(),None)
            for name,expected in row["members"].items():
                rel=PurePosixPath(name)
                a.check("zip-safe:"+kind+":"+name,not rel.is_absolute() and ".." not in rel.parts and "\\" not in name)
                raw=z.read(name)
                measured={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
                a.check("zip-member:"+kind+":"+name,measured,expected)
                if name.startswith("sources/"):
                    original=W/name.removeprefix("sources/")
                elif name.startswith("inputs/"):
                    original=W/"private_inputs"/name.removeprefix("inputs/")
                else:
                    original=W/name
                a.track(original,expected)
                if kind=="public":
                    a.track(P/name,expected)
                    a.check("public-no-private-suffix:"+name,not name.endswith((".pt",".sqlite",".u8",".s16le",".npz",".wav")))
        joined=hashlib.sha256();total=0
        for part in row["delivery"]["parts"]:
            f=W/"artifacts"/part["file"]
            a.track(f,{k:part[k] for k in ("bytes","sha256")})
            raw=f.read_bytes();joined.update(raw);total+=len(raw)
            a.check("delivery-single-cap:"+part["file"],len(raw)<=4*1024*1024)
        a.check("delivery-original-bytes:"+kind,{"bytes":total,"sha256":joined.hexdigest()},wanted)
    a.check("complete-public-tree",sorted(str(p.relative_to(P)) for p in P.rglob("*") if p.is_file()),sorted(public_allowed))
    a.check("original-archive-total",actual_original_total,m["total_original_archive_bytes"])
    delivered=[p for p in (W/"artifacts").iterdir() if p.is_file()]
    a.check("delivery-count",len(delivered),5)
    delivery_total=sum(a.track(p)["bytes"] for p in delivered)
    a.check("actual-delivery-total",delivery_total,1481700)
    a.check("manifest-delivery-total",m["total_delivery_bytes_including_manifest"],delivery_total)
    a.check("same-job-cap",delivery_total<=96*1024*1024)
    a.check("same-job-with-conservative-platform-reserve",delivery_total+8*1024*1024<=96*1024*1024)
    for key in ("passed","archive_collection_complete","whole_tree_quiescence_checked_before_collection",
                "all_original_files_and_ZIPs_retained","transport_invariants_passed","scientific_stage_passed"):
        a.check("archive-record:"+key,m[key])
    a.check("no-public-private-payload",m["public_contains_tensor_database_raw_or_weight_payload"],False)
    a.check("no-scientific-retry",m["scientific_retry_performed"],False)
    a.check("new-private-tensor-count",m["actual_private_tensor_count"],4)
    a.check("unlisted-private-files",run["private_names_present"]["unlisted"],[])
    a.check("source-before-after",run["source_before"],run["source_after"])
    a.check("source-count",len(run["source_before"]),56)
    for name,row in run["source_before"].items():
        a.track(W/name,row);a.track(P/"sources"/name,row)
    freeze=a.load(P/"sources/metadata/SOURCE_FREEZE_V1.json")
    a.check("freeze-sha",identity(P/"sources/metadata/SOURCE_FREEZE_V1.json")["sha256"],FREEZE_SHA)
    a.check("science-source-count",len(freeze["files"]),41)
    science_before=a.load(P/"results/SOURCE_BEFORE.json")
    a.check("science-before-exact-freeze",science_before,freeze["files"])
    for rel in ("results/SOURCE_AFTER.json","results/crash/SOURCE_BEFORE.json",
                "results/resume/SOURCE_BEFORE.json","results/resume/SOURCE_AFTER.json"):
        a.check("scientific-source-equivalence:"+rel,a.load(P/rel),science_before)
    for name,row in freeze["files"].items():
        a.check("source-packet-binding:"+name,run["source_before"]["science_repo/"+name],row)
    a.check("input-before-after",run["input_before"],run["input_after"])
    a.check("provider-input-before-after",run["provided_input_before"],run["provided_input_after"])
    a.check("original-input-count",len(run["input_before"]),11)
    a.check("input-manifest-original-sha",run["input_before"]["INPUT_MANIFEST.json"]["sha256"],INPUT_SHA)
    for name,row in run["input_before"].items():a.track(W/"private_inputs"/name,row)
    ib=a.load(P/"results/INPUT_BEFORE.json")
    a.check("entry-input-binding",ib["files"],run["input_before"])
    for rel in ("results/INPUT_AFTER.json","results/crash/INPUT_BEFORE.json"):
        a.check("entry-input-unchanged:"+rel,a.load(P/rel),ib)
    fresh_expected={k:v for k,v in run["input_before"].items() if k not in RAW}
    a.check("fresh-nine-files",q["fresh_nonraw_files"],fresh_expected)
    for name in RAW:a.check("fresh-raw-actually-absent:"+name,not (W/"results/fresh_inputs"/name).exists())
    for rel in ("results/resume/INPUT_BEFORE.json","results/resume/INPUT_AFTER.json"):
        obj=a.load(P/rel)
        a.check("fresh-inputs:"+rel,obj["files"],fresh_expected)
        a.check("fresh-absent-report:"+rel,sorted(obj["raw_views_absent"]),sorted(RAW))
    for name,row in run["fresh_input_after"].items():a.track(W/"results"/name,row)
    for rel in ("results/crash/ENTRY_RECEIPT.json","results/crash/SOURCE_AFTER.json"):
        a.check("intentional-exit-has-no-normal-terminal:"+rel,not (P/rel).exists())
    for mode,prefix in (("full","results"),("resume","results/resume")):
        entry=a.load(P/prefix/"ENTRY_RECEIPT.json")
        a.check("entry-mode:"+mode,entry["mode"],mode)
        a.check("entry-one-cpu:"+mode,len(entry["affinity"]),1)
        a.check("entry-torch:"+mode,entry["torch"],"2.9.1+cpu")
        a.check("entry-threads:"+mode,[entry["torch_threads"],entry["interop_threads"]],[1,1])
        a.check("entry-AS:"+mode,entry["per_process_rlimit_as"],[16*1024**3]*2)
        a.check("entry-deadlines:"+mode,[entry["internal_seconds"],entry["scientific_tree_seconds"],entry["external_H_seconds"]],[180,240,600])
        a.check("entry-within-internal:"+mode,entry["elapsed_seconds"]<180)
        a.check("entry-no-native-or-training:"+mode,[entry["native_invocations"],entry["training_updates"]],[0,0])
        a.check("entry-no-aggregate-inference:"+mode,entry["resource_observation"]["aggregate_enforcement_established"],False)
        a.check("entry-cgroup-observation:"+mode,entry["resource_observation"]["observed_current_cgroup"]["memory_max"],str(2*1024**3))
    parts=a.jsonl(P/"results/RESULTS.partial.jsonl")
    expected_stages=["image_reference_saved","video_reference_saved","normal_states_saved","normal_checked",
                     "crash_process_exit","resume_process_exit","fresh_semantic_comparison"]
    a.check("partial-exact-stages",[r["stage"] for r in parts],expected_stages)
    for index,name in enumerate(("IMAGE_REFERENCE.pt","VIDEO_REFERENCE.pt","NORMAL_STATES.pt")):
        a.check("private-identity-partial:"+name,parts[index]["value"],m["archives"]["tensors"]["members"]["results/"+name])
    a.check("partial-normal",parts[3]["value"],q["normal"])
    for index,mode in ((4,"crash"),(5,"resume")):a.check("partial-child:"+mode,parts[index]["value"],q["child_runs"][mode])
    a.check("partial-final",parts[6]["value"],{"payloads":q["model_payloads_bitwise_equal"],
        "controller":q["semantic_controller_equal"],"emitted_suffix":q["emitted_suffix_bitwise_equal"],
        "accounting":True,"combined_physical_work":q["combined_physical_work"]})
    rejection_summaries=a.jsonl(P/"results/REJECTIONS.partial.jsonl")+a.jsonl(P/"results/resume/REJECTIONS.partial.jsonl")
    a.check("partial-rejections",rejection_summaries,
        [{k:r[k] for k in ("name","rejected","unchanged","global_rng_unchanged","error")} for r in q["rejections"]])
    failure=a.load(P/"results/crash/CRASH_EXCEPTION_CONTEXT.json")
    a.check("intentional-crash-context-stage",failure["stage"],"committed_before_bridge_return")
    a.check("failure-context-not-claim-arbitrary-kill",failure["hard_kill_physical_cost_recovery_claim"],False)
    a.check("failure-context-meter",failure["captured"]["meter"],q["crash"]["meter"])
    a.check("failure-context-owner",failure["captured"]["owner_crash-resume"],q["crash"]["owner"])
    a.check("failure-context-errors",failure["errors"],{})
    a.check("failure-context-omissions",failure["omitted"],{})
    history=a.load(A/"collection_review_history_v1/V1_FAILURE_AND_CORRECTION.json")
    a.check("collector-original-exit",history["previous"]["status"]["exit_code"],1)
    a.check("collector-original-assertion","assert private_count==4" in history["previous"]["stderr"])
    a.check("collector-no-scientific-reruns",history["scientific_reruns"],0)
    a.check("collector-science-unchanged",history["original_scientific_outputs_unchanged"])
    rog=a.load(A/"ROG_RUN_RECEIPT.json",{"bytes":6428,"sha256":"2876cc37380d2d66de93acfc25ea151890d1623552ad2c3ea73b5319024ebace"})
    a.check("authoritative-scientific-status",[rog["authoritative_status"]["state"],rog["authoritative_status"]["exit_code"]],["succeeded",0])
    a.check("authoritative-unique-job",rog["authoritative_status"]["job_id"],"1a2c4f5c71a-49c7-1c890")
    a.check("authoritative-not-timeout",rog["authoritative_status"]["timed_out"],False)
    a.check("authoritative-original-run", {k:rog["original_run_receipt"][k] for k in ("bytes","sha256")},identity(P/"RUN_RECEIPT.json"))
    return {
        "public_members":93,"original_archive_member_counts":sizes,"new_private_tensors":4,
        "original_input_files":11,"fresh_nonraw_copies":9,"science_sources":41,"packet_sources":56,
        "delivered_regular_files":5,"delivery_bytes":delivery_total,
        "private_values_deserialized":False,
        "original_collector_failure":{"identity":identity(A/"collection_review_history_v1/V1_FAILURE_AND_CORRECTION.json"),
            "job_id":history["previous"]["status"]["job_id"],"exit_code":1,"stderr":history["previous"]["stderr"],
            "reason":history["reason"],"scientific_reruns":0,
            "raw_launch_and_launch_nonce_excluded_from_public_projection":True},
        "resources":{"affinity":run["resources"]["affinity"],"per_process_AS_bytes":16*1024**3,
            "cgroup_memory_max_observed":2*1024**3,"aggregate_whole_tree_enforcement_claim":False},
        "timing":{"scientific_entry_seconds":a.load(P/"results/ENTRY_RECEIPT.json")["elapsed_seconds"],
            "supervisor_scientific_seconds":run["supervision"]["scientific_seconds"],
            "driver_inclusive_before_final_manifest":m["driver_seconds_before_final_manifest"]},
    }
