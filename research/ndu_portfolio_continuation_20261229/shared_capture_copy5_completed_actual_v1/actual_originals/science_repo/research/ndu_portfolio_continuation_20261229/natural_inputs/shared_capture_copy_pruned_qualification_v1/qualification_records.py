"""Bounded evidence helpers; every refusal compares the same actual owner and producers."""
import copy
from pathlib import Path
from dataclasses import asdict
from state_codec import tree_digest
from shared_capture_copy_catalog_qualification_v1.q_io import canonical, write, preserve_failure
from shared_capture_copy_pruned_v1.pruned_session import PrunedCatalogSession

MAX_RECORD_BYTES = 1048576


def snapshot(session):
    if type(session) is not PrunedCatalogSession:
        raise ValueError("the actual nominal integration session")
    joint = session.joint
    value = dict(owner=session.owner.inspect(session.run_id),
        retained=session.owner.storage_receipt(session.run_id),
        controller_digest=tree_digest(joint.control),
        frontiers=dict(controller=asdict(joint.frontier),
            **{k: asdict(m.frontier) for k, m in joint.members.items()}),
        member_digests={k: tree_digest(m.payload) for k, m in joint.members.items()},
        raw_attempts=dict(session.registry.raw_attempts), raw_returns=dict(session.registry.raw_returns),
        policy_read_log=copy.deepcopy(session.registry.bank.read_log),
        calls={k: m.adapter.physical_calls for k, m in joint.members.items()},
        native_history=copy.deepcopy(joint.members["decision"].adapter.history),
        parameters=session.registry.parameter_digests())
    if len(canonical(value)) > MAX_RECORD_BYTES:
        raise ValueError("bounded one-case qualification observation")
    return value


def reject(label, call, session, directory, records, message=None):
    before = snapshot(session)
    error = None
    try:
        call()
    except (ValueError, TypeError, RuntimeError, KeyError) as caught:
        error = dict(type=type(caught).__name__, message=str(caught)[:1024])
    after = snapshot(session)
    passed = (error is not None and canonical(before) == canonical(after)
              and (message is None or message in error["message"]))
    row = dict(schema="hepta.pruned-integration-refusal.v1", label=label,
               passed=passed, error=error, before=before, after=after)
    # This is a fresh qualification file; the actual owner is not edited.
    write(Path(directory)/(label+".json"), canonical(row)+b"\n", raw=True,
          maximum=2*MAX_RECORD_BYTES+8192)
    records.append(row)
    if not passed:
        raise ValueError("original owner/cost/raw/native changed on refusal: "+label)
    return row


def prefix(session, label, proof, rows):
    value = session.value()
    receipt = session.owner.storage_receipt(session.run_id)
    plan = next(p for p in proof["plan_bounds"] if p["key"] == value["selected_key"])
    if (receipt["maximum_bytes"] != 4194304
            or receipt["retained_bytes"] != receipt["snapshot_bytes"] + receipt["unacknowledged_emission_bytes"]
            or receipt["retained_bytes"] > plan["maximum_retained_upper"]):
        raise ValueError("actual original retained ledger exceeds the saved per-plan bound")
    row = dict(label=label, receipt=receipt, maximum_retained_upper=plan["maximum_retained_upper"])
    rows.append(row)
    return row


def close_meter(meter, primary, directory):
    try:
        meter.close()
    except BaseException as secondary:
        # A cleanup error is retained separately and never replaces an earlier failure.
        preserve_failure(Path(directory)/"METER_CLEANUP_FAILED.json", secondary,
            {"primary": lambda: None if primary is None else
                {"type": type(primary).__name__, "message": str(primary)[:1024]}})
        if primary is None:
            raise
