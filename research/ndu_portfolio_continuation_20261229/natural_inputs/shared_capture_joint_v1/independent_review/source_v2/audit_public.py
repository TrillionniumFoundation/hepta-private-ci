"""Independent checks over original public JSON, without importing the science."""
from collections import Counter
import json
from audit_support import (A, P, W, AXES, KINDS, ROUNDS, COST, FULL, RAW, Q_ID, RUN_ID,
    FREEZE_SHA, INPUT_SHA, costs, consumed, digest, meter_total, projected_accounting)

NEGATIVES = [
    "required_text_unavailable", "required_speech_unavailable", "native_four_output_claim_unavailable",
    "context_digest_mismatch", "future_frame_as_input", "different_gray_derivation",
    "same_time_output_claim", "fashion_source_identity_substitution", "class_label_is_not_pairing_evidence",
    "duplicate_setup", "premature_close", "missing_registered_view", "wrong_image_support",
    "wrong_objective_restore", "physical_budget_overflow", "terminal_dispatch", "repeat_close",
    "setup_after_close", "stale_controller_epoch", "stale_video_epoch"]

def owner_checks(a, q, mode, end, restored=False):
    owner = q[mode]["owner"]; control = q[mode].get("controller", q[mode].get("committed_controller"))
    run = owner["run"]; stem = "owner:" + mode + ":"
    count = 1 + end + sum(len(x) for x in ROUNDS[:end]) + int(end == 8)
    a.check(stem+"operation-count", run["used_operations"], count)
    a.check(stem+"maximum", run["maximum_operations"], 20)
    a.check(stem+"initial", run["initial"], FULL)
    remaining = {k: FULL[k]-consumed(end)[k] for k in AXES}
    a.check(stem+"remaining", run["remaining"], remaining)
    a.check(stem+"objective", run["objective"], digest(q["objective"]))
    expected = {"capture-setup:controller": ("controller", "setup", {k:0 for k in AXES}, "succeeded")}
    batches = {"capture-setup": ["capture-setup:controller"]}
    for i, actions in enumerate(ROUNDS[:end]):
        batch = "capture-round-"+str(i).zfill(2)
        expected[batch+":controller"] = ("controller", "dispatch", {k:0 for k in AXES}, "succeeded")
        batches[batch] = [batch+":controller"]
        for action in actions:
            kind, step = action.split(".")
            stopped = (kind=="image" and i==1) or (kind=="video" and i==7)
            expected[batch+":"+kind] = (kind, step, dict(zip(AXES,COST[action])), "stopped" if stopped else "succeeded")
            batches[batch].append(batch+":"+kind)
    if end == 8:
        expected["capture-close:controller"] = ("controller","close",{k:0 for k in AXES},"stopped")
        batches["capture-close"] = ["capture-close:controller"]
    operations = {r["operation_id"]:r for r in owner["operations"]}
    a.check(stem+"unique-operations", len(operations), len(owner["operations"]))
    a.check(stem+"exact-operations", sorted(operations), sorted(expected))
    for op, (kind, action, cost, outcome) in expected.items():
        row = operations[op]; t=row["ticket"]
        a.check(stem+op+":kind-action-cost-outcome", [row["process_id"],t["action"],t["cost"],row["outcome"]],
            [kind,action,cost,outcome])
        a.check(stem+op+":ticket-id", t["operation_id"],op)
        a.check(stem+op+":ticket-frontier", [t["frontier"]["run_id"],t["frontier"]["process_id"]],[run["run_id"],kind])
    events=owner["events"]
    a.check(stem+"sequence", [r["sequence"] for r in events], list(range(1,len(events)+1)))
    expected_counts={"create_joint_run":1,"register_state":3,"admit":count,
        "admit_batch":len(batches),"complete_state":count,"complete_batch":len(batches)}
    if restored: expected_counts.update(restore_portfolio=1,acknowledge_local_consumer=2)
    a.check(stem+"event-counts", dict(Counter(r["kind"] for r in events)),expected_counts)
    by_kind={k:[r for r in events if r["kind"]==k] for k in expected_counts}
    admits={r["payload"]["operation_id"]:r for r in by_kind["admit"]}
    completes={r["payload"]["operation_id"]:r for r in by_kind["complete_state"]}
    a.check(stem+"admit-id-set",sorted(admits),sorted(expected))
    a.check(stem+"complete-id-set",sorted(completes),sorted(expected))
    for op in expected:
        a.check(stem+op+":admit-ticket",admits[op]["payload"],operations[op]["ticket"])
        c=completes[op]["payload"]
        a.check(stem+op+":complete-result",[c["outcome"],c["frontier"]["state_digest"]],
            [operations[op]["outcome"],operations[op]["result_digest"]])
        a.check(stem+op+":causal-admit-before-complete",admits[op]["sequence"]<completes[op]["sequence"])
    admitted={e["payload"]["batch_id"]:e for e in by_kind["admit_batch"]}
    committed={e["payload"]["batch_id"]:e for e in by_kind["complete_batch"]}
    a.check(stem+"batch-id-set",sorted(admitted),sorted(batches))
    a.check(stem+"committed-id-set",sorted(committed),sorted(batches))
    for batch,ops in batches.items():
        ae,ce=admitted[batch],committed[batch]
        a.check(stem+batch+":members",ae["payload"]["operation_ids"],ops)
        a.check(stem+batch+":complete-frontiers",ce["payload"]["frontiers"],
            [completes[op]["payload"]["frontier"] for op in ops])
        a.check(stem+batch+":atomic-event-order",
            max(admits[op]["sequence"] for op in ops)<ae["sequence"]<
            min(completes[op]["sequence"] for op in ops)<=max(completes[op]["sequence"] for op in ops)<ce["sequence"])
    processes={r["process_id"]:r for r in owner["processes"]}
    a.check(stem+"registered",sorted(processes),["controller","image","video"])
    for kind,row in processes.items():
        b=row["binding"]
        a.check(stem+kind+":binding",[b["model_generation"],b["objective_digest"],b["resource_profile_digest"]],
            [q["model_generation"],digest(q["objective"]),q["resource_digest"]])
        a.check(stem+kind+":all-digests",all(type(s) is str and len(s)==64 and set(s)<=set("0123456789abcdef") for s in b.values()))
        a.check(stem+kind+":epoch",row["epoch"],int(restored))
        a.check(stem+kind+":pending",row["pending_operation"],None)
        a.check(stem+kind+":revision",row["revision"],end+1+int(end==8) if kind=="controller" else min(end,2) if kind=="image" else end)
        a.check(stem+kind+":status",row["status"],"stopped" if end==8 or kind=="image" and end>=2 else "active")
    a.check(stem+"controller-progress",control["progress"],[min(end,2),end])
    a.check(stem+"controller-round",control["round"],end)
    a.check(stem+"controller-phase",control["phase"],"TERMINAL" if end==8 else "READY")
    a.check(stem+"controller-plan",json.loads(control["plan_json"]),q["objective"]["plan"])
    a.check(stem+"plan-digest",control["plan_digest"],digest(q["objective"]["plan"]))
    a.check(stem+"round-record-count",len(control["round_records"]),end)
    for i,record in enumerate(control["round_records"]):
        a.check(stem+"round:"+str(i),{k:record[k] for k in ("round","actions","progress_before","progress_after")},
            {"round":i,"actions":ROUNDS[i],"progress_before":[min(i,2),i],"progress_after":[min(i+1,2),i+1]})
        a.check(stem+"physical-count:"+str(i),len(record["physical_records"]),len(ROUNDS[i]))
        for j,r in enumerate(record["physical_records"]):
            action=ROUNDS[i][j];kind,step=action.split(".");op="capture-round-"+str(i).zfill(2)+":"+kind
            a.check(stem+op+":physical-costs",[r["quoted_cost"],r["observed_cost"]],[dict(zip(AXES,COST[action]))]*2)
            a.check(stem+op+":physical-identity",[r["process_id"],r["action"],r["operation_id"],r["outcome"]],[kind,step,op,expected[op][3]])
            a.check(stem+op+":state-digest",r["state_digest"],operations[op]["result_digest"])

