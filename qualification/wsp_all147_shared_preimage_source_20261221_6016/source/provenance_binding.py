"""Pinned saved-data provenance only; no model, BFS, parameter search or DP."""
import copy
import hashlib
from io_support import need,parse_unique,bounded_gzip,typed_canonical as canonical,checked_file

KEY="wsp601614-old33-q56-exact-rounding-preimages-20261221-v1"
PRODUCER_KEY="wsp601614-support1-actual-value-fixed177-20261220-v1"
CASE="old33_08_train_07"
PREFIX="cases/008_old33_08_train_07/"
REQUIRED_ROLES=(
 'case_manifest',
 'world_gzip',
 'checkpoint',
 'q147_f32',
 'q147_lift',
 'family_base_q147_f32',
 'family_base_checkpoint',
 'family_results',
 'family_actual_result',
 'family_candidate_binding',
 'family_original46686',
 'H48',
 'forward50',
 'actions',
 'H48_identity',
 'case_summary',
 'producer_result',
 'producer_entry',
 'producer_manifest',
 'producer_process',
 'producer_protocol',
 'producer_runtime_qualification',
 'reference_r3_checkpoint',
 'native_elf',
 'native_profile',
 'native_qualification',
 'native_launch',
 'native_source',
 'native_abi',
 'original_actor_source',
 'original_capture_source',
 'original_value_core',
 'original_producer_binding',
 'original_actor_core',
 'original_rank_codec',
 'catalog_handoff',
 'catalog_result',
 'catalog_entry',
 'catalog_process',
 'catalog_manifest',
 'catalog_input_domain',
 'catalog_common',
 'catalog_baseline_independent',
 'catalog_baseline_learned',
 'catalog_advantages_independent',
 'catalog_advantages_learned',
 'catalog_reference_actions',
 'catalog_reference_values_independent',
 'catalog_reference_values_learned',
)
MEMBERS={"H48":"candidate_H48.f64le","forward50":"candidate_FORWARD.f64le",
         "actions":"candidate_ACTIONS.u8","H48_identity":"H48_IDENTITY.json",
         "case_summary":"CASE_SUMMARY.json"}

def same_pin(observed,expected,label):
    need(type(observed) is dict and observed.get("bytes")==expected["bytes"]
         and observed.get("sha256")==expected["sha256"],"original pin identity "+label)

