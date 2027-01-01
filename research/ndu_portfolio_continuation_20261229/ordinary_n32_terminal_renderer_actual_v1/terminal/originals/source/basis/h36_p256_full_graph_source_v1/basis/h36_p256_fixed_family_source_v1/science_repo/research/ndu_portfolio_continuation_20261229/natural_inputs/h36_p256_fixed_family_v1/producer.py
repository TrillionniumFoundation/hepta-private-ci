"""Read-only P256 complete continuation family on the exact offline I/S owner."""
from dataclasses import dataclass
from four_modal_joint_v1 import four_contract as old
from .common import begin, entry, step, fail
from .graph_input import MAX_GRAPH_BYTES, read_inputs
from .numerics import enclose_policy
from .owner_observation import capture, require_current
from .policy import freeze_paths
from .selection import ActionValue, Target, encode, need, read_snapshot, select, sha
from .source_basis import verify_sources

MAX_ORIGINAL_BYTES = 8 * 1024 * 1024
MAX_ORIGINAL_FILES = 24


@dataclass(frozen=True)
class FamilyEvidence:
    snapshot: object
    target: object
    action_values: tuple
    decision: object
    originals: tuple
    source_generation: str
    work_snapshot: dict
    execution_permission: str = "DENY_ALL"
    calibration_error: object = None
    full_online_net_value: object = None


def _retain(trace, name, raw, maximum):
    trace["pending_original"] = (name, raw)
    need(type(raw) is bytes and 0 < len(raw) <= maximum, "ORIGINAL_BYTES_CAP_" + name)
    need(len(trace["originals"]) < MAX_ORIGINAL_FILES
         and all(key != name for key, _ in trace["originals"]), "UNIQUE_ORIGINAL_SET")
    need(trace["original_bytes"] + len(raw) <= MAX_ORIGINAL_BYTES, "ORIGINAL_TOTAL_CAP")
    trace["originals"].append((name, raw))
    trace["original_bytes"] += len(raw)
    trace["pending_original"] = None


def _target(view, snapshot, policies, values, source, originals):
    family = dict(schema="hepta.h36-is-explicit-path-family.v1",
        source_snapshot_digest=snapshot.digest,
        members=[dict(action=legal["action"], policy_digest=sha(value.policy_raw))
                 for legal, value in zip(view["legal_actions"], values)])
    family_digest = sha(encode(family, 65536))
    law = dict(schema="hepta.h36-is-declared-successful-law.v1",
        complete_path_family=family_digest, quality_digest=policies[0].quality_digest,
        condition="same frozen parameters and recorded I/S outputs; every service succeeds",
        stochastic_failure_calibrated=False, natural_future_law_covered=False)
    fee = dict(schema="hepta.h36-is-original-fee-clock.v1", scale=old.SCALE,
        horizon=36, from_slot=view["slot"], profile_words=old.profile_words(),
        graph_sha256=sha(originals["graph"]), setup_receipt_sha256=sha(originals["setup"]),
        past_same_owner_cost_history_sha256=sha(originals["history"]),
        timing="one old slot_fee per actual remaining slot; cleanup/close in terminal once",
        historical_setup_and_slot_fees_retained=True, historical_fees_redebited=False,
        recorded_quality_source_cost_rebased=False,
        extra_host_work_in_original_tariff=False)
    report = dict(schema="hepta.h36-is-p256-path-value-definition.v1",
        objective=view["run"]["objective"], quality_digest=policies[0].quality_digest,
        purpose="OFFLINE_REPLAY_SUPERVISION_ONLY", encoding="integer_over_2_power_256",
        full_terminal_domain=[-4, 0], actual_remaining_slots=36-view["slot"],
        original_plan_endpoint_use=False, full_policy_optimum_claim=False)
    target = Target(view["run"]["objective"], sha(encode(law, 65536)),
        sha(encode(fee, 65536)), sha(encode(report, 65536)), family_digest, source, 36)
    return target, dict(family=family, law=law, fee_clock=fee, report=report)


