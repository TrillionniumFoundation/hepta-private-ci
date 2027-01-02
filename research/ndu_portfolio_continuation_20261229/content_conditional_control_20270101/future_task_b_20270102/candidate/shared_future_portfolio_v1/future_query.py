"""Read past features only after the actual four-member planning admission."""
from dataclasses import asdict
import hashlib
from state_codec import tree_digest
from shared_capture_conditional_selector_v1.return_contract import digest, features_from_past
from .future_catalog import AXES, PaidQuery


def paid_query(adapter):
    joint = adapter.joint
    if (joint is None or joint.pending is None or joint.control["phase"] != "READY"
            or "conditional_slot" in joint.control
            or set(joint.members) != {"image", "video", "decision"}):
        raise ValueError("real four-member owner admission required")
    if (joint.members['decision'].adapter is not adapter or
            asdict(joint.members['decision'].binding) != adapter.binding):
        raise ValueError('same actual attached decision instance and complete binding')
    batch_id, tickets = joint.pending
    if (len(tickets) != 2 or tickets[0].frontier.process_id != "controller"
            or tickets[0].action != "dispatch" or tickets[1].frontier.process_id != "decision"
            or tickets[1].action != "plan"
            or any(any(asdict(t.cost).values()) for t in tickets)):
        raise ValueError("coordinator plus decision tickets")
    run_id = joint.frontier.run_id
    actual = joint.owner.inspect_batch(run_id, batch_id)
    if actual["outcome"] != "pending" or actual["tickets"] != [asdict(t) for t in tickets]:
        raise ValueError("actual pending owner batch differs")
    view = joint.owner.inspect(run_id)
    processes = {r["process_id"]: r for r in view["processes"]}
    if set(processes) != {"controller", "decision", "image", "video"}:
        raise ValueError("complete registered member set")
    expected = {"controller": (tickets[0].frontier, joint.binding, "pending"),
                "decision": (tickets[1].frontier, joint.members["decision"].binding, "pending")}
    for kind in ("image", "video"):
        member = joint.members[kind]
        member.adapter.validate(member.payload)
        if tree_digest(member.payload) != member.frontier.state_digest:
            raise ValueError("actual model payload differs from current owner frontier")
        if member.payload["phase"] != "NEW" or member.payload["action_index"] != 0 or member.payload["history"]:
            raise ValueError("first version selects once before any generation")
        expected[kind] = (member.frontier, member.binding, "active")
    for kind, (frontier, binding, status) in expected.items():
        row = processes[kind]
        if (row["epoch"], row["revision"], row["state_digest"], row["status"], row["binding"]) != (
                frontier.epoch, frontier.revision, frontier.state_digest, status, asdict(binding)):
            raise ValueError("complete scientific and versioned owner anchor")
    raw = adapter.past_provider()
    if type(raw) is not bytes or hashlib.sha256(raw).hexdigest() != adapter.past_sha256:
        raise ValueError("only bound past bytes after actual admission")
    features = features_from_past(raw)
    run = view["run"]
    if run["objective"] != adapter.binding["objective_digest"]:
        raise ValueError("active frozen objective owner")
    return PaidQuery(run_id, adapter.capture_id, adapter.past_sha256, features,
        adapter.model_family_generation, adapter.binding["objective_digest"],
        digest({k: asdict(b) for k, (_, b, _) in expected.items()}),
        digest(actual), digest({k: asdict(f) for k, (f, _, _) in expected.items()}),
        tuple(run["remaining"][axis] for axis in AXES), run["used_operations"],
        run["maximum_operations"], False)

