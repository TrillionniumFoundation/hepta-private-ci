"""One fixed complete Stateful run; numerical definitions stay in frozen modules."""
from pathlib import Path
import time
from stateful_joint_io import identity
import input_model

def need(ok,why):
    if not ok:raise ValueError(why)

def flags(named):
    return {n:{"shape":list(p.shape),"dtype":str(p.dtype),"requires_grad":bool(p.requires_grad),
               "is_leaf":bool(p.is_leaf)} for n,p in named}

def run(cfg,modules,input_paths,store,progress):
    """Call each frozen phase once; retain negative values without reselection."""
    need(type(progress)is dict,"Externally retained progress record")
    progress.update(schema="stateful-joint-runtime-progress-v1",stages={},calls={})
    times={};started=time.perf_counter()
    recording=modules["joint_recording"];joint=modules["joint_update"]
    panel=modules["actual_panel"];after_eval=modules["joint_evaluate"]
    def once(name,fn):
        need(name not in progress["calls"],"A frozen phase cannot be retried")
        progress["calls"][name]=1;progress["current_phase"]=name
        local=progress["stages"][name]={"completed":False}
        start=time.perf_counter()
        try:
            value=fn(local);local["completed"]=True;return value
        finally:
            times[name]=time.perf_counter()-start
            local["wall_seconds"]=times[name]
    prepared=once("input_admission",lambda p:input_model.load(input_paths))
    store.json("integration/INPUT_ADMISSION.json",{
        "schema":"stateful-joint-prepared-input-admission-v1","origins":prepared.origins,
        "context_order":list(range(8,16)),"complete_checkpoint_bytes":3308588,
        "complete_bundle_members":37,"training_targets":32,"evaluation_payloads":0,
        "large_encoder_calls":0,"target_actor_conditioning":False})
    root=Path(modules["source_loader"].__file__).resolve().parent.parent/"reference"
    reference=modules["source_loader"].load_reference(root)
    need(Path(reference.__file__).resolve()==
         (root/"fixed_upper_phase_network_20261222/network.py").resolve(),"Reference origin")
    engine=modules["carry_reference"].CarryReference(reference)
    physical_signature=repr(engine.signature)
    need(len(physical_signature)<=32768,"Bounded original physical signature")
    model,body,projection=once("construct_before",
        lambda p:input_model.before_model(prepared,engine))
    full=recording.full_parameters(model,body,projection)
    before=joint.identities(full)
    array_before=joint.identities((("embeddings",prepared.embeddings),("masks",prepared.masks)))
    before_flags=flags(full)
    need(len(full)==22 and all(v["requires_grad"] and v["is_leaf"] for v in before_flags.values()),
         "Explicit complete before leaf flags")
    need(len({p.untyped_storage().data_ptr() for _,p in full})==22,"Independent full before storage")
    store.json("integration/MODEL_CONSTRUCTION.json",{
        "schema":"stateful-joint-complete-model-construction-v1","parameters":before,
        "flags":before_flags,"input_arrays":array_before,"physical_profile":engine.profile,
        "physical_signature":physical_signature,"full_blocks":22,"active_blocks":18,
        "active_coordinates":825228,"unused_flow_coordinates":1968,"random_initializers":0,
        "original_phase_F32_to_F64":True,"new_U0":1/16,"new_projection_positive_zeros":45})
    p=cfg["prices"]
    prices=modules["stateful_recursive"].FixedPathPrices(
        p["initial"],p["transition"],tuple(p["emission"]),p["stop"],p["units"],p["description"])
    prices.check()
    before_actual=once("actual_before",lambda q:panel.run_actual_panel(
        "before",model,body,projection,prepared.embeddings,prepared.masks,
        prepared.target_payloads,prices,store,progress=q))
    proposal=once("joint_update",lambda q:joint.run_joint_update(
        model,body,projection,prepared.embeddings,prepared.masks,prepared.target_payloads,
        prepared.original_parts,prices,store,prepared.origins,progress=q))
    need(proposal.summary["completed"] is True and proposal.summary["work"]["updates"]==1
         and proposal.summary["gradient_consistency"]["passed"] is True,
         "One complete fixed proposal passed its frozen same-graph gate")
    after_model,after_body,after_projection=once("construct_after",
        lambda q:input_model.after_model(proposal.after_parameters,engine))
    after_full=recording.full_parameters(after_model,after_body,after_projection)
    after=joint.identities(after_full);after_flags=flags(after_full)
    need(after==joint.identities(proposal.after_parameters)==proposal.summary["after_parameters"],
         "Complete after restore has exactly the retained proposed words")
    need(all(v["requires_grad"] and v["is_leaf"] for v in after_flags.values()),
         "Explicit complete after leaf flags")
    need(len({p.untyped_storage().data_ptr() for _,p in after_full})==22
         and not ({p.untyped_storage().data_ptr() for _,p in full}
                  &{p.untyped_storage().data_ptr() for _,p in after_full}),
         "Before and after models do not share parameter storage")
    store.json("integration/AFTER_RESTORE.json",{
        "schema":"stateful-joint-complete-after-restore-v1","parameters":after,"flags":after_flags,
        "all22_match_proposal":True,"new_independent_parameter_storage":True,
        "before_and_after_share_only_fixed_physical_engine":True})
    soft_after=once("fixed_after_soft_evaluation",lambda q:after_eval.evaluate_after(
        after_model,after_body,after_projection,prepared.embeddings,prepared.masks,
        proposal,store,progress=q))
    actual_after=once("actual_after",lambda q:panel.run_actual_panel(
        "after",after_model,after_body,after_projection,prepared.embeddings,prepared.masks,
        prepared.target_payloads,prices,store,progress=q))
    engine._guard()
    current_before=joint.identities(full);current_after=joint.identities(after_full)
    array_after=joint.identities((("embeddings",prepared.embeddings),("masks",prepared.masks)))
    post={"before_parameters":current_before,"after_parameters":current_after,
        "input_arrays":array_after,"before_unchanged":current_before==before,
        "after_unchanged":current_after==after,"inputs_unchanged":array_after==array_before,
        "before_flags_unchanged":flags(full)==before_flags,
        "after_flags_unchanged":flags(after_full)==after_flags,
        "physical_signature_unchanged":repr(engine.signature)==physical_signature}
    store.json("integration/POSTCHECK.json",post)
    need(all(post[k] is True for k in (
        "before_unchanged","after_unchanged","inputs_unchanged","before_flags_unchanged",
        "after_flags_unchanged","physical_signature_unchanged")),"Final full runtime identity")
    expected_calls=("input_admission","construct_before","actual_before","joint_update",
                    "construct_after","fixed_after_soft_evaluation","actual_after")
    need(tuple(progress["calls"])==expected_calls
         and all(v==1 for v in progress["calls"].values()),"Fixed one-time sequence")
    need(before_actual["files"]==actual_after["files"]==689
         and soft_after["completed"] is True and soft_after["new_updates"]==0
         and soft_after["new_gradients"]==0 and soft_after["selection"] is False,
         "Complete paired actual and unchanged-calibration after soft phases")
    soft_names=[n for n in store.files if n.startswith(("train/","train_after/"))]
    actual_names=[n for n in store.files if n.startswith("actual/")]
    need(len(soft_names)==201 and len(actual_names)==1378,"Complete scientific file families")
    need(sum(store.files[n]["bytes"] for n in soft_names if n.endswith(".words"))==103043248,
         "Complete predefined scientific binary word count")
    times["before_integration_summary_seconds"]=time.perf_counter()-started
    store.json("integration/TIMINGS.json",{
        "seconds":times,"same_process_sequential_phases":True,
        "timings_include_each_phase_original_file_retention":True})
    summaries=("train/SUMMARY.json","train_after/SUMMARY.json",
               "actual/before/PANEL_SUMMARY.json","actual/after/PANEL_SUMMARY.json")
    result={"schema":"stateful-joint-integrated-result-v1","completed":True,
        "joint_updates":1,"after_soft_evaluations":1,"actual_panels":2,
        "soft_files":201,"actual_files":1378,"integration_files":6,
        "soft_binary_bytes":103043248,"actual_trees":16,"actual_payload_occurrences":1216,
        "actual_leaves":1168,"actual_pairing_cells":640,"actual_leaf_target_pairs":9344,
        "context_order":list(range(8,16)),"evaluation_contexts":0,"old_suites":0,
        "large_encoder_calls":0,"model_reselection":False,"hyperparameter_adjustments":0,
        "negative_values_preserved":True,"full_before_model_unchanged":True,
        "all_after_parameters_equal_retained_proposal":True,
        "raw_quality_and_normalized_proxy_not_identical_metrics":True,
        "summary_originals":{n:store.files[n] for n in summaries},
        "physical_profile":engine.profile,"native_independent_audit_pass_claimed":False}
    store.json("integration/SUMMARY.json",result)
    progress["current_phase"]="complete-scientific-originals-retained"
    return result