def evaluate_family(controller, *, expected_source_generation, work, trace):
    """Observe and select; never mutate the owner or call a decoder/native runner."""
    begin(work, trace, (controller, expected_source_generation))
    trace.update(originals=[], original_bytes=0, pending_original=None,
        capture_before={}, capture_after={}, policy_traces=[], values=[],
        solver_attempts=0, solver_returns=0, selection={})
    try:
        entry(work, trace)
        source_before = verify_sources(expected_source_generation, work, trace)
        _retain(trace, "source_before.json", source_before, 65536)
        snapshot = step(work, trace, "owner_capture_before",
            lambda: capture(controller, work=work, trace=trace["capture_before"]), 2*1024*1024)
        view = step(work, trace, "frozen_snapshot", lambda: read_snapshot(snapshot), 64)
        trace["snapshot"] = snapshot
        _retain(trace, "snapshot.json", snapshot.raw, 65536)
        owner_before = encode(trace["capture_before"]["owner_before"], 524288)
        _retain(trace, "owner_before.json", owner_before, 524288)
        graph, ids, plan, quality, originals = read_inputs(controller, view, work, trace)
        for name, maximum in (("graph", MAX_GRAPH_BYTES), ("plan", 2097152),
                              ("quality", 131072), ("objective", 65536), ("setup", 32768),
                              ("history", 655360)):
            _retain(trace, name + (".tsv" if name in ("graph", "plan") else ".json"),
                    originals[name], maximum)
        policies = freeze_paths(snapshot, view, graph, ids, plan, quality, work, trace)
        trace["policies"] = policies
        for index, policy in enumerate(policies):
            local = {}
            trace["policy_traces"].append(local)
            try:
                value = enclose_policy(policy, work=work, trace=local)
            finally:
                trace["solver_attempts"] = sum(x.get("solve_attempts", 0)
                                                for x in trace["policy_traces"])
                trace["solver_returns"] = sum(x.get("solve_returns", 0)
                                               for x in trace["policy_traces"])
            trace["values"].append(value)
            need(trace["solver_attempts"] <= 180, "FULL_FAMILY_CALL_CAP")
            _retain(trace, "policy_" + str(index) + ".json", value.policy_raw, 32768)
            _retain(trace, "numeric_" + str(index) + ".json", value.evidence_raw, 524288)
            work.check()
        values = tuple(trace["values"])
        source_after = verify_sources(expected_source_generation, work, trace)
        _retain(trace, "source_after.json", source_after, 65536)
        need(source_after == source_before, "SOURCE_CHANGED_DURING_EVALUATION")
        step(work, trace, "owner_capture_after",
            lambda: require_current(controller, snapshot, work=work,
                trace=trace["capture_after"]), 2*1024*1024)
        after_capture = trace["capture_after"]["capture"]
        owner_after = encode(after_capture["owner_after"], 524288)
        _retain(trace, "owner_after.json", owner_after, 524288)
        need(owner_after == owner_before and controller.quality.raw == originals["quality"]
             and controller.objective_raw == originals["objective"]
             and controller.input_raw == originals["graph"]
             and controller.joint.control["plan_tsv"].encode("ascii") == originals["plan"],
             "ORIGINALS_CHANGED_DURING_EVALUATION")
        target, definitions = step(work, trace, "family_definition",
            lambda: _target(view, snapshot, policies, values, expected_source_generation, originals),
            2*1024*1024)
        rows = step(work, trace, "action_value_rows", lambda: tuple(
            ActionValue(legal["action"], value.value.lo, value.value.hi,
                value.policy_raw, sha(value.evidence_raw))
            for legal, value in zip(view["legal_actions"], values)), 5*524288+65536)
        def record_bytes():
            record = dict(schema="hepta.h36-is-p256-fixed-family-producer.v1",
                definitions=definitions, source_generation=expected_source_generation,
                source_snapshot_digest=snapshot.digest,
                originals=[dict(name=name, bytes=len(raw), sha256=sha(raw))
                           for name, raw in trace["originals"]],
                actual_original_solve_attempts=trace["solver_attempts"],
                actual_original_solve_returns=trace["solver_returns"],
                each_call_reservation=200064, maximum_original_calls=180,
                new_model_calls=0, new_native_calls=0,
                actor_information="offline recorded I/S reconstruction targets and outputs",
                authority="DENY_ALL", full_host_cost=None, full_policy_regret=None,
                historical_owner_not_migrated=True, storage_admission_proven=False)
            return encode(record, 65536)
        producer_raw = step(work, trace, "producer_record", record_bytes,
                            MAX_ORIGINAL_BYTES+65536)
        _retain(trace, "producer.json", producer_raw, 65536)
        decision = step(work, trace, "selection_record", lambda: select(
            snapshot, target, rows, producer_raw, work=work, trace=trace["selection"]), 1048576)
        _retain(trace, "decision.json", decision.raw, 524288)
        def finish():
            result = FamilyEvidence(snapshot, target, rows, decision, tuple(trace["originals"]),
                                    expected_source_generation, work.snapshot())
            trace["provisional"] = result
            return result
        result = step(work, trace, "family_return", finish, 64)
        trace["returned"] = True
        return result
    except BaseException as error:
        fail(trace, error)
        raise