def bind_producer_and_family(protocol,counters):
    need(protocol["scientific_key"]==KEY and protocol["case_id"]==CASE
         and protocol["ordinal"]==8 and protocol["world_states"]==319 and protocol["root_state"]==0,
         "one preselected original case")
    need(set(protocol["original49_roles"])==set(REQUIRED_ROLES) and
         set(REQUIRED_ROLES)<=set(protocol["inputs"]),"complete explicit original49 role namespace")
    blobs={}
    for role in REQUIRED_ROLES:
        pin=protocol["inputs"][role]
        need(type(pin["bytes"]) is int and 0<pin["bytes"]<=4194304,"bounded original input")
        blobs[role]=checked_file(pin)
        counters["data_files_pinned"]+=1
        counters["data_bytes_pinned"]+=len(blobs[role])
    pins=protocol["inputs"]
    obj=lambda role:parse_unique(blobs[role])
    manifest=obj("producer_manifest")
    need(type(manifest.get("files")) is list,"complete original scientific output manifest")
    mm={row["path"]:row for row in manifest["files"]}
    need(len(mm)==len(manifest["files"]),"unique full original scientific namespace")
    parent=obj("producer_process")
    entry=obj("producer_entry")
    result=obj("producer_result")
    for original,label in ((parent,"independent parent"),(entry,"entry"),(result,"science result")):
        need(original.get("scientific_key")==PRODUCER_KEY and original.get("scientific_completed") is True,
             "original completed producer "+label)
    need(parent.get("success") is True and parent.get("collection_complete") is True
         and parent.get("full_scientific_manifest_verified") is True
         and parent.get("child_exit_code")==0 and parent.get("child_launch_attempts")==1
         and parent.get("timeout") is False and not parent.get("errors"),"original actual parent terminal")
    need(parent.get("child_wait4",{}).get("pid")==parent.get("child_pid")
         and parent["child_wait4"]["raw_status"]==0,"actual independent wait4 terminal")
    need(entry.get("entry_exit_code")==0 and entry.get("finalization_complete") is True
         and entry.get("error") is None and not entry.get("runtime_denials_observed"),
         "original entry terminal; not an independent watchdog")
    need(result.get("finalization_complete") is True and not result.get("errors")
         and not result.get("denied_events") and not result.get("partial_streams"),"original complete result")
    need(result.get("same_call_H48_observed_without_extra_body") is True
         and result.get("all_cases_already_exposed") is True and result.get("Fresh6_read") is False,
         "same-call original H provenance and exposed-data scope")
    need(result["counts"]["Actor_completed"]==76984 and result["counts"]["observed_H48_rows"]==76984
         and result["counts"]["DP_completed"]==354,"original completed full177 count identity")
    same_pin(parent["scientific_result"],pins["producer_result"],"producer RESULT")
    same_pin(parent["scientific_manifest"],pins["producer_manifest"],"producer manifest")
    same_pin(parent["entry_result"],pins["producer_entry"],"producer ENTRY")
    need(parent["output_archive"]["bytes"]==32723568 and
         parent["output_archive"]["sha256"]=="9e88158d8df3ad057a1ebaccff02de5b23053913a139187c275e623b78a3adfe",
         "same sole original archive identity")
    pm={row["relative_path"]:row for row in parent["retained_outputs"]}
    need(len(pm)==len(parent["retained_outputs"]),"unique original parent retained namespace")
    for role,member in MEMBERS.items():
        rel=PREFIX+member
        same_pin(mm[rel],pins[role],"manifest "+role)
        same_pin(pm["scientific/"+rel],pins[role],"parent "+role)
        counters["original_manifest_member_bindings"]+=1
    same_pin(mm["RESULT.json"],pins["producer_result"],"scientific result in original manifest")
    same_pin(mm["INPUT_AND_RUNTIME_QUALIFICATION.json"],pins["producer_runtime_qualification"],
             "original completed non-Q and source binding")
    same_pin(pm["scientific/INPUT_AND_RUNTIME_QUALIFICATION.json"],
             pins["producer_runtime_qualification"],"parent retained non-Q binding")
    qobj=obj("producer_runtime_qualification")
    need(qobj["all_nonQ_literal_fields_unchanged"] is True
         and qobj["same_Actor_source_unmodified"] is True
         and qobj["H48_is_current_candidate_actual_body_not_preexisting_old_H"] is True,
         "actual e6 H and unchanged R3 non-Q fields, not relabelled old H")
    producer_protocol=obj("producer_protocol")
    need(producer_protocol["scientific_key"]==PRODUCER_KEY,"original frozen producer protocol")
    same_pin(producer_protocol["candidate_inputs"]["checkpoint"],pins["checkpoint"],"producer candidate")
    cases=obj("case_manifest")
    need(cases.get("schema")=="wsp.fixed177.case-identities.v1" and cases.get("Fresh6_read") is False
         and len(cases["cases"])==177,"original entire fixed case mapping")
    case=cases["cases"][8]
    need(case["case_id"]==CASE and case["states"]==319 and case["root"]==0
         and case["original_exposure"]=="already_exposed"
         and case["public_id"]=="wsp77ebb_fit53_train/iid/7"
         and case["world"]["name"]=="worlds/old33_08_train_07/INPUTS.json.gz","fixed original case record")
    same_pin(case["world"],pins["world_gzip"],"original world")
    identity=obj("H48_identity")
    need(identity["case_id"]==CASE and identity["ordinal"]==8 and identity["states"]==319
         and identity["shape"]==[319,48] and identity["dtype"]=="little-endian binary64"
         and identity["state_order"]=="original raw states list index"
         and identity["same_tanh_return_object"] is True
         and identity["additional_body_or_forward_calls"]==0 and identity["bias_one_appended"] is False,
         "actual same-call H48 identity")
    for field,role in (("H48","H48"),("forward50","forward50"),("actions","actions"),
                       ("candidate","checkpoint"),("world_input","world_gzip")):
        same_pin(identity[field],pins[role],"H identity "+field)
    need(len(blobs["H48"])==319*48*8 and len(blobs["forward50"])==319*50*8
         and len(blobs["actions"])==319,"original aligned complete saved rows")
    need(result["raw_forward_layout"]=={"record_bytes":400,
         "fields":{"q":[0,6],"belief":[6,7],"logit":[7,8],"mass":[8,41],"bank":[41,50]}},
         "original raw50 score layout")
    family_actual=obj("family_actual_result")
    need(family_actual.get("scientific_completed") is True and family_actual.get("exit_code")==0
         and family_actual.get("exact_original46686_passed") is True
         and family_actual.get("original_contract_and_parameter_domain_passed") is True
         and family_actual.get("actual_changed_Q_storage_coordinates")==[56]
         and not family_actual.get("Python_denial_attempts")
         and not family_actual.get("extra_science_denial_attempts"),"original selected-family completed terminal")
    same_pin(family_actual["candidate"],pins["checkpoint"],"family actual candidate")
    same_pin(family_actual["fixed_baseline_model"],pins["family_base_checkpoint"],"actual563a geometric baseline")
    retained={row["path"]:row for row in family_actual["retained_outputs"]}
    need(len(retained)==len(family_actual["retained_outputs"]),"unique upstream family actual namespace")
    for role,name in (("family_results","ALL_147_F32_FAMILY_RESULTS.json"),
                      ("family_original46686","EXACT_ORIGINAL46686_RESULT.json"),
                      ("family_candidate_binding","CANDIDATE_BINDING.json"),
                      ("q147_f32","CANDIDATE_Q147.f32le"),
                      ("q147_lift","CANDIDATE_Q147_EXACT_LIFT.f64le")):
        same_pin(retained[name],pins[role],"family actual retained "+role)
    original_gate=obj("family_original46686")
    need(original_gate.get("passed") is True and original_gate.get("original_parent_R4_pass") is True
         and original_gate.get("old_failed_indices")==[] and original_gate.get("new_failed_indices")==[]
         and original_gate.get("all_original_constraint_checks_including_radius")==46686,
         "already completed original46686 gate; no arithmetic replay")
    family=obj("family_results")
    need(len(family["families"])==147 and family["support_at_most"]==1
         and family["complete_original_F32_family_union_analyzed"] is True,"original complete family report")
    selected=family["families"][56];interval=selected["complete_F32_interval"]
    need(selected["coordinate"]==56 and selected["empty"] is False and interval["empty"] is False
         and interval["lower_word"]=="bbddf92c" and interval["upper_word"]=="bbdde83a"
         and interval["lower_rank"]==1134692051 and interval["upper_rank"]==1134696389,
         "the preexisting 4339-word family, without scanning new points")
    binding=obj("family_candidate_binding")
    need(binding["actual_changed_Q_storage_coordinates"]==[56] and binding["selected_coordinate"]==56
         and binding["selected_word"]=="bbddf92c" and binding["all_non_Q_fields_unchanged"] is True,
         "original e6 versus family baseline distinction")
    same_pin(binding["candidate"],pins["checkpoint"],"upstream candidate")
    same_pin(binding["fixed_baseline_Q147"],pins["family_base_q147_f32"],"original family baseline Q")
    same_pin(binding["stored_Q147"],pins["q147_f32"],"sole stored candidate Q")
    need(len(blobs["q147_f32"])==len(blobs["family_base_q147_f32"])==147*4
         and len(blobs["q147_lift"])==147*8,"complete original stored head bindings")
    changed=[j for j in range(147) if blobs["q147_f32"][4*j:4*j+4] != blobs["family_base_q147_f32"][4*j:4*j+4]]
    need(changed==[56] and blobs["q147_f32"][224:228]==bytes.fromhex("2cf9ddbb"),
         "current e6 differs only at coordinate56 from the actual family base")
    counters["original_F32_storage_word_comparisons"]+=147
    native=obj("native_profile");qualification=obj("native_qualification");launch=obj("native_launch")
    need(native["kernel_sha256"]==pins["native_elf"]["sha256"]
         and native["source_sha256"]==pins["native_source"]["sha256"]
         and native["head_export"]=="hia_saved_head_f64_seq48_v1","retained exact native profile")
    need(qualification["passed"] is True and qualification["kernel_sha256"]==pins["native_elf"]["sha256"]
         and qualification["head_cases"]==13 and qualification["patch_cases"]==14
         and qualification["counters"]["target_calls_returned"]==27,"original27 functional qualification only")
    need(launch.get("passed") is True and launch.get("child_returncode")==0
         and launch.get("raw_wait_status")==0 and launch.get("unique_fork_started")==1
         and launch.get("failure") is None and launch.get("stop_reason") is None
         and launch.get("immutable_inputs_verified_after_terminal") is True
         and launch.get("protocol_sha256")==native["execution_protocol_sha256"],
         "original native qualification parent terminal and actual profile binding")
    same_pin(launch["worker_result"],pins["native_qualification"],"original native worker retained result")
    return blobs,case,{"source_original_archive":parent["output_archive"],"producer_key":PRODUCER_KEY,
                      "original_manifest_members_bound":len(MEMBERS),"case_id":CASE,
                      "upstream_family_coordinate":56,"upstream_family_F32_words":4339,
                      "prior_native_functional_calls_reexecuted":0,
                      "original_scientific_runs_reexecuted":0,
                      "all_inputs_pinned":True}

