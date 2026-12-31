"""Commit one pruned decision and its proof, then execute its original eight slots."""
from .pruned_admission import committed_value
from .pruned_selector import next_plan_step
from shared_capture_copy_catalog_v1.copy_catalog import AXES

def setup(joint, batch_id):
    if joint.control["phase"] != "NEW":
        raise ValueError("one common paid setup")
    return joint.execute(batch_id, "setup", (),
        lambda c, successors, records: dict(c, phase="READY"))

def plan_once(joint, batch_id):
    joint.verify_local()
    if joint.control["phase"] != "READY" or "conditional_slot" in joint.control:
        raise ValueError("one setup then one real admitted planning attempt")
    def update(control, successors, records):
        if len(records) != 1 or (records[0]["process_id"], records[0]["action"]) != ("decision", "plan"):
            raise ValueError("actual paid decision completion")
        state = successors["decision"]
        if records[0]["state_digest"] != state:
            raise ValueError("one exact planned successor")
        proof_digest = joint.members["decision"].adapter.completed_proof_digest(state)
        return dict(control, conditional_slot=0, conditional_decision_state=state,
                    storage_proof_digest=proof_digest)
    return joint.execute(batch_id, "dispatch", (("decision", "plan", None),), update)

def dispatch_slot(joint, batch_id):
    joint.verify_local()
    value = committed_value(joint)
    slot = joint.control["conditional_slot"]
    view = joint.owner.inspect(joint.frontier.run_id)
    step = next_plan_step(value, slot,
        tuple(joint.members[k].payload["action_index"] for k in ("image", "video")),
        tuple(view["run"]["remaining"][a] for a in AXES), view["run"]["used_operations"])
    # Each wrapper resolves its original bound past inside execute_admitted, never here.
    actions = tuple((kind, action, None) for kind, action in step["actions"])
    def update(control, successors, records):
        observed = {a: sum(r["observed_cost"][a] for r in records) for a in AXES}
        if observed != step["expected_physical_cost"]:
            raise ValueError("actual charged slot differs from the persisted plan")
        return dict(control, conditional_slot=slot+1, conditional_members=successors)
    return joint.execute(batch_id, step["control_action"], actions, update)

def cleanup(joint, batch_id):
    joint.verify_local()
    value = committed_value(joint)
    if joint.control.get("conditional_slot") != 8:
        raise ValueError("all eight charged service or WAIT slots")
    actions = tuple((kind, "stop", None) for kind in ("image", "video", "decision")
                    if joint.members[kind].payload["phase"] != "TERMINAL")
    if len(actions)+1 != value["selected_plan"]["cleanup_owner_operations"]:
        raise ValueError("exact planned cleanup")
    return joint.execute(batch_id, "cleanup", actions,
        lambda c, successors, records: dict(c, phase="CLEANED", conditional_members=successors))

def close(joint, batch_id):
    joint.verify_local()
    if joint.control["phase"] != "CLEANED" or any(
            m.payload["phase"] != "TERMINAL" for m in joint.members.values()):
        raise ValueError("close only after a completed cleanup transaction")
    return joint.execute(batch_id, "close", (),
        lambda c, successors, records: dict(c, phase="TERMINAL"))
