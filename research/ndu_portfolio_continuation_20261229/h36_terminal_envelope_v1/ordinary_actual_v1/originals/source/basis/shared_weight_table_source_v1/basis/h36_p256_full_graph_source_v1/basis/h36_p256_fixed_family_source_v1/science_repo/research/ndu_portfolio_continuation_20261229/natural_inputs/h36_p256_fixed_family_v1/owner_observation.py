"""Observe the exact offline I/S owner; no admission, epoch change or dispatch."""
from dataclasses import asdict
from .common import entry

from .selection import (VERSION, MAX_RECORD, MAX_SNAPSHOT, Snapshot,
                        need, sha, encode, read_snapshot, _step)


def capture(controller, *, work, trace):
    """Capture the audited I/S READY boundary using its same caller-owned Work."""
    from h36_is_quality_replay_v1.quality_controller import OfflineContentController
    from four_modal_joint_v1 import four_contract as contract
    from joint_state_v1.joint_owner import JointOwner
    need(type(trace) is dict and not trace, "FRESH_CALLER_TRACE")
    trace.update(work=work, attempted=[], validated_rows=[], last_completed=None,
                 provisional=None, returned=False, primary=None, primary_traceback=None)
    try:
        entry(work, trace)
        need(type(controller) is OfflineContentController
             and type(controller.joint.owner) is JointOwner
             and controller.work is work, "EXACT_OFFLINE_OWNER_AND_SAME_WORK")
        need(all(callable(getattr(work, name, None))
                 for name in ("take", "check")), "CALLER_WORK_REQUIRED")
        joint = controller.joint
        run_id = joint.frontier.run_id
        before = _step(work, trace, "owner_before", controller.observe)
        trace["owner_before"] = before
        need(len(before["processes"]) == 5 and len(before["operations"]) <= 80
             and len(before["events"]) <= 4096, "OWNER_OBSERVATION_CAP")
        before_raw = encode(before, MAX_RECORD)
        storage = _step(work, trace, "storage_before",
                        lambda: joint.owner.storage_receipt(run_id))
        trace["storage_before"] = storage
        control = joint.control
        need(control["phase"] == "READY" and 0 <= control["slot"] < 36,
             "READY_DECISION_BOUNDARY")
        slot = control["slot"]
        p = contract.progress(control["progress"])
        tail = control["tail_mode"]
        legal = contract.ndu_legal_actions(slot, p, contract.FULL_PHYSICAL_COST, tail)
        actions = []
        for index, (label, after) in enumerate(legal):
            def one(label=label, after=after):
                quote = dict(zip(contract.AXES, contract.NEXT_COST[label]))
                if label != "wait":
                    kind, action = label.split(".")
                    member = joint.members[kind]
                    need(member.adapter.quote(action, member.payload) == quote,
                         "ACTUAL_ADAPTER_QUOTE")
                row = dict(action="TAIL" if label == "wait" else label,
                    progress_after=list(after), quote=quote,
                    slot_fee_ticks=contract.slot_fee(p, label),
                    tail_after=label == "wait",
                    tail_remaining=36-slot-1 if label == "wait" else 0)
                trace["validated_rows"].append(row)
                return row
            actions.append(_step(work, trace, "quote_" + str(index), one))
        frontiers = {"controller": asdict(joint.frontier)}
        bindings = {"controller": asdict(joint.binding)}
        for kind in contract.KINDS:
            frontiers[kind] = asdict(joint.members[kind].frontier)
            bindings[kind] = asdict(joint.members[kind].binding)
        value = dict(schema=VERSION, source_profile=control["profile"],
            run=before["run"], frontiers=frontiers, bindings=bindings, storage=storage,
            slot=slot, progress=list(p), tail_mode=tail,
            model_generation=controller.registry.generation,
            resource_digest=controller.registry.resource_digest,
            request_support_digest=contract.digest(controller.registry.support()),
            owner_input_digest=controller.input_digest,
            owner_plan_digest=control["plan_digest"],
            owner_readback_digest=sha(before_raw), legal_actions=actions)
        after = _step(work, trace, "owner_after", controller.observe)
        trace["owner_after"] = after
        storage_after = _step(work, trace, "storage_after",
                              lambda: joint.owner.storage_receipt(run_id))
        trace["storage_after"] = storage_after
        need(encode(after, MAX_RECORD) == before_raw and storage_after == storage,
             "OWNER_CHANGED_DURING_OBSERVATION")
        raw = _step(work, trace, "snapshot_encode", lambda: encode(value, MAX_SNAPSHOT))
        result = Snapshot(raw, sha(raw))
        trace["provisional"] = result
        _step(work, trace, "snapshot_contract", lambda: read_snapshot(result))
        work.check()
        trace["returned"] = True
        return result
    except BaseException as exc:
        trace["primary"], trace["primary_traceback"] = exc, exc.__traceback__
        raise


def require_current(controller, snapshot, *, work, trace):
    """For a new decision only. Historical replay must not call this method."""
    need(type(trace) is dict and not trace, "FRESH_CALLER_TRACE")
    trace.update(work=work, source=snapshot, capture={}, returned=False, primary=None, primary_traceback=None)
    try:
        work.check()
        read_snapshot(snapshot)
        current = capture(controller, work=work, trace=trace["capture"])
        need(current == snapshot, "STALE_PRE_FRONTIER_OR_OWNER_OBSERVATION")
        work.check()
        trace["returned"] = True
        return current
    except BaseException as exc:
        trace["primary"], trace["primary_traceback"] = exc, exc.__traceback__
        raise
