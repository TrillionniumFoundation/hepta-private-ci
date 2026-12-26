"""Fixed 9-dynamic/one-static joint-chain qualification; no target or tariff."""
import math
import numpy as np
import initial_field as initial
import initial_field_core as core
import initial_field_adjoint as adjoint
import ift_parameters as p
import ift_critic as critic
from ift_patch import capture_for,chain_parts
from qualify_input_owner_types import run as type_cases

ANALYTIC_NAMES=p.NAMES+("embedding_tangent",)
FD_CASES=(("joint_h","joint",p.H),("joint_half","joint",p.H/2),
          ("embedding_h","embedding_only",p.H),("embedding_half","embedding_only",p.H/2))
FD_NAMES=tuple(row[0] for row in FD_CASES)
EXPECTED_CALLS={"fixture_load":1,"input_owner":6,"head_owner":6,"initial_owner":5,"core_owner":5,"original_core_owner":1,"directions":1,"tree_forward":10,"input_forward":10,"initial_forward":10,"q_rollout":180,"q_step":2880,"composed_forward":190,"readout_forward":190,"actor":190,"kernel_forward":90,"critic_build":2,"critic_evaluate":10,"tree_pullback":2,"head_pullback":22,"readout_pullback":22,"kernel_pullback":10,"q_pullback":20,"initial_pullback":2,"input_pullback":2,"type_guard_cases":1}
EXPECTED_ARITHMETIC={"critic_dot_attempted":1800,"critic_dot_completed":1800,
    "critic_fsum_attempted":10,"critic_fsum_completed":10,
    "analytic_dot_attempted":23,"analytic_dot_completed":23,
    "analytic_joint_fsum_attempted":1,"analytic_joint_fsum_completed":1,
    "central_difference_attempted":4,"central_difference_completed":4}

