"""Consume qualified catalog receipts and booleans, without Fraction or DP."""
from exact_words import need
from rank_checkpoint_probes import parse_unique, bounded_gzip
from bind_old33_inputs import same_pin

CATALOG_KEY="wsp601614-real-saved-policy-catalog319-dag-qualification-20261221-v3"
CASE,N="old33_08_train_07",319
WORLD_SHA="f9f118b5931dd7f1e57854c8b02893d08b9fe9657cd6a95c60bc84fc6b67206f"
R3_SHA="90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff"
DOMAIN="f46329dd97cc4053cdfbac7e6ebc7ac481b15eef034cdd86b990ffdbc7d05be6"
LAWS={"independent":"0ef52591201c1c9a50e16d2ddc3a80ba699d3f2552b52816c793c7ff631875ec",
      "learned":"088c7a5eb73f6153d53d143bf4b79293f5997fe3f14f722a3e087453149218c6"}
ARTIFACTS={"COMMON_TWO_LAW_SAFE_ACTIONS.json":"catalog_common",
 "INPUT_DOMAIN_BINDING.json":"catalog_input_domain","OUTPUT_MANIFEST.json":"catalog_manifest",
 "RESULT.json":"catalog_result","baseline/independent.json":"catalog_baseline_independent",
 "baseline/learned.json":"catalog_baseline_learned",
 "advantages/independent.json":"catalog_advantages_independent",
 "advantages/learned.json":"catalog_advantages_learned"}
GOLD={"reference_r3_ACTIONS.u8":"catalog_reference_actions",
 "reference_r3_independent_VALUES.json.gz":"catalog_reference_values_independent",
 "reference_r3_learned_VALUES.json.gz":"catalog_reference_values_learned"}

