"""Check the saved cross-producer identities; never invoke a decoder or model.

Full typed expansion and ZIP member CRC were performed by the accepted producer.
This consumer checks their retained proof, both whole ZIP hashes, actual controls,
ACK frontiers, and the exact 64 F32/64 observed files that it consumes.
"""
from range_stage_common import need, SHA, identity

ROLES=("processor","model_forward","pooling")
NEW_COUNTS={"processor":34,"model_forward":34,"pooling":35}

def durable_close(loaded,members,files):
    close=loaded["returns/GROUP_CLOSE.json"]
    need(close.get("schema")=="hepta.pure-group-close.v4"
         and close.get("pure_profile")=="pure_research_group_commit_v4"
         and close.get("status")=="ACKNOWLEDGED_COMPLETE" and close.get("storage_failed") is False
         and close.get("error") is None and close.get("pending_content_records")==0
         and close.get("pending_array_cache_entries")==0 and close.get("pending_capture_names")==[]
         and close.get("captures_recorded")==close.get("captures_durable")==250
         and close.get("events_recorded")==close.get("events_durable")==105
         and close.get("failed_frames_recorded")==close.get("failed_frames_durable")==0,
         "The complete new return file is acknowledged, with no pending/failed tail")
    f=close["file"];front=close["frontier"];groups=close["groups"]
    need(f=={"name":"RETURNS.frames",**members["returns/RETURNS.frames"]}
         and front.get("schema")=="hepta.pure-group-frontier.v4"
         and front.get("durable_frames")==front.get("completed_frames")==355
         and front.get("durable_bytes")==front.get("append_bytes")==f["bytes"]
         and front.get("pending_complete_frames")==[] and front.get("open_frame") is None
         and front.get("poisoned") is False and front.get("closed") is True
         and type(groups) is list and front.get("groups_acknowledged")==len(groups),
         "Complete ACK frontier and actual file identity")
    offset,next_frame=8,1
    for number,g in enumerate(groups,1):
        need(all(type(g.get(k)) is int for k in ("group_sequence","offset","bytes","first_frame","last_frame","frame_count"))
             and g["group_sequence"]==number and g["offset"]==offset and g["first_frame"]==next_frame
             and 1<=g["frame_count"]<=32 and g["last_frame"]==next_frame+g["frame_count"]-1
             and 0<g["bytes"]<64*1024**2 and type(g.get("oversized_singleton")) is bool
             and g["oversized_singleton"]==(g["bytes"]>8*1024**2)
             and (g["bytes"]<=8*1024**2 or g["frame_count"]==1)
             and type(g.get("sha256")) is str and SHA.fullmatch(g["sha256"]),
             "Contiguous bounded complete acknowledged groups")
        offset+=g["bytes"];next_frame=g["last_frame"]+1
    need(offset==f["bytes"] and next_frame==356,"Every completed frame is covered by the ACK")
    actual=loaded["ACTUAL_STORAGE_PREFIX.json"]
    need(loaded["GROUP_CLOSE_RETURN.original.json"]==close==actual.get("close_report")
         and actual.get("close_error") is None and actual.get("frontier")==front
         and actual.get("captures_recorded")==actual.get("captures_durable")==250
         and actual.get("events_recorded")==actual.get("events_durable")==105,
         "Returned close and finally-recorded durable counts agree")
    checkpoint={"name":"GROUP_CLOSE.json",**files["returns/GROUP_CLOSE.json"],
                "schema":"hepta.pure-group-close.v4"}
    return checkpoint