def run(meter,fixture,fixture_capture,source_manifest,patch):
    store=meter.store;major=[];fd=[];gradient_captures=[];bar_captures=[]
    def retained_assert(label,row,passed):
        record={**row,"passed":bool(passed)};store.event(label,record)
        if not passed:raise AssertionError("Fixed expanded fulltree: "+label)
        return record
    def tree(owner,embedding,case,static=False):
        meter.case=case
        actual=core.forward(owner,embedding,fixture["packets"],fixture["kernel"],
                            source_manifest_sha256=source_manifest,static=static)
        major.append(capture_for(meter,"tree_forward",case))
        expected={"input_adapter_examples":2,"initial_state_examples":2,
            "controller_examples":0 if static else 42,
            "terminal_head_examples":8 if static else 168,
            "readout_examples":2 if static else 42,"innovation_kernel_examples":0 if static else 20,
            "qvi_tick_examples":0 if static else 640,"physical_edges":0 if static else 40,
            "codec_calls":0,"foundation_encoder_calls_in_this_module":0,
            "initial_field_dense_MACs":2*initial.DENSE_MACS_PER_EXAMPLE,
            "quality_tariff_admitted":False}
        retained_assert("tree_ledger_before_assert",{"case":case,"actual":actual.ledger,
            "expected":expected,"capture":major[-1]},actual.ledger==expected)
        return actual
    def reverse(tree_value,bars,case):
        meter.case=case
        gradients,upstream,details=adjoint.proposal_pullback(
            tree_value,bars["head"],bars["actor"],bars["signal"],bars["state"])
        gradient_captures.append(capture_for(meter,"tree_pullback",case))
        flat=p.flatten_gradient(gradients)
        parts=chain_parts(patch,case,upstream)
        parts_capture=meter.snapshot("direct_and_encoded_input_bars",parts)
        retained_assert("unique_root_chain_before_assert",{"case":case,"details":details,
            "words":sum(a.size for a in flat.values()),"parts_capture":parts_capture,
            "embedding_word_equal":parts["embedding"]["word_equal"],
            "missing_word_equal":parts["missing"]["word_equal"],
            "direct_nonzero":{k:parts[k]["direct_nonzero"] for k in ("embedding","missing")},
            "encoded_nonzero":{k:parts[k]["bridge_nonzero"] for k in ("embedding","missing")}},
            details["complete_edge_reverse_sweeps"]==(0 if tree_value.static else 20)
            and details["initial_reverse_sweeps"]==1 and details["full_state_carry"]
            and details["quality_tariff_admitted"] is False
            and sum(a.size for a in flat.values())==p.WORDS
            and all(parts[k]["word_equal"] and parts[k]["direct_nonzero"]
                    and parts[k]["bridge_nonzero"] for k in ("embedding","missing")))
        return flat,upstream,details
    meter.phase="setup";meter.case="expanded_base_owner"
    owner=p.owner(fixture["words"])
    meter.case="directions"
    directions,de,notes=meter.call("directions",p.directions,fixture["words"],fixture["embedding"])
    direction_capture=capture_for(meter,"directions","directions")
    meter.phase="dynamic"
    base=tree(owner,fixture["embedding"],"dynamic_base")
    bars=meter.call("critic_build",critic.build,base)
    bar_captures.append(capture_for(meter,"critic_build","dynamic_base"))
    base_value=meter.call("critic_evaluate",lambda t,b:critic.evaluate(t,b,meter),base,bars)
    meter.phase="dynamic_reverse"
    flat,external,reverse_details=reverse(base,bars,"dynamic_vjp")
    analytic={};joint_analytic=None;analytic_failure=None
    try:
        for name in ANALYTIC_NAMES:
            value,direction=(external["embedding"],de) if name=="embedding_tangent" else (flat[name],directions[name])
            meter.arithmetic("analytic_dot_attempted")
            actual=float(np.sum(value*direction))
            meter.arithmetic("analytic_dot_completed")
            analytic[name]=actual
            if not math.isfinite(actual):raise FloatingPointError("Nonfinite returned analytic dot")
        meter.arithmetic("analytic_joint_fsum_attempted")
        joint_analytic=math.fsum(analytic[k] for k in ANALYTIC_NAMES)
        meter.arithmetic("analytic_joint_fsum_completed")
        if not math.isfinite(joint_analytic):raise FloatingPointError("Nonfinite returned joint analytic sum")
    except BaseException as error:analytic_failure=error
    finally:
        meter.snapshot("analytic_direction_prefix",{"values":analytic,"joint":joint_analytic,
            "error":None if analytic_failure is None else {
                "type":type(analytic_failure).__name__,"message":str(analytic_failure)},
            "gradient_capture":gradient_captures[0],"direction_capture":direction_capture})
    if analytic_failure is not None:raise analytic_failure
    meter.phase="dynamic"
    for label,kind,h in FD_CASES:
        values=[]
        for sign in (1,-1):
            case=label+("_plus" if sign==1 else "_minus");meter.case=case
            candidate=(p.owner(p.joint_shifted(fixture["words"],directions,sign,h))
                       if kind=="joint" else owner)
            embedding=fixture["embedding"]+sign*h*de
            returned=tree(candidate,embedding,case)
            values.append(meter.call("critic_evaluate",lambda t,b:critic.evaluate(t,b,meter),returned,bars))
            del returned,candidate
        meter.arithmetic("central_difference_attempted")
        estimate=(values[0]["value"]-values[1]["value"])/(2*h)
        meter.arithmetic("central_difference_completed")
        ad=joint_analytic if kind=="joint" else analytic["embedding_tangent"]
        error=abs(estimate-ad);tol=p.ATOL+p.RTOL*max(abs(estimate),abs(ad))
        row={"case":label,"direction":kind,"h":h,"analytic":ad,"central_difference":estimate,
             "absolute_error":error,"tolerance":tol,"scaled_error":error/tol,
             "plus":values[0],"minus":values[1],
             "direction_note":notes if kind=="joint" else notes["embedding_tangent"],
             "joint_analytic_block_contributions":analytic if kind=="joint" else None,
             "both_step_sizes_have_the_same_preregistered_gate":True}
        fd.append(retained_assert("direction_before_assert",row,
            math.isfinite(estimate) and math.isfinite(ad) and error<=tol))
    meter.phase="static"
    static=tree(owner,fixture["embedding"],"static_base",True)
    static_bars=meter.call("critic_build",critic.build,static)
    bar_captures.append(capture_for(meter,"critic_build","static_base"))
    static_value=meter.call("critic_evaluate",lambda t,b:critic.evaluate(t,b,meter),static,static_bars)
    meter.phase="static_reverse"
    sf,sx,static_reverse=reverse(static,static_bars,"static_vjp")
    zero={"body_first68":bool(np.all(sf["body"][:68]==0)),
          **{name:bool(np.all(sf[name]==0)) for name in ("driver_raw","actor_w","actor_b")}}
    retained_assert("static_inactive_gradient_before_assert",{"zero":zero,
        "actor_and_innovation_seeds_zero":True,"full_root_state_and_head_seeds_present":True,
        "scope":"This static critic only; not a claim for an arbitrary root actor-logit seed"},
        all(zero.values()))
    meter.phase="identity_refusal";meter.case="input_owner_types"
    refusals=meter.call("type_guard_cases",
        lambda seed:type_cases(seed,retain=lambda name,value:meter.snapshot(name,value)),base)
    retained_assert("two_type_guards_before_assert",{"actual":refusals},
        refusals["status"]=="PASSED" and refusals["negative_guard_calls"]==2
        and refusals["new_forward_calls"]==0 and refusals["new_pullback_calls"]==0)
    tariff=[]
    meter.phase="tariff_refusal"
    for depth,is_static in ((0,True),(0,False),(1,False),(2,False)):
        meter.case="tariff_"+str(depth)+"_"+str(is_static)
        failure=None;returned=None
        try:returned=meter.call("uncalibrated_tariff",core.work,depth,is_static)
        except BaseException as error:failure=error
        raw={"depth":depth,"static":is_static,"returned":returned,
             "error":None if failure is None else {
                 "type":type(failure).__name__,"message":str(failure)}}
        tariff.append(retained_assert("tariff_rejection_before_assert",raw,
            type(failure) is ValueError and
            str(failure)=="Initial-field tariff is uncalibrated; numerical research only"))
    actual=meter.record();totals={}
    for key,value in actual["calls"].items():
        label=key.split(":",1)[1];row=totals.setdefault(label,{field:0 for field in value})
        for field,count in value.items():row[field]+=count
    expected={name:{"requested":count,"attempted":count,"returned":count,
              "failed":0,"refused_before_call":0} for name,count in EXPECTED_CALLS.items()}
    expected["uncalibrated_tariff"]={"requested":4,"attempted":4,"returned":0,
                                   "failed":4,"refused_before_call":0}
    retained_assert("actual_complete_counts_before_assert",{"actual":totals,"expected":expected,
        "arithmetic":actual["arithmetic"],"expected_arithmetic":EXPECTED_ARITHMETIC},
        totals==expected and actual["arithmetic"]==EXPECTED_ARITHMETIC
        and not actual["logging_errors"] and not actual["open_call_ids"])
    from n4_return_reader import read_captures
    requested=[fixture_capture,direction_capture,*bar_captures,*gradient_captures,*major]
    readbacks=[]
    store.event("complete_typed_readback_intent",{"names":requested,"one_snapshot_scan":True,
        "new_model_calls":0,"scope":"Projected original fixture/directions, both critic bars and VJPs, all 10 complete trees"})
    # Exactly one full checkpoint. Later final ledger events are committed by
    # close; the final consumer additionally requires actual normal success.
    store.readback_checkpoint()
    for name,value in read_captures(store.root,requested):
        readbacks.append({"capture":name,"arrays":len(value["array_bytes"]),
            "npy_bytes":sum(map(len,value["array_bytes"].values())),
            "immutable_bytes":sum(map(len,value["byte_values"].values())),
            "byte_objects":len(value["byte_values"]),"manifest":value["manifest"]})
    retained_assert("complete_typed_readback_return_before_assert",
        {"rows":readbacks,"count":len(readbacks)},len(readbacks)==16)
    return {"schema":"hepta.initial-law.fulltree-linear-qualification.v4","passed":True,
        "source_manifest_sha256":source_manifest,"parameter_words":p.WORDS,"parameter_blocks":22,
        "fixed_real_train_rows":2,"fixed_direction_families":2,"FD_names":list(FD_NAMES),"finite_difference_comparisons":4,
        "dynamic_complete_trees":9,"static_complete_trees":1,"complete_tree_VJPs":2,
        "complete_edge_reverse_sweeps":20,"unique_root_reverses":2,
        "negative_exact_input_type_guards":2,"uncalibrated_tariff_rejections":4,
        "h":p.H,"atol":p.ATOL,"rtol":p.RTOL,"fd_rows":fd,
        "maximum_absolute_FD_error":max(x["absolute_error"] for x in fd),
        "maximum_scaled_FD_error":max(x["scaled_error"] for x in fd),
        "base_critic":base_value,"static_critic":static_value,
        "dynamic_reverse":reverse_details,"static_reverse":static_reverse,"static_zero_checks":zero,
        "type_refusals":refusals,"tariff_refusals":tariff,"actual_counts":meter.record(),
        "recording_profile":"pure_research_group_commit_v4",
        "old_per_tick_durable_semantics_inherited":False,
        "actual_call_totals":totals,"readbacks":readbacks,
        "forward_batched_ticks":2880,"forward_row_ticks":5760,
        "reverse_batched_ticks_from_complete_trace_sweeps":320,
        "initial_dense_MACs_from_actual_complete_returns":10*2*initial.DENSE_MACS_PER_EXAMPLE,
        "no_new_tariff_or_NDU_quality_admission":True,"old_objective_type_compatibility_claimed":False,
        "new_C0_or_hard_score_calls":0,"new_bank_or_private_target_reads":0,
        "new_foundation_or_codec_calls":0,"training_updates":0,
        "missing_is_discrete_no_whole_tree_FD":True,
        "costs_are_operation_counts_not_calibrated_quality_tariff":True,
        "standard_F64_finite_direction_check_not_global_machine_derivative_theorem":True}
