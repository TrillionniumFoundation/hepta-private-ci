"""Bind complete orchestration records to independently checked saved arrays."""
import math
from audit_words import need,same,fields,sha
from audit_parameters import FULL
from audit_originals import identity

PHASES=("input_admission","construct_before","actual_before","joint_update",
        "construct_after","fixed_after_soft_evaluation","actual_after")
FILES=("INPUT_ADMISSION.json","MODEL_CONSTRUCTION.json","AFTER_RESTORE.json",
       "POSTCHECK.json","TIMINGS.json","SUMMARY.json")


def audit_integration(archive,bundle,inputs,parameters):
    names={"integration/"+n for n in FILES}
    need({n for n in bundle.names if n.startswith("integration/")}==names,
         "All six new integration originals")
    input_ids={"embeddings":identity(b"".join(inputs.embeddings)),
               "masks":identity(b"".join(inputs.masks))}
    tb=bundle.json("train/INPUT_BINDINGS.json")
    original=bundle.json("integration/INPUT_ADMISSION.json")
    same(original,{"schema":"stateful-joint-prepared-input-admission-v1","origins":tb["external"],
         "context_order":list(range(8,16)),"complete_checkpoint_bytes":3308588,
         "complete_bundle_members":37,"training_targets":32,"evaluation_payloads":0,
         "large_encoder_calls":0,"target_actor_conditioning":False},"Original prepared-input admission")
    construction=bundle.json("integration/MODEL_CONSTRUCTION.json")
    before=parameters.summary["before_full_parameter_identities"]
    after=parameters.summary["after_full_parameter_identities"]
    flags={n:{"shape":list(s),"dtype":"torch.float32" if d=="<f4" else "torch.float64",
              "requires_grad":True,"is_leaf":True} for n,s,d in FULL}
    fields(construction,("schema","parameters","flags","input_arrays","physical_profile",
        "physical_signature","full_blocks","active_blocks","active_coordinates","unused_flow_coordinates",
        "random_initializers","original_phase_F32_to_F64","new_U0","new_projection_positive_zeros"),
        "Complete model-construction record")
    same(construction["schema"],"stateful-joint-complete-model-construction-v1","New construction schema")
    same(construction["parameters"],before,"All22 retained before parameter words")
    same(construction["flags"],flags,"Full22 recorded leaf/activity flags")
    same(construction["input_arrays"],input_ids,"All input tensor bytes")
    same(construction["physical_signature"],inputs.physical_signature,"Original physical signature format/value")
    for key,value in (("full_blocks",22),("active_blocks",18),("active_coordinates",825228),
                      ("unused_flow_coordinates",1968),("random_initializers",0),
                      ("original_phase_F32_to_F64",True),("new_U0",1/16),
                      ("new_projection_positive_zeros",45)):
        same(construction[key],value,"Recorded construction "+key)
    need(type(construction["physical_profile"]) is str,"Separate Carry profile identity")
    restore=bundle.json("integration/AFTER_RESTORE.json")
    same(restore,{"schema":"stateful-joint-complete-after-restore-v1","parameters":after,
        "flags":flags,"all22_match_proposal":True,"new_independent_parameter_storage":True,
        "before_and_after_share_only_fixed_physical_engine":True},"Full saved after-restore record")
    post=bundle.json("integration/POSTCHECK.json")
    same(post,{"before_parameters":before,"after_parameters":after,"input_arrays":input_ids,
        "before_unchanged":True,"after_unchanged":True,"inputs_unchanged":True,
        "before_flags_unchanged":True,"after_flags_unchanged":True,
        "physical_signature_unchanged":True},"Complete final construction/input identity record")
    timing=bundle.json("integration/TIMINGS.json")
    fields(timing,("seconds","same_process_sequential_phases","timings_include_each_phase_original_file_retention"),
           "Original measured timing scope")
    same(timing["same_process_sequential_phases"],True,"Same-process phases")
    same(timing["timings_include_each_phase_original_file_retention"],True,"Retention included in phase times")
    same(set(timing["seconds"]),set(PHASES)|{"before_integration_summary_seconds"},"All measured phase keys")
    need(all(type(x) in (int,float) and math.isfinite(x) and x>=0
             for x in timing["seconds"].values()),"Complete finite nonnegative wallclock records")
    progress=archive.json("provenance/SCIENTIFIC_PROGRESS.json")
    same(progress["schema"],"stateful-joint-runtime-progress-v1","Original progress schema")
    same(progress["calls"],{p:1 for p in PHASES},"Each prescribed phase recorded once")
    same(set(progress["stages"]),set(PHASES),"Complete phase progress")
    same(progress["current_phase"],"complete-scientific-originals-retained","Final progress")
    for name in PHASES:
        row=progress["stages"][name]
        same(row["completed"],True,"Recorded completion of "+name)
        same(row["wall_seconds"],timing["seconds"][name],"Same original timing word")
    summaries=("train/SUMMARY.json","train_after/SUMMARY.json",
               "actual/before/PANEL_SUMMARY.json","actual/after/PANEL_SUMMARY.json")
    result=bundle.json("integration/SUMMARY.json")
    expected={"schema":"stateful-joint-integrated-result-v1","completed":True,
        "joint_updates":1,"after_soft_evaluations":1,"actual_panels":2,"soft_files":201,
        "actual_files":1378,"integration_files":6,"soft_binary_bytes":103043248,
        "actual_trees":16,"actual_payload_occurrences":1216,"actual_leaves":1168,
        "actual_pairing_cells":640,"actual_leaf_target_pairs":9344,"context_order":list(range(8,16)),
        "evaluation_contexts":0,"old_suites":0,"large_encoder_calls":0,"model_reselection":False,
        "hyperparameter_adjustments":0,"negative_values_preserved":True,"full_before_model_unchanged":True,
        "all_after_parameters_equal_retained_proposal":True,
        "raw_quality_and_normalized_proxy_not_identical_metrics":True,
        "summary_originals":{n:identity(bundle.read(n)) for n in summaries},
        "physical_profile":construction["physical_profile"],"native_independent_audit_pass_claimed":False}
    same(result,expected,"Full original integrated result and four independent phase summaries")
    return {"schema":"stateful-saved-integration-audit-v1","files":6,
        "full_parameter_identities_checked":44,"phase_calls":{p:1 for p in PHASES},
        "recorded_timings":timing,"actual_phase_order_independently_observed":False,
        "recorded_live_storage_alias_and_requires_grad_claims_not_recreated":True,
        "all_retained_before_after_parameter_words_linked":True,
        "scope":"Saved record and byte consistency; no live tensor/process chronology reconstruction."}