def check_returns(loaded,prior,members,files,normal_job):
    fixed=prior["fixed"];proof=loaded["SAVED_RETURN_READBACK.json"]
    answer=loaded["ENCODER_RETURN.original.json"];embedding=loaded["EMBEDDING_MANIFEST.json"]
    need(loaded["RESULT.json"]["result"]==answer
         and answer.get("schema")=="natural400.encoder-prefix-recovery.result-body.v1"
         and answer.get("complete_rows")==16 and answer.get("raw_and_unit_pairs")==64
         and answer.get("new_processor_calls")==34 and answer.get("new_model_forward_calls")==34
         and answer.get("new_pooling_calls")==35 and answer.get("new_foundation_forwards")==34
         and answer.get("combined_actual_foundation_forwards")==64
         and answer.get("cross_producer_named_returns")==257
         and answer.get("whole_dataset_hook_counts_fully_observed") is False
         and answer.get("target_reads")==0 and answer.get("original_job_status")=="FAILED"
         and answer["embedding_manifest"]=={"name":"EMBEDDING_MANIFEST.json",**files["EMBEDDING_MANIFEST.json"]},
         "Exact new operations and complete returned recovered manifest")
    complete=answer["full_return"]
    need(complete==embedding["full_forward_result"]
         and complete.get("schema")=="natural400.encoder-prefix-recovery.complete-return.v1"
         and complete.get("original_status")=="FAILED" and complete.get("original_normal_job")==fixed["normal_job"]
         and complete.get("original_archive")==fixed["archive"] and complete.get("original_frames")==fixed["frames"]
         and complete.get("old_actual_stage_counts")==fixed["expected_counts"]
         and complete.get("new_actual_stage_counts")==NEW_COUNTS
         and complete.get("combined_actual_stage_counts")=={r:64 for r in ROLES}
         and complete.get("old_pairs_copied_exactly")==29 and complete.get("new_pairs")==35
         and complete.get("new_pooling_from_one_saved_forward")==1
         and complete.get("new_foundation_forwards")==34 and complete.get("combined_foundation_forwards")==64
         and complete.get("target_reads")==0 and complete.get("model_parameters_trained") is False
         and complete.get("old_failure_relabelled") is False,"Cross-producer actual stage totals")
    towers=complete["tower_evidence"]
    need(towers.get("old_directly_saved_hook_counts")=={"vision":14,"audio":7,"language":29}
         and towers.get("old_thirtieth_hook_delta") is None
         and towers.get("new_actual_hook_counts")=={"vision":17,"audio":9,"language":34}
         and towers.get("whole_dataset_hook_counts_fully_observed") is False,
         "The thirtieth old forward has no manufactured hook evidence")
    checkpoint=durable_close(loaded,members,files)
    need(proof.get("schema")=="natural400.encoder-prefix-recovery.saved-readback.v1"
         and proof.get("passed") is True and proof.get("cross_producer_named_return_count")==257
         and proof.get("complete_raw_and_unit_pairs")==64 and proof.get("actual_new_stage_counts")==NEW_COUNTS
         and proof.get("original_job_status")=="FAILED" and proof.get("new_foundation_forward_calls")==34
         and proof.get("combined_actual_foundation_forward_calls")==64
         and proof.get("old_forward_hook_gap")==1 and proof.get("complete_dataset_hook_counts_fully_observed") is False
         and proof.get("new_group_checkpoint")==checkpoint
         and proof.get("new_complete_capture_count")==250 and proof.get("new_complete_event_count")==105
         and proof.get("new_complete_frame_count")==355
         and proof.get("model_replays_by_reader")==proof.get("target_reads")==0,
         "Actual 257-return readback with the exact complete ACK file")
    accepted=loaded["PRIOR_PREFIX_ACCEPTANCE.json"]
    need(accepted.get("original_status")=="FAILED" and accepted.get("frame_count")==303
         and accepted.get("captures_expanded")==212 and accepted.get("complete_stage_counts")==fixed["expected_counts"]
         and accepted.get("old_f32_pairs")==29 and accepted.get("pending_pooling_model_call_id")==89
         and accepted.get("hidden")==fixed["pending"]["hidden"]
         and accepted.get("attention_mask")==fixed["pending"]["mask"]
         and accepted.get("normal")==prior["report"]["normal"]
         and accepted.get("readback_normal")=={k:v for k,v in prior["report"]["readback_normal"].items()
                                              if k not in ("complete","durable")}
         and accepted.get("new_numerical_operations")==0
         and accepted.get("old_thirtieth_hook_delta") is None
         and accepted.get("original_success_relabelled") is False,
         "Old numerical prefix expanded without new calls or success relabelling")
    old=proof["old_named_returns"];new=proof["new_named_returns"]
    old_names={"encoder_return_%06d_%s"%(n,ROLES[(n-1)%3]) for n in range(1,90)}
    old_names|={"encoder_f32_return_%03d"%n for n in range(29)}
    new_names=["encoder_return_%06d_%s"%(n,ROLES[(n-1)%3]) for n in range(90,193)]
    new_names += ["encoder_f32_return_%03d"%n for n in range(29,64)]+["encoder_final_assets_and_counts"]
    need(type(old) is list and len(old)==118 and {r["name"] for r in old}==old_names
         and old==accepted["named_completed_returns"] and type(new) is list
         and len(new)==139 and [r["name"] for r in new]==new_names,
         "All and only 118 old plus 139 new named returns")
    inventory=prior["audit_values"]["COMPLETE_CAPTURE_MANIFESTS.json"]["captures"]
    for row in old:
        capture=inventory[row["name"]]
        need(row.get("producer")=="original_failed_v3" and row.get("normal_job")==fixed["normal_job"]
             and row["capture_sequence"]==capture["capture_sequence"] and row["frame"]==capture["frame"],
             "Every old named return is bound to the independent original inventory")
    need(len({r["capture_sequence"] for r in new})==139,"Distinct new complete return captures")
    for row in new:
        need(row.get("producer")=="new_prefix_recovery_v1" and row.get("group_checkpoint")==checkpoint,
             "Every new named return carries the same actual final ACK")
    ledger=complete["suffix"]["new_calls"]
    need(ledger.get("open_call") is None and ledger.get("logging_errors")==[]
         and set(ledger["completed_returns"])=={str(n) for n in range(90,193)}
         and ledger.get("counts")=={role:{k:n for k in ("attempted","returned","recorded","durable")}
                                     for role,n in NEW_COUNTS.items()}
         and ledger.get("logical_last_id")==192 and ledger.get("local_requested_calls")==103
         and ledger.get("requested_not_attempted_calls")==ledger.get("attempted_without_return")==0
         and ledger.get("old_completed_calls_added_to_local_counters") is False
         and complete["suffix"]["new_tower_hooks"]==towers["new_actual_hook_counts"]
         and complete["suffix"].get("new_model_parameters_trained") is False,
         "No unmatched new model-stage return")
    byname={r["name"]:r for r in new}
    for n in range(90,193):
        row=ledger["completed_returns"][str(n)];name="encoder_return_%06d_%s"%(n,ROLES[(n-1)%3])
        need(row.get("logical_id")==n and row.get("local_id")==n-89
             and row.get("role")==ROLES[(n-1)%3] and row.get("recorded") is True
             and row.get("durable") is True and row.get("capture")==name,
             "Actual new returned/recorded/durable call agreement")
        frame=byname[name]["frame"]
        need({k:row["frame"][k] for k in frame}==frame,"Actual call frame identity")
    auxiliary=proof["new_auxiliary_captures"]
    need(type(auxiliary) is list and len(auxiliary)==8 and {row["name"] for row in auxiliary}=={
        "fresh_encoder_observed_manifest","recovery_actual_prior_and_storage_identity",
        "encoder_admitted_original_assets","encoder_actual_transformer_sources",
        "encoder_processor_loaded","encoder_model_loading_return",
        "recovery_actual_asset_posthash_return","recovery_transformer_source_postread_return"},
        "All auxiliary session/asset/source returns were included in the original full readback")
    pairs=proof["pairs"]
    need(type(pairs) is list and len(pairs)==64 and [r["index"] for r in pairs]==list(range(64)),
         "Complete F32 pair proof")
    for i,row in enumerate(pairs):
        o,m=divmod(i,4);item=embedding["rows"][o]["modalities"][m]
        need(row=={"index":i,"name":item["file"]["name"],
                   **{k:item["file"][k] for k in ("bytes","sha256")},
                   "producer":"original_failed_v3" if i<29 else "new_prefix_recovery_v1"},
             "Pair identities agree with the recovered manifest")
        origin=item["origin"];name="encoder_f32_return_%03d"%i
        need(origin["name"]==name and origin["producer"]==row["producer"]
             and origin["normal_job"]==(fixed["normal_job"] if i<29 else normal_job),
             "Explicit actual producer per pair")
        if i<29:
            need(origin==next(v for v in old if v["name"]==name),"Exact old copied origin")
        else:
            frame=byname[name]["frame"]
            need({k:origin["frame"][k] for k in frame}==frame,"New original saved pair frame")
        if i==29:
            need(item["towers"] is None and origin.get("old_forward_hook_delta") is None
                 and origin.get("old_model_capture")==fixed["pending"]["model_capture"]
                 and origin.get("new_pooling_call_id")==90,"Only the missing pooling is new")
    return {"old_named_returns":118,"new_named_returns":139,"total_named_returns":257,
            "original_status":"FAILED","pairs":64,"new_stage_counts":NEW_COUNTS,
            "complete_dataset_hook_counts_fully_observed":False,"checkpoint":checkpoint,
            "scope":"Retained actual full-readback proof and consumed F32 files; no typed decoder is replayed here."}