def bind_family_reference_model(base,baseline_gzip,counters):
    baseline=parse_unique(bounded_gzip(baseline_gzip),preserve_all_number_lexemes=True)
    restored=copy.deepcopy(base["model_lexemes"])
    restored["network"]["w2"][1][7]=baseline["network"]["w2"][1][7]
    need(canonical(restored)==canonical(baseline),
         "all parsed fields and original number lexemes except coordinate56 equal the original563a family baseline")
    counters["family_reference_noncoordinate_canonical_bindings"]+=1
    return {"family_geometric_baseline_sha256":hashlib.sha256(baseline_gzip).hexdigest(),
            "current_reference_checkpoint_sha256":base["gzip_sha256"],
            "all_noncoordinate_typed_fields_and_number_lexemes_equal":True,
            "complete_raw_JSON_spelling_unchanged_claimed":False,"new_model_or_point_evaluation":False}


def bind_R3_hidden_fields(base,R3_gzip,counters):
    reference=parse_unique(bounded_gzip(R3_gzip),preserve_all_number_lexemes=True)
    restored=copy.deepcopy(base["model_lexemes"])
    restored["network"]["w2"][:3]=copy.deepcopy(reference["network"]["w2"][:3])
    restored["network"]["b2"][:3]=copy.deepcopy(reference["network"]["b2"][:3])
    need(canonical(restored)==canonical(reference),
         "complete parsed R3 nonQ fields and original number lexemes equal; only Q147 may differ")
    counters["R3_nonQ_complete_canonical_bindings"]+=1
    return {"R3_checkpoint_sha256":hashlib.sha256(R3_gzip).hexdigest(),
            "e6_checkpoint_sha256":base["gzip_sha256"],
            "all_nonQ_typed_fields_and_number_lexemes_equal":True,
            "complete_raw_JSON_spelling_unchanged_claimed":False,"new_R3_body_or_value_calls":0}
