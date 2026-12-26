"""One fixed 39-tree continuous VJP qualification; every assertion follows retention."""
from dataclasses import replace
import hashlib
import math
import numpy as np
import qvi_batch as q
import natural400_core as core
import natural400_adjoint as adjoint
import n4_fixtures as fx
import n4_critic as critic
from n4_meter import Patch

FD_NAMES=tuple(fx.DIRECTION_NAMES)+("body_half","driver_raw_half")
STATIC_NAMES=("static_inactive_words","static_initial_effect","static_initial_words")
REJECT_NAMES=("input_owner","head_words","edge_identity","trace_parameters",
              "trace_initial","trace_inputs","trace_terminal","ledger","readout_state")

def words(a,b):
    return (type(a) is np.ndarray and type(b) is np.ndarray and a.dtype==b.dtype
            and a.shape==b.shape and a.tobytes(order="C")==b.tobytes(order="C"))

def run(meter,fixture,fixture_capture):
    store=meter.store;fd_rows=[];static_rows=[];refusal_rows=[];major=[]
    base=None;fusion_tape=None
    def tree(owner,case,static=False):
        meter.case=case
        before=meter.serial
        value=core.forward(owner,fixture["embedding"],fixture["packets"],fixture["kernel"],static=static)
        found=[v["capture"] for k,v in meter.completed.items()
               if k>before and v["operation"]=="tree_forward"]
        if len(found)!=1:raise ValueError("Unique complete outer tree return required")
        major.append(found[0])
        expected={"input_adapter_examples":2,"initial_state_examples":2,
            "controller_examples":0 if static else 42,
            "terminal_head_examples":8 if static else 168,
            "readout_examples":2 if static else 42,"innovation_kernel_examples":0 if static else 20,
            "qvi_tick_examples":0 if static else 640,"physical_edges":0 if static else 40,
            "codec_calls":0,"foundation_encoder_calls_in_this_module":0}
        store.event("tree_ledger_before_assert",{"case":case,"actual":value.ledger,"expected":expected})
        if value.ledger!=expected:raise AssertionError("Retained forward ledger differs")
        return value
    def save_assert(label,row,passed):
        row={**row,"passed":bool(passed)}
        store.event(label,row)
        if not passed:raise AssertionError("Fixed fullchain qualification: "+label)
        return row
    with Patch(meter):
        meter.phase="setup";meter.case="base_owner"
        owner=fx.owner(fixture["parameters"])
        meter.phase="dynamic"
        base=tree(owner,"base")
        bars=meter.call("critic_build",critic.build,base)
        bars_capture=meter.completed[meter.serial]["capture"]
        base_value=meter.call("critic_evaluate",lambda t,b:critic.evaluate(t,b,meter),base,bars)
        meter.phase="reverse";meter.case="complete_vjp"
        gradients,external,reverse=adjoint.proposal_pullback(
            base,bars["head"],bars["actor"],bars["signal"],bars["state"])
        flat=fx.flatten_gradient(gradients)
        gradient_capture=[v["capture"] for v in meter.completed.values()
                          if v["operation"]=="tree_pullback"]
        if len(gradient_capture)!=1:raise ValueError("One complete tree reverse return")
        save_assert("reverse_identity",{"actual":reverse,"parameter_words":sum(a.size for a in flat.values())},
            reverse["complete_edge_reverse_sweeps"]==20 and reverse["initial_reverse_sweeps"]==1
            and reverse["full_state_carry"] is True and sum(a.size for a in flat.values())==825327)
        analytic={}
        for name in fx.DIRECTION_NAMES:
            meter.arithmetic("analytic_dot_attempted")
            analytic[name]=float(np.sum(flat[name]*fixture["directions"][name]))
            meter.arithmetic("analytic_dot_completed")
        store.event("analytic_direction_returns",{"values":analytic,
            "gradient_l2":{k:float(np.sqrt(np.sum(a*a))) for k,a in flat.items()},
            "all_parameter_arrays_retained_in":gradient_capture[0]})
        meter.phase="dynamic"
        for label in FD_NAMES:
            name=label[:-5] if label.endswith("_half") else label
            h=fx.H/2 if label.endswith("_half") else fx.H
            values=[]
            for sign in (1,-1):
                meter.case=label+("_plus" if sign==1 else "_minus")
                candidate=fx.perturbed(fixture,name,sign*h,owner)
                returned=tree(candidate,meter.case)
                score=meter.call("critic_evaluate",lambda t,b:critic.evaluate(t,b,meter),returned,bars)
                if name=="fusion_b" and sign==1 and label=="fusion_b":
                    fusion_tape=returned.input_tape
                values.append(score)
                del returned,candidate
            meter.arithmetic("central_difference_attempted")
            estimate=(values[0]["value"]-values[1]["value"])/(2*h)
            meter.arithmetic("central_difference_completed")
            ad=analytic[name];absolute=abs(estimate-ad)
            tolerance=fx.ATOL+fx.RTOL*max(abs(estimate),abs(ad))
            row={"case":label,"parameter_block":name,"h":h,"analytic":ad,
                 "central_difference":estimate,"absolute_error":absolute,"tolerance":tolerance,
                 "scaled_error":absolute/tolerance,"plus":values[0],"minus":values[1],
                 "truncation_trend_is_recorded_not_used_to_change_the_gate":True}
            fd_rows.append(save_assert("direction_return_before_assert",row,
                math.isfinite(estimate) and math.isfinite(ad) and absolute<=tolerance))

        meter.phase="static"
        original=tree(owner,"static_base",static=True)
        altered=dict(fixture["parameters"])
        altered["body"]=altered["body"].copy()
        altered["body"][:68]+=.02*fixture["directions"]["body"][:68]
        for name in ("driver_raw","actor_w","actor_b"):
            altered[name]=altered[name]+.03*fixture["directions"][name]
        meter.case="static_inactive_owner"
        inactive_owner=fx.owner(altered,owner,("body","driver_raw","actor_w","actor_b"))
        inactive=tree(inactive_owner,"static_inactive",static=True)
        left,right=original.nodes[()],inactive.nodes[()]
        comparisons={name:words(a,b) for name,a,b in
            zip(("boundary","active","age","escape"),left.state.arrays(),right.state.arrays())}
        comparisons.update({"head_"+str(m):words(a,b) for m,(a,b) in
                            enumerate(zip(left.head_tape.outputs,right.head_tape.outputs))})
        comparisons["encoded"]=words(original.input_tape.output,inactive.input_tape.output)
        comparisons["readout"]=words(left.readout_tape.output,right.readout_tape.output)
        static_rows.append(save_assert("static_inactive_words",
            {"case":"static_inactive_words","comparisons":comparisons,
             "parameter_words_changed":126,"scope":"First68 body +10 driver +48 actor are physically inactive only in this static profile"},
            all(comparisons.values())))
        changed=dict(fixture["parameters"]);changed["body"]=changed["body"].copy()
        changed["body"][68:76]+=1/64
        meter.case="static_initial_owner";changed_owner=fx.owner(changed,owner,("body",))
        initial_changed=tree(changed_owner,"static_initial",static=True)
        difference=initial_changed.nodes[()].state.boundary-left.state.boundary
        meter.snapshot("static_initial_boundary_difference",difference,
                       {"role":"actual retained static returns; no new forward"})
        static_rows.append(save_assert("static_initial_effect",
            {"case":"static_initial_effect","max_absolute_difference":float(np.max(np.abs(difference))),
             "all_boundary_words_changed":bool(np.all(difference!=0)),
             "scope":"One retained fixed perturbation, not a rank or all-input theorem"},
            bool(np.all(difference!=0))))
        meter.case="static_explicit_initial"
        explicit=q.initial_state(owner.body,original.input_tape.output,owner.adapter)
        compare={name:words(a,b) for name,a,b in
            zip(("boundary","active","age","escape"),explicit.arrays(),left.state.arrays())}
        static_rows.append(save_assert("static_initial_words",
            {"case":"static_initial_words","comparisons":compare},all(compare.values())))
        del inactive,initial_changed,explicit

        meter.phase="refusal"
        edge=(1,-1);root=base.nodes[()];trace=root.segments[edge]
        def with_node(node):
            nodes=dict(base.nodes);nodes[()]=node
            return replace(base,nodes=nodes)
        def with_trace(changed_trace):
            segments=dict(root.segments);segments[edge]=changed_trace
            return with_node(replace(root,segments=segments))
        def mutate_array(array):
            changed=array.copy();changed.flat[0]+=2.**-20;return changed
        cases={}
        cases["input_owner"]=replace(base,input_tape=fusion_tape)
        outputs=list(root.head_tape.outputs);outputs[0]=mutate_array(outputs[0])
        cases["head_words"]=with_node(replace(root,head_tape=replace(root.head_tape,outputs=tuple(outputs))))
        identities=dict(root.segment_identities);identities[edge]="0"*64
        cases["edge_identity"]=with_node(replace(root,segment_identities=identities))
        cases["trace_parameters"]=with_trace(replace(trace,parameters=mutate_array(trace.parameters)))
        altered_initial=replace(trace.initial,boundary=mutate_array(trace.initial.boundary))
        cases["trace_initial"]=with_trace(replace(trace,initial=altered_initial))
        cases["trace_inputs"]=with_trace(replace(trace,inputs=mutate_array(trace.inputs)))
        steps=list(trace.steps)
        steps[-1]=replace(steps[-1],state=replace(steps[-1].state,
                                                boundary=mutate_array(steps[-1].state.boundary)))
        cases["trace_terminal"]=with_trace(replace(trace,steps=steps))
        ledger=dict(base.ledger);ledger["physical_edges"]+=1
        cases["ledger"]=replace(base,ledger=ledger)
        cases["readout_state"]=with_node(replace(root,readout_tape=base.nodes[(edge,)].readout_tape))
        expected=("different input owner","head tape words","edge identities",
                  "Trace/body binding","Trace/parent binding","encoded-plus-offset",
                  "Trace/child binding","Tree owner/input","State/readout")
        for name,message in zip(REJECT_NAMES,expected):
            meter.case=name;error=None
            try:meter.call("tree_validate",lambda item:item.validate(),cases[name])
            except (ValueError,TypeError) as caught:error={"type":type(caught).__name__,"message":str(caught)}
            row={"case":name,"error":error,"expected_message_fragment":message,
                 "new_forward_calls":0,"new_pullbacks":0}
            refusal_rows.append(save_assert("identity_refusal_return_before_assert",row,
                error is not None and message.lower() in error["message"].lower()))

    expected_calls={"fixture_build":1,"input_owner":9,"head_owner":17,"core_owner":41,
        "tree_forward":42,"input_forward":42,"q_initial":43,"q_rollout":780,"q_step":12480,
        "composed_forward":822,"readout_forward":822,"actor":822,"kernel_forward":390,
        "tree_pullback":1,"head_pullback":21,"readout_pullback":21,"kernel_pullback":10,
        "q_pullback":20,"q_initial_pullback":1,"input_pullback":1,
        "critic_build":1,"critic_evaluate":39}
    actual=meter.record()
    totals={}
    for key,value in actual["calls"].items():
        label=key.split(":",1)[1]
        row=totals.setdefault(label,{field:0 for field in value})
        for field,count in value.items():row[field]+=count
    expected_totals={name:{"requested":count,"attempted":count,"returned":count,"failed":0,
                          "refused_before_call":0} for name,count in expected_calls.items()}
    expected_totals["tree_validate"]={"requested":9,"attempted":9,"returned":0,"failed":9,
                                     "refused_before_call":0}
    expected_arithmetic={"critic_dot_attempted":7761,"critic_dot_completed":7761,
        "critic_fsum_attempted":39,"critic_fsum_completed":39,
        "analytic_dot_attempted":17,"analytic_dot_completed":17,
        "central_difference_attempted":19,"central_difference_completed":19}
    save_assert("actual_counts_before_assert",{"actual_totals":totals,"expected_totals":expected_totals,
        "actual_arithmetic":actual["arithmetic"],"expected_arithmetic":expected_arithmetic},
        totals==expected_totals and actual["arithmetic"]==expected_arithmetic
        and actual["logging_errors"]==[] and actual["open_call_ids"]==[])

    from n4_return_reader import read_captures
    names=[fixture_capture,bars_capture,*gradient_capture,*major]
    reader_rows=[]
    store.event("readback_intent",{"names":names,"model_calls":0,
        "all_prefix_pack_records_sha_checked":True,
        "full_typed_expansion_scope":"Fixture, critic bars, full VJP, all 42 trees"})
    for name,value in read_captures(store.root,names):
        row={"capture":name,"array_contents":len(value["array_bytes"]),
             "complete_npy_bytes":sum(map(len,value["array_bytes"].values())),
             "byte_contents":len(value["byte_values"]),
             "complete_immutable_bytes":sum(map(len,value["byte_values"].values())),
             "manifest":value["manifest"]}
        reader_rows.append(row)
    store.event("readback_returned_before_assert",{"rows":reader_rows,"count":len(reader_rows)})
    if len(reader_rows)!=45:raise AssertionError("Full retained typed scope differs")

    return {"schema":"hepta.natural400.fullchain-qualification.v1","passed":True,
        "unique_parameter_directions":17,"finite_difference_comparisons":19,
        "dynamic_complete_trees":39,"static_complete_trees":3,
        "complete_tree_vjp_calls":1,"identity_refusals":9,"static_checks":3,
        "fixed_fullchain_cases":31,"parameter_words":825327,"batch_size":2,
        "finite_difference_h":fx.H,"absolute_tolerance":fx.ATOL,"relative_tolerance":fx.RTOL,
        "fd_case_names":list(FD_NAMES),"static_case_names":list(STATIC_NAMES),
        "refusal_case_names":list(REJECT_NAMES),"fd_cases":fd_rows,
        "static_cases":static_rows,"refusals":refusal_rows,
        "max_fd_absolute_error":max(row["absolute_error"] for row in fd_rows),
        "max_fd_scaled_error":max(row["scaled_error"] for row in fd_rows),
        "actual_counts":actual,"actual_call_totals":totals,"readback_rows":reader_rows,
        "base_critic":base_value,"static_work":15,"dynamic_work_by_depth":[16,34,52],
        "forward_batched_ticks":totals["q_step"]["returned"],
        "forward_sample_ticks":2*totals["q_step"]["returned"],
        "completed_reverse_ticks_derived_from_bound_complete_sweeps":20*16,
        "reverse_partial_tick_counts_on_failure_are_not_observed":True,
        "actual_complete_head_calculations":totals["composed_forward"]["returned"],
        "actual_complete_head_blocks":4*totals["composed_forward"]["returned"],
        "actual_head_block_examples":8*totals["composed_forward"]["returned"],
        "actual_nonterminal_actor_batches":39*5,"actual_forced_actor_batches":39*16+3,
        "old_synthetic_packet_reconstructed_without_decode":True,
        "two_synthetic_embeddings_do_not_claim_foundation_provenance":True,
        "foundation_encoder_calls":0,"old_bank_reads":0,"actual_supervised_target_reads":0,
        "parameter_updates":0,"actual_reward_calls":0,"rust_executions":0,"hia_calls":0,
        "codec_calls":0,"old_qualification_replays":0,
        "fixed_linear_critic_is_not_the_recursive_NDU_objective":True,
        "qvi_step_target_field_means_internal_boundary_drive_not_supervision":True,
        "IEEE_global_or_natural_quality_claim":False}
