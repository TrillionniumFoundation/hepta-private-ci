"""Validate the persisted pruned plan and real current whole-batch admission."""
from dataclasses import asdict
import hashlib
from state_codec import tree_digest
from shared_capture_copy_catalog_v1.copy_catalog import AXES, action_cost
from .pruned_decision import PrunedPaidDecisionAdapter, strict_json
from shared_capture_copy_retained_v1.storage_joint_bridge import JointForward
from .pruned_selector import next_plan_step

MEMBERS = {"controller", "decision", "image", "video"}

def committed_value(joint):
    if (type(joint) is not JointForward or joint.failed or set(joint.members) != MEMBERS-{"controller"}
            or joint.control["phase"] != "READY"):
        raise ValueError("active complete copy-catalog owner")
    decision = joint.members["decision"]
    if type(decision.adapter) is not PrunedPaidDecisionAdapter:
        raise ValueError("the new nominal paid decision member")
    decision.adapter.validate(decision.payload)
    if (decision.payload["phase"] != "READY"
            or joint.control.get("conditional_decision_state") != decision.frontier.state_digest
            or tree_digest(decision.payload) != decision.frontier.state_digest):
        raise ValueError("only the unchanged committed paid decision")
    value = strict_json(decision.payload["value_json"])
    proof_digest = hashlib.sha256(decision.payload["storage_proof_json"].encode("utf-8")).hexdigest()
    if (value["query"]["run_id"] != joint.frontier.run_id
            or value["objective_digest"] != joint.binding.objective_digest
            or value["execution_generation"] != joint.binding.model_generation
            or value["storage_proof_sha256"] != proof_digest
            or joint.control.get("storage_proof_digest") != proof_digest):
        raise ValueError("same run, execution identity and committed bounded proof")
    return value

def current_action_set(joint, value):
    slot = joint.control.get("conditional_slot")
    if type(slot) is not int or not 0 <= slot <= 8:
        raise ValueError("exact persistent charged-slot cursor")
    plan = value["selected_plan"]
    if slot < 8:
        return slot, [tuple(a) for a in plan["steps"][slot]["actions"]], (
            "dispatch" if plan["steps"][slot]["actions"] else "wait")
    actions = [(k, "stop") for k in ("image", "video", "decision")
               if joint.members[k].payload["phase"] != "TERMINAL"]
    if len(actions)+1 != plan["cleanup_owner_operations"]:
        raise ValueError("same admitted cleanup catalog")
    return slot, actions, "cleanup"

def authorize(joint, adapter, action, quoted_cost, require_pending):
    value = committed_value(joint)
    slot, expected_actions, control_action = current_action_set(joint, value)
    if joint.members[adapter.kind].adapter is not adapter or (adapter.kind, action) not in expected_actions:
        raise ValueError("requested branch action is not the current saved-plan action")
    view = joint.owner.inspect(joint.frontier.run_id)
    rows = {r["process_id"]: r for r in view["processes"]}
    if set(rows) != MEMBERS or view["run"]["objective"] != joint.binding.objective_digest:
        raise ValueError("all four real owner identities")
    local = {"controller": (joint.frontier, joint.binding, joint.control)}
    local.update({k: (m.frontier, m.binding, m.payload) for k,m in joint.members.items()})
    for frontier, binding, payload in local.values():
        if tree_digest(payload) != frontier.state_digest:
            raise ValueError("local current state differs from its owner digest")
    pending = joint.pending
    if require_pending and pending is None:
        raise ValueError("raw input and kernels require the real pending batch")
    reserved = dict.fromkeys(AXES, 0)
    expected = {}
    if pending is not None:
        batch_id, tickets = pending
        actual = joint.owner.inspect_batch(joint.frontier.run_id, batch_id)
        if (actual["outcome"] != "pending" or actual["tickets"] != [asdict(t) for t in tickets]
                or [(t.frontier.process_id, t.action) for t in tickets] !=
                   [("controller", control_action)] + expected_actions):
            raise ValueError("entire exact pending action set")
        for ticket in tickets:
            kind = ticket.frontier.process_id
            cost = asdict(ticket.cost)
            wanted = (dict.fromkeys(AXES, 0) if kind == "controller" or ticket.action == "stop"
                else dict(zip(AXES, action_cost(value["selected_plan"]["image_mode"], kind, ticket.action))))
            if cost != wanted:
                raise ValueError("full batch reservation differs from catalog")
            if kind == adapter.kind and cost != quoted_cost:
                raise ValueError("current adapter quote differs from its real ticket")
            reserved = {a: reserved[a]+cost[a] for a in AXES}
            expected[kind] = (ticket.frontier, "pending")
        charged_operations = len(tickets)
    else:
        charged_operations = 0
    for kind, (frontier, binding, payload) in local.items():
        bound, status = expected.get(kind, (frontier,
            "stopped" if payload["phase"] == "TERMINAL" else "active"))
        row = rows[kind]
        if (row["epoch"], row["revision"], row["state_digest"], row["status"], row["binding"]) != (
                bound.epoch, bound.revision, bound.state_digest, status, asdict(binding)):
            raise ValueError("current full binding/epoch/revision owner anchor")
    remaining = tuple(view["run"]["remaining"][a]+reserved[a] for a in AXES)
    used = view["run"]["used_operations"]-charged_operations
    progress = tuple(joint.members[k].payload["action_index"] for k in ("image", "video"))
    if slot < 8:
        next_plan_step(value, slot, progress, remaining, used)
    else:
        plan, query = value["selected_plan"], value["query"]
        final = plan["steps"][-1]
        if (progress != tuple(final["progress_after"])
                or remaining != tuple(a-b for a,b in zip(query["remaining"], final["cumulative_physical"]))
                or used != query["used_operations_post_admit"] + plan["generation_owner_operations"]):
            raise ValueError("all eight physical and WAIT slots precede cleanup")
    return value
