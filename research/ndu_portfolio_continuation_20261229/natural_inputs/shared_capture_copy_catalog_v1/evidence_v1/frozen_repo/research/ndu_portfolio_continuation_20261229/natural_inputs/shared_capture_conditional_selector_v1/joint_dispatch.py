"""Minimal actual JointForward calls; registry/factory and qualification stay separate."""
from .conditional_selector import next_plan_step
from .paid_decision import strict_json
from .portfolio_catalog import AXES


def plan_once(joint, batch_id):
    joint.verify_local()
    if joint.control["phase"] != "READY" or "conditional_slot" in joint.control:
        raise ValueError("one completed setup before conditional planning")

    def update(control, successors, records):
        if len(records) != 1 or records[0]["process_id"] != "decision" or records[0]["action"] != "plan":
            raise ValueError("actual paid planner record required")
        control.update(conditional_slot=0, conditional_decision_state=successors["decision"])
        return control
    return joint.execute(batch_id, "dispatch", (("decision", "plan", None),), update)


def dispatch_slot(joint, batch_id, raw_provider):
    joint.verify_local()
    decision = joint.members["decision"]
    if (joint.control["phase"] != "READY"
            or joint.control.get("conditional_decision_state") != decision.frontier.state_digest
            or decision.payload["phase"] != "READY"):
        raise ValueError("committed unchanged paid plan")
    value = strict_json(decision.payload["value_json"])
    slot = joint.control["conditional_slot"]
    view = joint.owner.inspect(joint.frontier.run_id)
    progress = tuple(joint.members[kind].payload["action_index"] for kind in ("image", "video"))
    step = next_plan_step(value, slot, progress,
                         tuple(view["run"]["remaining"][a] for a in AXES),
                         view["run"]["used_operations"])
    actions = tuple((kind, action, raw_provider(kind) if action == "initialize" else None)
                    for kind, action in step["actions"])

    def update(control, successors, records):
        observed = {axis: sum(row["observed_cost"][axis] for row in records) for axis in AXES}
        if observed != step["expected_physical_cost"]:
            raise ValueError("actual model costs differ from paid catalog")
        control.update(conditional_slot=slot+1, conditional_members=successors)
        return control
    return joint.execute(batch_id, step["control_action"], actions, update)


def cleanup_and_close(joint, batch_id):
    joint.verify_local()
    if joint.control["phase"] != "READY" or joint.control.get("conditional_slot") != 8:
        raise ValueError("all eight actual generation/WAIT stages first")
    value = strict_json(joint.members["decision"].payload["value_json"])
    actions = tuple((kind, "stop", None) for kind in ("image", "video", "decision")
                    if joint.members[kind].payload["phase"] != "TERMINAL")
    if 1 + len(actions) != value["selected_plan"]["cleanup_owner_operations"]:
        raise ValueError("actual cleanup membership/cost differs")
    cleanup = joint.execute(batch_id + ".cleanup", "cleanup", actions,
        lambda control, successors, records: dict(control, phase="CLEANED", conditional_members=successors))
    close = joint.execute(batch_id + ".close", "close", (),
        lambda control, successors, records: dict(control, phase="TERMINAL"))
    return cleanup, close
