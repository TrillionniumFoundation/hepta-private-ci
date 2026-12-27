"""Qualified grouped storage; appends are not durable receipts or science success."""
import math
from pathlib import Path
import time
from fresh_io import parse,stable
from range_stage_common import need,identity,path_root
from n4_return_pack import PURE_PROFILE,MAX_META,admit_group_checkpoint

GENERATION_OPERATIONS=(
    "fresh_admit_observed","residual_missing","residual_input_forward",
    "residual_q_initial","residual_state_words","residual_root_heads",
    "fresh_visible_geometry","fresh_fixed_decision","fresh_actual_compose",
    "fresh_path_tariff","fresh_video_block","fresh_video_complete","fresh_hard_video_check")
SCORING_OPERATIONS=("fresh_actual_target_decode","fresh_actual_joint_quality",
                    "fresh_external_exp","fresh_analytic_H_decision")

def admit_shared_storage(source,entry,encoder_proof,reader,output):
    """Reuse the actual qualification already admitted through the complete encoder."""
    contract=parse(source["GROUP_STORAGE_CONTRACT.json"])
    inherited=parse(source["ENCODER_RECOVERY_CONTRACT.json"])
    need(contract.get("schema")=="natural400.generation-group-storage.v3"
         and contract.get("pure_profile")==PURE_PROFILE
         and contract["shared_modules"]==inherited["shared_storage_modules"],
         "Same five qualified modules and explicit new research profile")
    for name,pin in contract["shared_modules"].items():
        need(identity(source[name])==pin==entry["source_members"][name],
             "Actual generation and successful encoder use the identical qualified storage")
    root=path_root(entry["root"])
    shared=parse(reader.read(root,"source/SHARED_STORAGE_CONTRACT.json",
        entry["source_members"]["SHARED_STORAGE_CONTRACT.json"],"generation_storage_upstream_contract.json"))
    prior=contract["actual_qualification"]
    normal=encoder_proof["actual_storage_qualification_normal"]
    need(shared["qualification_source_manifest_sha256"]==prior["source_manifest_sha256"]
         and shared["qualification_executor_manifest_sha256"]==prior["executor_manifest_sha256"]
         and shared["shared_modules"]==contract["shared_modules"]
         and shared["case_names"]==inherited["storage_case_names"]
         and normal["job_id"]==prior["normal_job_id"]
         and normal["status"]==prior["normal_status"] and normal["logs"]==prior["normal_logs"]
         and normal["exit_code"]==0 and normal["complete"] is True and normal["durable"] is True,
         "Actual successful pure10 V2 identity, including the fully checked normal streams")
    report={"schema":"natural400.generation-storage-admission.v3","passed":True,
        "pure_profile":PURE_PROFILE,"shared_modules":contract["shared_modules"],
        "actual_qualification":prior,"normal":normal,
        "complete_qualification_admitted_via_successful_encoder":True,
        "new_qualification_executions":0,
        "scope":"Fixed pure/read-only callbacks only; this is not a purity proof for arbitrary callbacks."}
    output.json("GROUP_STORAGE_ADMISSION.json",report)
    return report

def capture_names_after_close(store):
    need(store.close_attempted is True and store.close_error is None
         and store.close_report is not None and store.writer.closed is True,
         "One completed group close before any successful readback")
    rows=store.capture_status
    need(set(rows)==store.names and len(rows)==store.captures_recorded==store.captures_retained,
         "Every attempted capture belongs to the complete acknowledged store")
    need(all(row["recorded"] is True and row["durable"] is True for row in rows.values()),
         "No pending capture is promoted by its append return")
    return tuple(sorted(rows,key=lambda name:rows[name]["frame_sequence"]))

def close_control(root,close_return,captures,events):
    """Metadata check only; the qualified reader subsequently checks every data byte."""
    root=Path(root)
    raw=stable(root/"GROUP_CLOSE.json",MAX_META);marker=parse(raw)
    need(marker==close_return and marker.get("schema")=="hepta.pure-group-close.v4",
         "Original returned close equals the actually published close file")
    admit_group_checkpoint(marker)
    need(marker["captures_recorded"]==marker["captures_durable"]==captures
         and marker["events_recorded"]==marker["events_durable"]==events
         and marker["frontier"]["durable_frames"]==captures+events
         and marker["failed_frames_recorded"]==marker["failed_frames_durable"]==0
         and marker["pending_capture_names"]==[],"Exact complete phase and no failed/pending tail")
    return {"name":"GROUP_CLOSE.json",**identity(raw),"schema":marker["schema"]},marker

