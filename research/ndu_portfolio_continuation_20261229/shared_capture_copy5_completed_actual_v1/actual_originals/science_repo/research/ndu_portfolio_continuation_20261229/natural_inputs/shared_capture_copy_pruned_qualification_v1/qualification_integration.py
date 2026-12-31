"""Finite live-session qualification phases; Runtime supplies pinned assets and hard outer bounds."""
import copy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from durable_state_v1.budget_types import Cost, Frontier
from state_codec import tree_digest
from shared_capture_copy_catalog_qualification_v1.q_io import canonical, write, preserve_failure, bound_time
from shared_capture_copy_catalog_qualification_v1.q_meter import Meter, stage_costs
from shared_capture_copy_catalog_v1.copy_catalog import AXES, PaidQuery
from shared_capture_copy_retained_v1.retained_contract import canonical as storage_canonical
from shared_capture_copy_retained_v1.scope_readback import ProofScope
from shared_capture_copy_pruned_v1.pruned_contract import digest, witness_law
from shared_capture_copy_pruned_v1.pruned_cover import build_cover
from shared_capture_copy_pruned_v1.pruned_storage import assert_scope_current
from .qualification_records import snapshot, reject, prefix, close_meter


def _query(value):
    row = dict(value["query"])
    row["remaining"] = tuple(row["remaining"])
    return PaidQuery(**row)


def _payload(original, change, proof_change=None):
    value = json.loads(original["value_json"])
    proof = json.loads(original["storage_proof_json"])
    change(value)
    if proof_change is not None:
        proof_change(proof)
    result = copy.deepcopy(original)
    result.update(value_json=canonical(value).decode("utf-8"), value_digest=digest(value),
                  storage_proof_json=storage_canonical(proof).decode("utf-8"))
    return result


def saved_value_checks(session, directory, records):
    member = session.joint.members["decision"]
    original = copy.deepcopy(member.payload)
    def change_interval(value):
        key = value["evaluated_catalog_keys"][0]
        value["evaluated_generation_intervals_f64_bits"][key] = ["0000000000000000"] * 2
    changes = [
        ("old_value_schema", lambda v: v.update(schema="hepta.copy-catalog-value.v1"), None),
        ("missing_full_plan", lambda v: v["full_feasible_catalog_keys"].pop(), None),
        ("invented_omitted_interval", lambda v: v["evaluated_generation_intervals_f64_bits"].update(
            absent_video0=["0000000000000000"] * 2), None),
        ("altered_evaluated_interval", change_interval, None),
        ("unpriced_setup", lambda v: v.update(setup_fee_ticks=v["setup_fee_ticks"]-1), None),
        ("extra_native_group", lambda v: v["native_evidence"].append(copy.deepcopy(v["native_evidence"][0])), None),
        ("wrong_native_input", lambda v: v["native_evidence"][0].update(input_sha256="0"*64), None),
        ("cover_pair_changed", lambda v: v["dominance_cover_record"]["omitted"][0].update(mapped_key="copy_video4"), None),
        ("stored_law_changed", lambda v: v["dominance_cover_record"]["law_witness"].update(law_generation="0"*64), None),
        ("historical_epoch_changed", lambda v: None,
            lambda p: p["scope"]["local_frontiers"]["controller"].update(
                epoch=p["scope"]["local_frontiers"]["controller"]["epoch"]+1)),
        ("proof_claimed_as_permission", lambda v: None, lambda p: p.update(authority="ALLOW")),
        ("false_natural_optimality", lambda v: v.update(statistical_or_natural_global_optimality_claim=True), None),
    ]
    for label, change, proof_change in changes:
        bad = _payload(original, change, proof_change)
        if bad == original:
            raise ValueError("qualification mutation must change its actual source value")
        reject(label, lambda bad=bad: member.adapter.validate(bad), session, directory, records)
    for label, key, maximum in (("value_capacity", "value_json", 65536),
                                ("proof_capacity", "storage_proof_json", 16384)):
        bad = dict(original, **{key: " "*(maximum+1)})
        reject(label, lambda bad=bad: member.adapter.validate(bad), session, directory, records)
    # Deliberately reconstruct a mathematically valid cover around a forged historical batch digest.
    value = session.value()
    proof = json.loads(original["storage_proof_json"])
    value["query"]["admitted_batch_digest"] = "0"*64
    query = _query(value)
    value["query_sha256"] = query.identity()
    law = witness_law(value["dominance_cover_record"]["law_witness"], query)
    cover = build_cover(query, law, ProofScope(storage_canonical(proof["scope"])),
        original["storage_proof_json"], session.source_generation)
    value.update(dominance_cover_record=cover.record(), dominance_cover_sha256=cover.identity())
    bad = dict(original, value_json=canonical(value).decode(), value_digest=digest(value))
    reject("forged_historical_batch", lambda: member.adapter.validate(bad), session, directory,
           records, message="historical batch")
    return records