def bind_qualified_safe_sets(protocol,blobs,counters):
    pins=protocol["inputs"];obj=lambda r:parse_unique(blobs[r])
    handoff,result=obj("catalog_handoff"),obj("catalog_result")
    entry,process=obj("catalog_entry"),obj("catalog_process")
    manifest,domain=obj("catalog_manifest"),obj("catalog_input_domain")
    common=obj("catalog_common")
    need(handoff["actual_qualification_passed"] is True and
         handoff["scientific_key"]==CATALOG_KEY and handoff["case_id"]==CASE and
         handoff["states"]==N and handoff["root"]==0 and
         handoff["domain_kind"]=="finite_saved_policy_catalog" and
         handoff["domain_digest"]==DOMAIN and handoff["world_sha256"]==WORLD_SHA and
         handoff["law_identities"]==LAWS and handoff["fixed_R3_model_label"]==R3_SHA,
         "actual same-world two-law catalog, not a coordinate-family qualification")
    same_pin(handoff["entry"],pins["catalog_entry"],"catalog entry")
    same_pin(handoff["process"],pins["catalog_process"],"catalog independent parent")
    for path,role in ARTIFACTS.items():
        same_pin(handoff["artifacts"][path],pins[role],"catalog handoff "+path)
    for path,role in GOLD.items():
        same_pin(handoff["original_inputs"][path],pins[role],"original R3 "+path)
    same_pin(handoff["original_inputs"]["old33_08_train_07_WORLD_RAW.json.gz"],
             pins["world_gzip"],"exact original world")
    need(pins["world_gzip"]["sha256"]==WORLD_SHA and
         pins["reference_r3_checkpoint"]["sha256"]==R3_SHA,
         "reference model label joins full gzip and original floor inputs")
    for value in (result,entry,process):
        need(value["scientific_key"]==CATALOG_KEY,"one catalog execution identity")
    need(process["overall_passed"] is True and process["worker_passed"] is True and
         process["child_returncode"]==0 and process["entry_exit_code"]==0 and
         process["child_timeout"] is False and process["unknown_launch_outcome"] is False and
         process["launch_error"] is None and process["Popen_attempts"]==1 and
         process["source_and_input_ending_readback"] is True and
         process["entry_ending_guards_passed"] is True,"actual independent parent completion")
    need(entry["worker_started"] is True and entry["worker_completed"] is True and
         entry["worker_passed"] is True and entry["ending_guards_passed"] is True and
         entry["exit_code"]==0 and entry["error"] is None and
         entry["audit"]["denial_count"]==0 and not entry["audit"]["denials"] and
         entry["profile_before"]==entry["profile_after"],
         "catalog child ending guards; entry is not independent watchdog")
    need(process["protocol_sha256"]==entry["protocol_sha256"]==
         "9111334815c7ff315be2b454d3d36d0c698ce3fa34a9df21c59773d7aa4c85b4",
         "actual catalog V3 protocol")
    need(result["worker_passed"] is True and result["safe_action_export_completed"] is True and
         result["saved_R3_Bellman_equalities_all_verified"] is True and
         result["case_id"]==CASE and result["states"]==N and result["root"]==0 and
         result["domain_digest"]==DOMAIN and result["laws"]==["independent","learned"] and
         result["budget"]["counts"]["baseline_equality_checks"]==638 and
         result["Actor_calls"]==result["native_calls"]==result["optimizer_calls"]==0,
         "completed exact catalog and full baseline qualification")
    mm={r["path"]:r for r in manifest["files"]}
    need(len(mm)==len(manifest["files"]),"unique catalog output namespace")
    for path,role in ARTIFACTS.items():
        if path!="OUTPUT_MANIFEST.json":
            same_pin(mm[path],pins[role],"retained catalog output "+path)
    need(domain["domain"]=={"case_id":CASE,"digest":DOMAIN,
         "kind":"finite_saved_policy_catalog","root":0,"states":N,"world_digest":WORLD_SHA},
         "original complete catalog domain")
    for path,role in GOLD.items():
        same_pin(domain["inputs"][path],pins[role],"catalog original floor "+path)
        same_pin(common["baseline_input_pins"][path],pins[role],"safe-set baseline "+path)
    need(common["all_state_R3_equalities_verified"] is True and
         common["case_id"]==CASE and common["states"]==N and common["root"]==0 and
         common["domain_kind"]=="finite_saved_policy_catalog" and
         common["domain_digest"]==DOMAIN and common["world_sha256"]==WORLD_SHA and
         common["law_identities"]==LAWS and common["necessity_claimed"] is False and
         common["checkpoint_realizability_claimed"] is False,"sufficient action set only")
    world=parse_unique(bounded_gzip(blobs["world_gzip"]))
    need(world["root"]==0 and type(world["states"]) is list and len(world["states"])==N
         and type(world["masks"]) is list and len(world["masks"])==N and
         set(world["raw_laws"])==set(LAWS),"complete same state/mask/law axes")
    masks=[]
    for row in world["masks"]:
        need(type(row) is list and len(row)==6 and
             all(type(v) is bool or (type(v) is int and v in (0,1)) for v in row),
             "six original legal-action bits")
        bits=sum(int(v)<<a for a,v in enumerate(row))
        need(1<=bits<=63,"nonempty legal mask");masks.append(bits)
        counters["catalog_world_mask_rows_bound"]+=1
    baseline_actions=blobs["catalog_reference_actions"]
    need(len(baseline_actions)==N,"complete saved R3 actions")
    safe_by_law={}
    for law in LAWS:
        baseline=obj("catalog_baseline_"+law);advantages=obj("catalog_advantages_"+law)
        need(baseline["all_equal"] is True and baseline["law_identity"]==LAWS[law] and
             advantages["law_identity"]==LAWS[law] and
             len(baseline["rows"])==len(advantages["rows"])==N,"full prior equality/sign records")
        flags=[]
        for s,(proof,row) in enumerate(zip(baseline["rows"],advantages["rows"])):
            need(proof["state"]==row["state"]==s and proof["action"]==baseline_actions[s]
                 and proof["equal"] is True and proof["residual_exact"]=="0"
                 and proof["saved_exact"]==proof["backup_exact"],
                 "stored equality identity, not new Bellman substitution")
            legal=[a for a in range(6) if (masks[s]>>a)&1]
            need([v["action"] for v in row["actions"]]==legal,"all legal advantage records")
            state_flags={}
            for value in row["actions"]:
                a=value["action"]
                need(type(value["safe"]) is bool and
                     value["reference_action"]==(a==baseline_actions[s]),
                     "qualified saved sign boolean and action identity")
                state_flags[a]=value["safe"]
                counters["catalog_saved_safe_booleans_bound"]+=1
            flags.append(state_flags)
            counters["catalog_stored_equality_receipt_rows_bound"]+=1
        safe_by_law[law]=flags
    need(type(common["rows"]) is list and len(common["rows"])==N,"319 common rows")
    safe_sets=[]
    for s,row in enumerate(common["rows"]):
        need(row["state"]==s and row["reference_action"]==baseline_actions[s],
             "common state and original R3 action")
        wanted=[a for a in range(6) if ((masks[s]>>a)&1) and
                safe_by_law["independent"][s][a] and safe_by_law["learned"][s][a]]
        need(type(row["safe_actions"]) is list and row["safe_actions"]==wanted and
             wanted and baseline_actions[s] in wanted,
             "qualified two-law sign intersection and R3 fallback")
        safe_sets.append(tuple(wanted))
        counters["catalog_common_state_sets_bound"]+=1
        counters["catalog_common_members_bound"]+=len(wanted)
    return safe_sets,masks,{"scientific_key":CATALOG_KEY,"domain_digest":DOMAIN,
        "case":CASE,"states":N,"laws":LAWS,"baseline_model_sha256":R3_SHA,
        "catalog_common":pins["catalog_common"],"actual_catalog_parent":pins["catalog_process"],
        "actual_catalog_entry":pins["catalog_entry"],
        "upstream_worker_cost_original":result["budget"],
        "upstream_parent_user_seconds":process["waited_child_rusage_user_seconds"],
        "upstream_parent_system_seconds":process["waited_child_rusage_system_seconds"],
        "new_Fraction_parses_or_arithmetic":0,"new_backup_normalization_BFS_or_DP":0,
        "stored_equality_receipts_read_not_recomputed":638,
        "Q_family_or_native_profile_inherited":False,"reference_floor_replaced_with_e6_values":False}