def observations(a, q, mode, begin, end, epoch):
    rows=q[mode]["admission_observations"];expected=[]
    for i in range(begin,end):
        names=[action.split(".")[0] for action in ROUNDS[i]]
        members=["controller"]+names
        for kind in names:
            expected.append({"batch_id":"capture-round-"+str(i).zfill(2),"kind":kind,"members":members,
                "ticket_count":len(members),"epoch":epoch,"revision":i+1,
                "used_operations":2+i+min(i+1,2)+(i+1),
                "remaining":{k:FULL[k]-consumed(i+1)[k] for k in AXES}})
    a.check("entry-observations:"+mode,rows,expected)

def public_checks(a):
    a.stage="original-public-science"
    q=a.load(P/"results/QUALIFICATION.json",Q_ID);run=a.load(P/"RUN_RECEIPT.json",RUN_ID)
    a.check("qualification-schema",q["schema"],"hepta.shared-capture-joint-qualification.v1")
    a.check("scientific-passed",q["passed"])
    a.check("source-freeze-binding",q["source_freeze_sha256"],FREEZE_SHA)
    a.check("input-freeze-binding",q["input_manifest_sha256"],INPUT_SHA)
    a.check("objective-context-binding",q["objective"]["requests"]["context"],q["context"])
    a.check("context-digest",q["context"]["context_digest"],digest(q["context"]["source"]))
    a.check("resource-digest",q["resource_digest"],digest(q["objective"]["resource_profile"]))
    a.check("declared-costs",q["objective"]["resource_profile"]["next_action_cost"],{k:list(v) for k,v in COST.items()})
    a.check("full-cost-derived",consumed(8),FULL)
    a.check("round-plan",q["objective"]["plan"]["rounds"],ROUNDS)
    a.check("scope-required",q["context"]["required_modalities"],list(KINDS))
    a.check("scope-unavailable",q["context"]["unavailable_modalities"],["text","speech"])
    a.check("source-frames",q["context"]["source"]["context_frame_indices"],[0,1,2,3])
    a.check("view-image-times",[q["context"]["views"]["image"]["input_frame_indices"],q["context"]["views"]["image"]["output_frame_indices"]],[[3],[3]])
    a.check("view-video-times",[q["context"]["views"]["video"]["input_frame_indices"],q["context"]["views"]["video"]["output_frame_indices"]],[[0,1,2,3],[4,5,6,7]])
    a.check("derivation-weights",q["context"]["image_derivation"]["integer_rgb_weights"],[77,150,29])
    a.check("fixed-checkpoint-selection",[q["objective"]["requests"]["original_image_model"]["selected_step"],
        q["objective"]["requests"]["original_video_model"]["seed"],q["objective"]["requests"]["original_video_model"]["selected_step"]],[100,2993,400])
    for flag in ("controller_byte_identity_equal_claim","external_delivery_acknowledged","independent_sensor_pair",
                 "same_time_output_claim","common_four_modal_semantic_context_claim","shared_semantic_training_claim","ndu_optimality_claim"):
        a.check("explicit-limitation:"+flag,q[flag],False)
    for flag in ("semantic_controller_equal","emitted_suffix_bitwise_equal","accounting_equal",
                 "global_rng_unchanged","parameters_unchanged","replays_are_not_new_output","original_quality_results_unchanged"):
        a.check("original-scientific-assertion:"+flag,q[flag])
    a.check("no-new-native-or-training",[q["native_invocations"],q["training_updates"]],[0,0])
    a.check("reported-two-payload-equality",q["model_payloads_bitwise_equal"],{"image":True,"video":True})
    a.check("normal-original-json",a.load(P/"results/NORMAL_RESULT.json"),q["normal"])
    a.check("crash-original-json",a.load(P/"results/crash/CRASH_BOUNDARY.json"),q["crash"])
    a.check("resume-original-json",a.load(P/"results/resume/RESUME_RESULT.json"),q["resumed"])
    owner_checks(a,q,"normal",8);owner_checks(a,q,"crash",2);owner_checks(a,q,"resumed",8,True)
    observations(a,q,"normal",0,8,0);observations(a,q,"crash",0,2,0);observations(a,q,"resumed",2,8,1)
    a.check("semantic-controller-public-equality",q["normal"]["controller"],q["resumed"]["controller"])
    a.check("owner-physical-projection",projected_accounting(q["normal"]["owner"]),projected_accounting(q["resumed"]["owner"]))
    a.check("committed-crash-event-prefix",q["resumed"]["owner"]["events"][:24],q["crash"]["owner"]["events"])
    restored=q["resumed"]["restored_frontiers"]
    a.check("restore-event-frontiers",q["resumed"]["owner"]["events"][24]["payload"]["frontiers"],restored)
    for row,old in zip(restored,q["crash"]["owner"]["processes"]):
        a.check("restore-exact-fence:"+row["process_id"],row,{k:1 if k=="epoch" else old[k] for k in row})
    a.check("crash-boundary",[q["crash"][k] for k in ("exit_code","bridge_returned","local_controller_round","local_pending","tensor_snapshot_written")],[76,False,1,True,False])
    a.check("fresh-pids-distinct",len({q["parent_pid"],q["crash"]["pid"],q["resumed"]["pid"]}),3)
    for mode,key,code in (("crash","crash",76),("resume","resumed",0)):
        child=a.load(P/("results/CHILD_"+mode+".json"))
        a.check("child-record:"+mode,child,q["child_runs"][mode])
        a.check("child-exit:"+mode,child["exit_code"],code)
        a.check("child-not-timeout:"+mode,child["timed_out"],False)
        a.check("child-pid:"+mode,child["pid"],q[key]["pid"])
        a.check("parent-pid:"+mode,q[key]["parent_pid"],q["parent_pid"])
    a.check("resume-no-raw",q["resumed"]["raw_attempts"],dict.fromkeys(KINDS,0))
    a.check("resume-no-raw-returns",q["resumed"]["raw_returns"],dict.fromkeys(KINDS,0))
    a.check("resume-deny-raw",q["resumed"]["deny_raw"])
    a.check("resume-raw-absent",sorted(q["resumed"]["raw_files_absent"]),sorted(RAW))
    a.check("raw-call-separation",[q["context_validation_raw_view_reads"],q["source_generation_raw_view_loads"]],[2,6])
    a.check("raw-normal",q["normal"]["raw_attempts"],dict.fromkeys(KINDS,2))
    a.check("raw-crash",q["crash"]["raw_attempts"],dict.fromkeys(KINDS,1))
    for mode,expected in (("normal",consumed(8)),("crash",consumed(2)),("resumed",{k:FULL[k]-consumed(2)[k] for k in AXES})):
        a.check("physical-total:"+mode,meter_total(q[mode]["meter"]),{k:expected[k] for k in AXES[:3]})
    a.check("reference-total",meter_total(q["reference_meter"]),{k:FULL[k] for k in AXES[:3]})
    combined={k:sum(meter_total(m)[k] for m in (q["reference_meter"],q["normal"]["meter"],q["crash"]["meter"],q["resumed"]["meter"])) for k in AXES[:3]}
    a.check("combined-measurements",q["combined_physical_work"],combined)
    a.check("combined-three-paths",combined,{"dense_macs":7518720,"neural_calls":30,"events":1428})
    a.check("logical-output-bytes",[q["normal"]["actual_committed_emission_bytes"],q["resumed"]["actual_suffix_emission_bytes"],q["original_logical_outputs_across_three_paths"]],[52288,36864,156864])
    a.check("remaining-owner-operations",q["resumed"]["owner_operations_after_restore"],13)
    errors=q["normal"]["source_direct_reference_errors"]
    a.check("direct-reference-names",sorted(errors),["image_initial","image_output","video_final","video_initial","video_outputs"])
    for name,error in errors.items(): a.check("direct-reference-zero:"+name,error,0.0)
    a.check("all-rejections-count",[q["rejection_count"],len(q["rejections"])],[20,20])
    a.check("rejection-fixed-order",[r["name"] for r in q["rejections"]],NEGATIVES)
    a.check("rejection-concatenation",q["rejections"],q["normal"]["negatives"]+q["resumed"]["negatives"])
    for r in q["rejections"]:
        name="rejection:"+r["name"]
        for key in ("rejected","unchanged","global_rng_unchanged"): a.check(name+":"+key,r[key])
        a.check(name+":independent-observation-comparison",r["observed_after"],r["observed_before"])
        a.check(name+":recorded-guard",r["error"]["type"] in ("ValueError","BudgetError"))
    before,after=q["resumed"]["storage_before"],q["resumed"]["storage_after_replay"]
    a.check("serialized-outbox-reclamation",before["retained_bytes"]-after["retained_bytes"],18578)
    a.check("reported-outbox-reclamation",q["resumed"]["reclaimed_serialized_outbox_bytes"],18578)
    a.check("snapshot-not-reclaimed",after["snapshot_bytes"],before["snapshot_bytes"])
    a.check("outbox-only-reclaimed",[before["unacknowledged_emission_bytes"],after["unacknowledged_emission_bytes"]],[18578,0])
    a.check("replay-two",len(q["resumed"]["replays"]),2)
    for row,kind in zip(q["resumed"]["replays"],KINDS):
        a.check("replay:"+kind,{k:row[k] for k in ("kind","operation_id","logical_bytes","acknowledged_once","repeat_ack")},
            {"kind":kind,"operation_id":"capture-round-01:"+kind,"logical_bytes":COST[kind+".readout"][3],"acknowledged_once":True,"repeat_ack":False})
    desc=q["normal"]["descriptive_only"]
    a.check("image-adverse-result",desc["image_current_view_mse"],0.033012849243057585)
    a.check("copy-result",desc["source_copy_current_view_mse"],0.0)
    a.check("no-quality-pass",desc["quality_pass_gate"],False)
    a.check("unmeasured-video-semantic",[desc["video_prediction_quality"],desc["semantic_alignment_score"]],[None,None])
    a.check("transport-passed",run["passed"])
    a.check("transport-one-entry",run["scientific_entry_attempts"],1)
    a.check("transport-counts",run["combined_physical_work"],combined)
    a.check("complete-quiescence",run["whole_tree_quiescent_before_artifact_io"])
    a.check("subreaper-quiescence",run["supervision"]["complete_tree_quiescent"])
    a.check("supervision-exit",[run["supervisor_returncode"],run["supervision"]["scientific_exit_code"],run["supervision"]["scientific_timeout"]],[0,0,False])
    return q,run