def paid_prefix(session, directory, deadline):
    """One actual setup/plan and two slots. Exactly one native invocation is permitted."""
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=False)
    records, prefixes = [], []
    meter = Meter(session, deadline, directory/"physical_entries")
    primary = None
    try:
        bound_time(deadline)
        reject("query_before_pending", session.joint.members["decision"].adapter._paid_query,
               session, directory, records)
        reject("plan_before_setup", session.plan, session, directory, records)
        session.setup()
        bound_time(deadline)
        session.plan()
        decision = session.joint.members["decision"]
        value = session.value()
        proof = json.loads(decision.payload["storage_proof_json"])
        batch = session.owner.inspect_batch(session.run_id, "pruned.plan")
        if (batch["outcome"] != "committed"
                or [(r["frontier"]["process_id"], r["action"]) for r in batch["tickets"]] !=
                    [("controller", "dispatch"), ("decision", "plan")]
                or session.joint.control["conditional_decision_state"] != decision.frontier.state_digest
                or session.joint.control["storage_proof_digest"] != value["storage_proof_sha256"]
                or value["native_successful_calls"] != 1
                or any(meter.totals().values())):
            raise ValueError("same actual two-member atomic plan commit, with one native and zero model entries")
        prefix(session, "committed-plan", proof, prefixes)
        saved_value_checks(session, directory, records)
        reject("repeat_paid_plan", session.plan, session, directory, records)
        historical = ProofScope(storage_canonical(proof["scope"]))
        reject("historical_scope_after_commit",
            lambda: assert_scope_current(_query(value), session.joint, historical),
            session, directory, records)
        for slot in (0, 1):
            bound_time(deadline)
            session.step()
            prefix(session, "slot-"+str(slot), proof, prefixes)
        current = snapshot(session)
        anchor = dict(schema="hepta.pruned-restore-anchor.v1",
            source_generation=session.source_generation, current=current,
            value_sha256=hashlib.sha256(decision.payload["value_json"].encode()).hexdigest(),
            proof_sha256=hashlib.sha256(decision.payload["storage_proof_json"].encode()).hexdigest(),
            physical_prefix=meter.totals(), prefixes=prefixes, refusal_count=len(records))
        if len(records) != 19 or session.joint.control["conditional_slot"] != 2:
            raise ValueError("fixed prefix qualification count and all selected raw initializers committed")
        write(directory/"RESTORE_ANCHOR.json", anchor)
        return anchor
    except BaseException as error:
        primary = error
        preserve_failure(directory/"FAILED.json", error,
            {"records": lambda: records, "prefixes": lambda: prefixes,
             "actual": lambda: snapshot(session), "physical": meter.totals})
        raise
    finally:
        close_meter(meter, primary, directory)


