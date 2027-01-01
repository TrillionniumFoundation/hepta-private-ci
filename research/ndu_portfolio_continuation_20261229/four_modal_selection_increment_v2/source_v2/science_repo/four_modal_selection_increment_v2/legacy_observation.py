"""Observe the existing old-objective producer without re-solving or stepping."""
from dataclasses import dataclass

from .owner_observation import capture, require_current
from .selection import Snapshot, encode, need, sha


@dataclass(frozen=True)
class LegacyPlanEvidence:
    snapshot: Snapshot
    plan_tsv: bytes
    setup_json: bytes
    observation_json: bytes


def observe_legacy_plan(controller, *, work, trace):
    """Keep old binary64 evidence separate from conditional P256 ActionValue."""
    from four_modal_ndu_joint_v1.controller import FourModalNduJoint
    from four_modal_ndu_joint_v1.controller_state import choose
    from four_modal_ndu_joint_v1.qualified_tail_codec import decode, words
    from four_modal_ndu_joint_v1.portfolio import MAX_PLAN_BYTES
    need(type(trace) is dict and not trace, "FRESH_CALLER_TRACE")
    trace.update(work=work, capture={}, current_check={}, returned=False,
                 provisional=None, primary=None, primary_traceback=None)
    try:
        work.check()
        need(type(controller) is FourModalNduJoint, "ORIGINAL_H36_REQUIRED")
        control = controller.joint.control
        need(control.get("phase") == "READY"
             and type(control.get("plan_tsv")) is str
             and type(control.get("setup_json")) is str,
             "EXISTING_COMMITTED_SETUP_REQUIRED")
        snapshot = capture(controller, work=work, trace=trace["capture"])
        trace["snapshot"] = snapshot
        control = controller.joint.control
        work.take("four_selection.legacy_plan_read")
        text, setup = control["plan_tsv"], control["setup_json"]
        need(len(text) <= MAX_PLAN_BYTES and len(setup) <= 32768, "SOURCE_SIZE")
        raw, setup_raw = text.encode("ascii"), setup.encode("ascii")
        need(0 < len(raw) <= MAX_PLAN_BYTES and 0 < len(setup_raw) <= 32768
             and sha(raw) == control["plan_digest"], "ORIGINAL_PLAN_IDENTITY")
        trace["plan_tsv"], trace["setup_json"] = raw, setup_raw
        work.check()
        work.take("four_selection.legacy_codec")
        plan = decode(raw, controller.graph, controller.input_raw)
        trace["parsed_plan"] = plan
        need(plan["precision"] and plan["gap"] <= 1e-8, "ORIGINAL_NUMERICAL_GATE")
        work.check()
        slot, p = control["slot"], tuple(control["progress"])
        work.take("four_selection.legacy_choice")
        label, after, tail = choose(controller.graph, controller.ids, plan,
                                   slot, p, control["tail_mode"])
        trace["choice"] = (label, after, tail)
        node_id = controller.ids[p]
        current_state = None
        if not control["tail_mode"]:
            need(controller.graph["nodes"][node_id]["layer"] == slot,
                 "LEGACY_NODE_CLOCK")
            current_state = dict(node_id=node_id, layer=slot,
                optimal_interval=plan["states"][node_id]["optimal"],
                frozen_policy_interval=plan["states"][node_id]["policy"])
        work.check()
        note = dict(schema="hepta.original-h36-plan-observation.v1",
            source_snapshot_digest=snapshot.digest,
            objective_digest=controller.joint.binding.objective_digest,
            graph_input_digest=controller.input_digest,
            plan_digest=sha(raw), setup_json_digest=sha(setup_raw),
            profile_binary64_words=words(controller.graph["profile"]),
            operation_label=label, selection_label="TAIL" if label == "wait" else label,
            progress_after=list(after), tail_after=tail,
            tail_remaining_after=35-slot if tail else 0,
            original_node_at_progress=node_id,
            original_node_values_at_current_clock=current_state,
            current_value_unknown_after_tail_entry=control["tail_mode"],
            original_root_report=dict(root_id=plan["root_id"],
                optimal_interval=plan["optimal"], frozen_policy_interval=plan["policy"],
                reported_gap=plan["gap"], completed_native_work=plan["work"],
                precision=plan["precision"]),
            numeric_representation="ORIGINAL_BINARY64_CODEC_NOT_P256",
            provenance_status="EXISTING_COMMITTED_OLD_OBJECTIVE_PLAN",
            actual_execution_route="unchanged FourModalNduJoint.step",
            new_target_producer=False, new_target_global_policy_gap=None,
            content_quality_term_present=False,
            completion_target_gradient_scope="zero decoder-content derivative under the original fixed successful-action/cost quotient",
            observer_full_host_cost=None, observation_only=True,
            source_step_called=False, new_native_planner_calls=0,
            new_model_forward_calls=0)
        work.take("four_selection.legacy_record")
        note_raw = encode(note, 16384)
        result = LegacyPlanEvidence(snapshot, raw, setup_raw, note_raw)
        trace["provisional"] = result
        require_current(controller, snapshot, work=work, trace=trace["current_check"])
        work.check()
        trace["returned"] = True
        return result
    except BaseException as exc:
        trace["primary"], trace["primary_traceback"] = exc, exc.__traceback__
        raise