def read_closed(root,names,selected_names,phase,meter_record,close_return,
                expected_captures,expected_calls,output):
    """Expand every actual complete graph once; retain only selected live comparisons.

    The source-bound successful Store provides all names. The qualified reader
    checks the entire file/ACK and admits exactly that many distinct captures;
    inclusion plus equal cardinality establishes exhaustive capture coverage.
    No saved class is instantiated and no model/codec is replayed.
    """
    from n4_return_reader import read_captures,read_events
    need(phase in ("generation","scoring") and type(names) is tuple
         and len(names)==len(set(names))==expected_captures
         and type(selected_names) is tuple and len(set(selected_names))==len(selected_names)
         and set(selected_names)<=set(names),"Complete explicit actual capture inventory")
    checkpoint,close=close_control(root,close_return,expected_captures,2)
    saved={};rows=[];requests={};returns={};event_rows=None;passed=False;error=None
    wall,cpu=time.monotonic(),time.process_time()
    try:
        for name,got in read_captures(root,names):
            manifest=got["manifest"]
            # Record the reader's observed descriptor before its semantic tests.
            rows.append({"name":name,"capture_sequence":manifest["capture_sequence"],
                "frame_sequence":manifest["frame_sequence"],"frame":manifest["frame"],
                "array_content_count":len(got["array_bytes"]),
                "immutable_bytes_content_count":len(got["byte_values"]),
                "array_bytes_expanded":sum(len(x) for x in got["array_bytes"].values()),
                "immutable_bytes_expanded":sum(len(x) for x in got["byte_values"].values())})
            need(manifest["name"]==name and manifest["status"]=="complete"
                 and manifest["durability_checkpoint"]==checkpoint,
                 "Each complete typed graph belongs to this exact final acknowledged file")
            meta=manifest["computation_returned"]
            if name.startswith("call_"):
                need(type(meta) is dict and type(meta.get("id")) is int
                     and meta.get("phase")==phase and meta.get("case")=="fixed_complete_cohort",
                     "Actual request/return call metadata")
                call_id=meta["id"];prefix="call_%06d_"%call_id
                if name==prefix+"request":
                    need(meta.get("role")=="before_actual_call" and meta.get("call_intent") is True
                         and meta.get("request")==name and meta.get("counter_snapshot_precedes_attempt") is True
                         and meta.get("durable_before_call_required") is False
                         and meta.get("pure_profile")==PURE_PROFILE and call_id not in requests,
                         "Merged request/intent is declared appended, not per-call durable")
                    requests[call_id]={"operation":meta["operation"],"name":name}
                elif name==prefix+"return":
                    need(meta.get("role")=="actual_return_before_any_assert" and call_id not in returns
                         and type(meta.get("elapsed_seconds")) in (int,float)
                         and math.isfinite(meta["elapsed_seconds"]) and meta["elapsed_seconds"]>=0,
                         "Complete actual callback return before caller assertions")
                    returns[call_id]={"operation":meta["operation"],"name":name,
                        "frame_sequence":manifest["frame_sequence"],"elapsed_seconds":meta["elapsed_seconds"]}
                else:raise ValueError("Unknown request/return record name")
            if name in selected_names:saved[name]=got
            output.check()
        need([r["capture_sequence"] for r in rows]==list(range(1,expected_captures+1))
             and len({r["frame_sequence"] for r in rows})==expected_captures
             and set(saved)==set(selected_names),"All original typed captures expanded in original order")
        event_rows=list(read_events(root))
        need(len(event_rows)==2 and [e["tag"] for e in event_rows]
             ==["final_actual_counts","complete_return_index"]
             and event_rows[0]["data"]==meter_record,"Exact final ledger before the two close events")
        final=event_rows[1]["data"];ids=sorted(returns)
        need(len(ids)==expected_calls and set(requests)==set(returns)
             and all(requests[i]["operation"]==returns[i]["operation"] for i in ids)
             and final["actual_returned_ids"]==final["recorded_ids"]==final["durable_ids"]==ids
             and set(final["calls"])=={str(i) for i in ids}
             and final["captures_attempted"]==final["captures_recorded"]
                 ==final["captures_durable"]==expected_captures,
             "Every actual request has one complete returned, recorded and durable result")
        for call_id,row in returns.items():
            item=final["calls"][str(call_id)]
            need(item["capture"]==row["name"] and item["operation"]==row["operation"]
                 and item["phase"]==phase and item["case"]=="fixed_complete_cohort"
                 and item["recorded"] is True and item["durable"] is True
                 and item["frame_sequence"]==row["frame_sequence"],
                 "Final call index refers to its actual original typed return")
        need(final["counts"]["calls"]==meter_record["calls"]
             and final["counts"]["recorded_by_role"]==meter_record["recorded_by_role"]
             and final["counts"]["retained_by_role"]==meter_record["retained_by_role"]
             and final["counts"]["pending_return_ids"]==[]
             and final["counts"]["actual_returned_without_complete_capture_ids"]==[],
             "Pre-close final events cannot change the actual return ledger")
        passed=True
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        report={"schema":"natural400.generation-group-full-typed-readback.v3",
            "phase":phase,"passed":passed,"error":error,"checkpoint":checkpoint,
            "capture_count":len(rows),"expected_capture_count":expected_captures,
            "captures":rows,"all_complete_typed_captures_read":passed,
            "event_count":None if event_rows is None else len(event_rows),
            "actual_call_count":len(returns),"expected_call_count":expected_calls,
            "request_count":len(requests),"actual_returned_recorded_durable_agree":passed,
            "wrapper_callback_elapsed_seconds_sum":sum(r["elapsed_seconds"] for r in returns.values()),
            "wrapper_elapsed_scope":"Only callback intervals; nested intervals would overlap. Not storage wall time.",
            "wall_seconds_before_report_write":time.monotonic()-wall,
            "process_cpu_seconds_before_report_write":time.process_time()-cpu,
            "raw_words_recomputed":False,"model_or_codec_replayed":False,
            "failure_prefix_scope":"Already durable original frames remain intact; abrupt loss of this readback does not prove completion."}
        output.json(phase.upper()+"_TYPED_READBACK.json",report)
    return saved,report

def storage_accounting(stores):
    rows={}
    for phase,store in stores.items():
        rows[phase]={"timing":store.timing_report(),"close_attempted":store.close_attempted,
            "close_report":store.close_report,
            "close_error":None if store.close_error is None else {
                "type":type(store.close_error).__name__,"message":str(store.close_error)},
            "capture_names_recorded":len(store.capture_status),
            "scope":"Recorded complete frames may be pending until actual group ACK; failures are not retried."}
    return rows