def restored_suffix(session, anchor, directory, deadline):
    """Use a freshly restored real session; this phase never constructs a factory or reads raw."""
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=False)
    records, prefixes = [], []
    meter = Meter(session, deadline, directory/"physical_entries")
    primary = None
    try:
        bound_time(deadline)
        joint, decision = session.joint, session.joint.members["decision"]
        old, current = anchor["current"], snapshot(session)
        if (session.factory is not None or decision.adapter.selector_factory is not None
                or decision.adapter.past_provider is not None or decision.adapter._completion is not None
                or any(joint.members[k].adapter.raw_provider is not None for k in ("image", "video"))
                or anchor["source_generation"] != session.source_generation
                or anchor["value_sha256"] != hashlib.sha256(decision.payload["value_json"].encode()).hexdigest()
                or anchor["proof_sha256"] != hashlib.sha256(decision.payload["storage_proof_json"].encode()).hexdigest()
                or current["retained"] != old["retained"]
                or current["owner"]["run"] != old["owner"]["run"]
                or any(current["frontiers"][k] != dict(row, epoch=row["epoch"]+1)
                       for k, row in old["frontiers"].items())
                or current["member_digests"] != old["member_digests"]):
            raise ValueError("complete real restore changes all epochs only; no transient planning prerequisite")
        value = session.value()
        proof = json.loads(decision.payload["storage_proof_json"])
        reject("restored_plan_no_retry", session.plan, session, directory, records)
        stale = Frontier(**old["frontiers"]["controller"])
        reject("stale_pre_restore_frontier", lambda: session.owner.admit_batch("rejected.pruned.stale",
            [(stale, "rejected.pruned.stale:controller", "wait", Cost())]), session, directory, records)
        reject("historical_scope_after_restore",
            lambda: assert_scope_current(_query(value), joint, ProofScope(storage_canonical(proof["scope"]))),
            session, directory, records)
        for slot in range(2, 8):
            bound_time(deadline)
            session.step()
            prefix(session, "slot-"+str(slot), proof, prefixes)
        from shared_capture_copy_pruned_v1 import pruned_dispatch
        pruned_dispatch.cleanup(joint, "pruned.cleanup")
        prefix(session, "cleanup", proof, prefixes)
        pruned_dispatch.close(joint, "pruned.close")
        prefix(session, "close", proof, prefixes)
        fees, fee_rows, reserved = stage_costs(session)
        total = {axis: anchor["physical_prefix"][axis]+meter.totals()[axis] for axis in AXES[:3]}
        if (fees != [row["fee_rate_ticks"] for row in value["selected_plan"]["steps"]]
                or tuple(reserved[axis] for axis in AXES) != tuple(value["selected_plan"]["physical_cost"])
                or any(total[axis] != reserved[axis] for axis in AXES[:3])
                or any(session.registry.raw_attempts.values()) or any(session.registry.raw_returns.values())
                or decision.adapter.attempts != 0 or decision.adapter.poisoned
                or decision.adapter._completion is not None
                or len(decision.adapter.history) != 1
                or decision.adapter.history[0]["action"] != "stop"
                or decision.adapter.history[0]["completed"] is not True
                or decision.adapter.history[0]["native_work_total"] is not None
                or any(k in decision.adapter.history[0] for k in
                       ("planning_attempt", "factory_history", "native_records", "selector_trace"))):
            raise ValueError("same actual stage tariff; zero restored raw/planner work")
        before = snapshot(session)
        replay = []
        selected = [("image", "pruned.slot.1:image")] + [
            ("video", "pruned.slot."+str(2*k+1)+":video") for k in range(value["selected_plan"]["video"])]
        for kind, operation in selected:
            first, second = joint.committed_emission(kind, operation), joint.committed_emission(kind, operation)
            if tree_digest(first) != tree_digest(second):
                raise ValueError("typed durable replay changed emission bits")
            replay.append(dict(kind=kind, operation_id=operation, state_digest=tree_digest(first)))
        if canonical(snapshot(session)) != canonical(before):
            raise ValueError("outbox replay changed owner, production counters or actual model parameters")
        session.verify_models_unchanged()
        report = dict(schema="hepta.pruned-integration-suffix.v1", passed=True,
            actual_native_calls=1, restored_native_calls=0, restored_raw_calls=0,
            restored_forward_calls=meter.totals()["neural_calls"], total_physical=total,
            total_reservations=reserved, stage_costs=fee_rows, replay=replay,
            prefixes=anchor["prefixes"]+prefixes, refusal_count=anchor["refusal_count"]+len(records),
            natural_calibration_proved=False, performance_advantage_required=False,
            restored_source_and_producer_metadata_observed=True)
        if report["refusal_count"] != 22:
            raise ValueError("fixed complete integration refusal count")
        write(directory/"INTEGRATION_RESULT.json", report)
        return report
    except BaseException as error:
        primary = error
        preserve_failure(directory/"FAILED.json", error,
            {"records": lambda: records, "prefixes": lambda: prefixes,
             "actual": lambda: snapshot(session), "physical": meter.totals})
        raise
    finally:
        close_meter(meter, primary, directory)


def charged_failure(session, directory):
    """A separate true owner: wrong admitted past is charged and cannot be retried."""
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=False)
    records = []
    try:
        decision = session.joint.members["decision"].adapter
        session.setup()
        decision.past_provider = lambda: b""
        error = None
        try:
            session.plan()
        except (ValueError, TypeError, RuntimeError) as caught:
            error = dict(type=type(caught).__name__, message=str(caught)[:1024])
        after = snapshot(session)
        run = after["owner"]["run"]
        batch = session.owner.inspect_batch(session.run_id, "pruned.plan")
        if (error is None or not session.joint.failed or not decision.poisoned
                or run["used_operations"] != 3 or run["remaining"] != run["initial"]
                or batch["outcome"] != "failed" or decision.attempts != 1
                or session.factory.history or any(after["calls"].values())):
            raise ValueError("original failed two-ticket planning reservation remains charged")
        reject("charged_plan_no_retry", session.plan, session, directory, records)
        requested = [("controller", session.joint.binding)] + [(k, m.binding) for k, m in session.joint.members.items()]
        reject("charged_restore_forbidden", lambda: session.owner.restore_portfolio(session.run_id, requested),
               session, directory, records)
        result = dict(schema="hepta.pruned-charged-failure.v1", passed=True, error=error,
                      actual=after, refusal_count=2, actual_native_calls=0, actual_model_calls=0)
        write(directory/"CHARGED_FAILURE_RESULT.json", result)
        return result

    except BaseException as failure:
        preserve_failure(directory/"FAILED.json", failure,
            {"records": lambda: records, "actual": lambda: snapshot(session)})
        raise
