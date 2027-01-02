"""Four non-controller members / five durable processes via unchanged JointForward.

A choice wire alone is denied execution. A new decision adapter must commit the
choice in its own validated payload and the controller in the same paid batch.
This module is not a critic, inverse solver, or completed owner qualification.
"""
from dataclasses import asdict
from catalog15 import (
    AXES, ALL_MEMBERS, MODEL_MEMBERS, integer, next_step, unpack_choice,
    validate_output_counts)
from shared_capture_conditional_selector_v1.return_contract import canonical, digest

DECISION_SCHEMA = "hepta.copy-catalog-decision-state.v1"


def bindings_digest(joint):
    return digest(dict(controller=asdict(joint.binding),
        **{name: asdict(member.binding) for name, member in joint.members.items()}))


def committed_choice(joint, task):
    from state_codec import tree_digest
    joint.verify_local()
    if (tuple(joint.members) != ALL_MEMBERS
            or joint.binding.objective_digest != task.identity()):
        raise ValueError("fresh real four-member owner under the new task")
    for name, member in joint.members.items():
        if member.binding.objective_digest != task.identity():
            raise ValueError("member task differs")
        expected = "image" if name == "image_copy" else name
        if member.adapter.kind != expected:
            raise ValueError("owner member key and declared media kind mapping")
    record = joint.control.get("copy_catalog")
    if (type(record) is not dict
            or set(record) != {"schema", "choice", "decision_payload_digest"}
            or record["schema"] != "hepta.committed-copy-catalog-choice.v1"):
        raise ValueError("choice must be in committed controller state")
    decision = joint.members["decision"]
    decision.adapter.validate(decision.payload)
    payload = decision.payload
    if (payload.get("schema") != DECISION_SCHEMA
            or payload.get("task_digest") != task.identity()
            or canonical(payload.get("choice")) != canonical(record["choice"])):
        raise ValueError("new decision payload and controller choice disagree")
    phase = joint.control["phase"]
    expected_decision_phase = "PLANNED" if phase == "READY" else "TERMINAL"
    if payload.get("phase") != expected_decision_phase:
        raise ValueError("decision phase differs from current committed lifecycle")
    if phase == "READY" and tree_digest(payload) != record["decision_payload_digest"]:
        raise ValueError("paid decision payload changed before cleanup")
    query, plan = unpack_choice(task, record["choice"])
    if query.binding_set_digest != bindings_digest(joint):
        raise ValueError("choice does not bind the current four owner members")
    return query, plan, record["choice"]


def actual_position(joint):
    run = joint.owner.inspect(joint.frontier.run_id)["run"]
    return (tuple(joint.members[k].payload["action_index"] for k in MODEL_MEMBERS),
            tuple(run["remaining"][k] for k in AXES), run["used_operations"])


def execute_slot(joint, task, registry):
    from registry15 import raw_for_member
    query, plan, choice = committed_choice(joint, task)
    if joint.control["phase"] != "READY":
        raise ValueError("generation only before cleanup")
    if (registry.request["capture_id"] != query.capture_id
            or registry.request["past_sha256"] != query.past_rgb_sha256):
        raise ValueError("current request differs from committed paid choice")
    slot = joint.control["slot"]
    step = next_step(task, choice, slot, *actual_position(joint))
    actions = tuple((name, action,
        raw_for_member(registry, name) if action == "initialize" else None)
        for name, action in step["actions"])

    def commit(control, successors, records):
        expected = [(name, action) for name, action in step["actions"]]
        if [(r["process_id"], r["action"]) for r in records] != expected:
            raise ValueError("actual owner action order differs from selected route")
        actual = [sum(r["observed_cost"][axis] for r in records) for axis in AXES]
        if actual != step["physical_cost"]:
            raise ValueError("actual route cost differs from declared step")
        return dict(control, slot=slot+1, copy_members=successors)

    return joint.execute("copy15.slot"+str(slot),
        "dispatch" if actions else "wait", actions, commit)


def finish_portfolio(joint, task):
    query, plan, choice = committed_choice(joint, task)
    if joint.control.get("slot") != 8:
        raise ValueError("all eight generation slots required")
    counts = {k: len(joint.members[k].payload["history"]) for k in MODEL_MEMBERS}
    validate_output_counts(plan, counts)
    progress, remaining, operations = actual_position(joint)
    if remaining != tuple(a-b for a, b in zip(query.remaining, plan["physical_cost"])):
        raise ValueError("final actual resources differ")
    base = query.used_operations_post_admit+plan["generation_owner_operations"]
    phase = joint.control["phase"]
    if phase == "READY":
        if (progress != tuple(plan["steps"][-1]["progress_after"]) or operations != base):
            raise ValueError("cleanup cannot repeat or skip a generation operation")
        stops = [[name, "stop"] for name in ALL_MEMBERS
                 if joint.members[name].payload["phase"] != "TERMINAL"]
        if stops != plan["cleanup_actions"]:
            raise ValueError("actual unfinished members differ from priced cleanup")
        from shared_capture_conditional_selector_v1.joint_dispatch import cleanup_and_close
        cleanup_and_close(joint, {"selected_plan": plan})
    elif phase == "CLEANED":
        if (operations != base+plan["cleanup_owner_operations"]
                or any(m.payload["phase"] != "TERMINAL" for m in joint.members.values())):
            raise ValueError("only an already committed complete cleanup may resume close")
        joint.execute("close", "close", (),
            lambda control, successors, records: dict(control, phase="TERMINAL"))
    elif phase != "TERMINAL":
        raise ValueError("ready, cleaned, or terminal portfolio only")
    final = joint.owner.inspect(joint.frontier.run_id)["run"]
    expected = base+plan["cleanup_owner_operations"]+plan["close_owner_operations"]
    if (final["used_operations"] != expected
            or any(m.payload["phase"] != "TERMINAL" for m in joint.members.values())):
        raise ValueError("final owner fee/cleanup count differs")
    return dict(schema="hepta.copy15-completion-accounting.v1",
        selected_plan=plan["key"], actual_used_operations=expected,
        generation_physical_cost=list(plan["physical_cost"]),
        source_kind_map=validate_output_counts(plan, counts),
        inverse_solves_in_dispatch=0, optimality_claim=False)
