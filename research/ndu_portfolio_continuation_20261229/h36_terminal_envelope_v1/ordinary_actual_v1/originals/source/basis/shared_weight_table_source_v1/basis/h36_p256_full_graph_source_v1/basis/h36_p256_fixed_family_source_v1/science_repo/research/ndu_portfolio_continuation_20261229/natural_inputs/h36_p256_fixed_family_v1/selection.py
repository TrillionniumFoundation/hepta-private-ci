"""Explicit I/S offline M4 family records; old v2 and actual dispatch remain unchanged."""
from dataclasses import dataclass
import base64
import hashlib
import json

VERSION = "hepta.h36-is-p256-fixed-family-selection.v1"
SCALE = 1 << 256
MAX_SNAPSHOT = 65_536
MAX_SOURCE = 65_536
MAX_POLICY = 32_768
MAX_RECORD = 524_288


def need(condition, code):
    if not condition:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    need(type(value) is str and len(value) == 64
         and all(x in "0123456789abcdef" for x in value), "DIGEST")
    return value


def integer(value, low, high, code):
    need(type(value) is int and low <= value <= high, code)
    return value


def encode(value, limit):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True, allow_nan=False).encode("ascii")
    need(len(raw) <= limit, "RECORD_CAP_UNSUPPORTED")
    return raw


def decode(raw, limit):
    need(type(raw) is bytes and 0 < len(raw) <= limit, "BYTE_CAP")
    value = json.loads(raw.decode("ascii"))
    need(encode(value, limit) == raw, "NONCANONICAL_RECORD")
    return value


@dataclass(frozen=True)
class Snapshot:
    raw: bytes
    digest: str


@dataclass(frozen=True)
class ActionValue:
    action: str
    lower: int
    upper: int
    lower_policy: bytes
    fixed_continuation_evidence_digest: str


@dataclass(frozen=True)
class Target:
    objective_digest: str
    law_digest: str
    fee_clock_digest: str
    report_definition_digest: str
    frozen_continuation_family_digest: str
    producer_source_digest: str
    horizon_slots: int


@dataclass(frozen=True)
class Decision:
    raw: bytes
    digest: str


def read_snapshot(snapshot):
    from four_modal_joint_v1 import four_contract as contract
    need(type(snapshot) is Snapshot, "SNAPSHOT_TYPE")
    need(type(snapshot.raw) is bytes and 0 < len(snapshot.raw) <= MAX_SNAPSHOT
         and sha(snapshot.raw) == digest(snapshot.digest), "SNAPSHOT_IDENTITY")
    value = decode(snapshot.raw, MAX_SNAPSHOT)
    need(set(value) == {"schema", "source_profile", "run", "frontiers",
         "bindings", "storage", "slot", "progress", "tail_mode",
         "model_generation", "resource_digest", "request_support_digest",
         "owner_input_digest", "owner_plan_digest", "owner_readback_digest",
         "legal_actions"}, "SNAPSHOT_FIELDS")
    need(value["schema"] == VERSION, "SNAPSHOT_VERSION")
    integer(value["slot"], 0, 35, "SLOT")
    need(type(value["tail_mode"]) is bool, "TAIL_TYPE")
    p = contract.progress(value["progress"])
    need(value["source_profile"] == "hepta.h36-is-content-offline-replay.v1",
         "EXACT_OFFLINE_IS_SOURCE_PROFILE")
    names = ("controller", *contract.KINDS)
    run = value["run"]
    need(type(run) is dict and set(run) == {"run_id", "objective", "initial",
         "remaining", "maximum_operations", "used_operations"}, "RUN_FIELDS")
    need(type(run["run_id"]) is str and 1 <= len(run["run_id"]) <= 96
         and all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.:-"
                 for c in run["run_id"]), "RUN_ID")
    digest(run["objective"])
    need(type(run["maximum_operations"]) is int and run["maximum_operations"] == 80
         and type(run["used_operations"]) is int
         and run["used_operations"] == 1 + value["slot"] + sum(p), "READY_OWNER_OPS")
    for key, expected in (("initial", contract.FULL_PHYSICAL_COST),
                          ("remaining", contract.remaining(p, contract.FULL_PHYSICAL_COST))):
        need(encode(run[key], MAX_SNAPSHOT) ==
             encode(dict(zip(contract.AXES, expected)), MAX_SNAPSHOT), "OWNER_BALANCE")
    for name in ("model_generation", "resource_digest", "request_support_digest",
                 "owner_input_digest", "owner_plan_digest", "owner_readback_digest"):
        digest(value[name])
    need(type(value["frontiers"]) is dict and type(value["bindings"]) is dict
         and set(value["frontiers"]) == set(names)
         and set(value["bindings"]) == set(names), "ALL_FIVE_MEMBERS")
    for name in names:
        frontier, binding = value["frontiers"][name], value["bindings"][name]
        need(type(frontier) is dict and set(frontier) ==
             {"run_id", "process_id", "epoch", "revision", "state_digest"},
             "FRONTIER_FIELDS")
        need(frontier["run_id"] == run["run_id"] and frontier["process_id"] == name,
             "FRONTIER_RUN_MEMBER")
        integer(frontier["epoch"], 0, (1 << 63)-1, "FRONTIER_EPOCH")
        integer(frontier["revision"], 0, 80, "FRONTIER_REVISION")
        need(frontier["revision"] == (1+value["slot"] if name == "controller"
             else p[contract.KINDS.index(name)]), "FRONTIER_PROGRESS")
        digest(frontier["state_digest"])
        need(type(binding) is dict and set(binding) ==
             {"model_generation", "objective_digest", "legal_actions_digest",
              "support_digest", "resource_profile_digest"}, "BINDING_FIELDS")
        for item in binding.values():
            digest(item)
        need(binding["model_generation"] == value["model_generation"]
             and binding["objective_digest"] == run["objective"]
             and binding["resource_profile_digest"] == value["resource_digest"],
             "COMMON_OWNER_BINDINGS")
    storage = value["storage"]
    need(type(storage) is dict and set(storage) == {"maximum_bytes", "retained_bytes",
         "snapshot_bytes", "unacknowledged_emission_bytes",
         "physical_database_size_is_not_retained_payload_bytes"}, "STORAGE_FIELDS")
    for name in ("maximum_bytes", "retained_bytes", "snapshot_bytes",
                 "unacknowledged_emission_bytes"):
        integer(storage[name], 0, 64*1024*1024, "STORAGE_INTEGER")
    need(storage["maximum_bytes"] == 64*1024*1024
         and storage["retained_bytes"] <= storage["maximum_bytes"]
         and storage["snapshot_bytes"] + storage["unacknowledged_emission_bytes"] ==
             storage["retained_bytes"]
         and storage["physical_database_size_is_not_retained_payload_bytes"] is True,
         "STORAGE_LEDGER")
    legal = contract.ndu_legal_actions(value["slot"], p,
                                      contract.FULL_PHYSICAL_COST, value["tail_mode"])
    expected = []
    for label, after in legal:
        tail = label == "wait"
        expected.append(dict(action="TAIL" if tail else label,
            progress_after=list(after), quote=dict(zip(contract.AXES,
                contract.NEXT_COST[label])), slot_fee_ticks=contract.slot_fee(p, label),
            tail_after=tail, tail_remaining=36-value["slot"]-1 if tail else 0))
    need(encode(value["legal_actions"], MAX_SNAPSHOT) == encode(expected, MAX_SNAPSHOT),
         "COMPLETE_ORDERED_LEGAL_SET")
    return value


def _step(work, trace, kind, function):
    trace["attempted"].append(kind)
    work.take("four_selection." + kind)
    value = function()
    trace["last_completed"] = kind
    trace["last_result"] = value
    work.check()
    return value

def _pick(snapshot, target, values, producer_record, work, trace):
    view = _step(work, trace, "snapshot", lambda: read_snapshot(snapshot))
    need(type(target) is Target, "TARGET_TYPE")
    need(set(vars(target)) == set(Target.__dataclass_fields__), "TARGET_FIELDS")
    target_data = {name: digest(value) for name, value in vars(target).items()
                   if name != "horizon_slots"}
    need(type(target.horizon_slots) is int and target.horizon_slots == 36,
         "SAME_FIXED_H36_HORIZON")
    target_data["horizon_slots"] = target.horizon_slots
    need(target.objective_digest == view["run"]["objective"],
         "OBJECTIVE_REBIND_REQUIRED")
    need(type(values) is tuple and len(values) == len(view["legal_actions"]),
         "ALL_LEGAL_ACTION_INTERVALS_REQUIRED")
    need(type(producer_record) is bytes and 0 < len(producer_record) <= MAX_SOURCE,
         "COMPLETE_PRODUCER_RECORD_REQUIRED")
    rows = []
    for position, (value, legal) in enumerate(zip(values, view["legal_actions"])):
        def one(value=value, legal=legal):
            need(type(value) is ActionValue and value.action == legal["action"],
                 "ACTION_ORDER_OR_COVERAGE")
            lo = integer(value.lower, -4 * SCALE, 0, "P256_LOWER")
            hi = integer(value.upper, lo, 0, "P256_UPPER")
            need(type(value.lower_policy) is bytes
                 and 0 < len(value.lower_policy) <= MAX_POLICY,
                 "WHOLE_LOWER_POLICY_REQUIRED")
            row = dict(action=value.action, lower=lo, upper=hi,
                lower_policy_b64=base64.b64encode(value.lower_policy).decode("ascii"),
                lower_policy_digest=sha(value.lower_policy),
                fixed_continuation_evidence_digest=digest(value.fixed_continuation_evidence_digest))
            trace["validated_rows"].append(row)
            return row
        rows.append(_step(work, trace, "action_" + str(position), one))
    selected = max(range(len(rows)), key=lambda index: rows[index]["lower"])
    lower, upper = rows[selected]["lower"], max(row["upper"] for row in rows)
    need(upper >= lower, "REVERSED_COMPLETE_BOUNDS")
    record = dict(schema=VERSION, source_snapshot=view,
        source_snapshot_digest=snapshot.digest, target=target_data,
        interval_encoding="signed_integer_over_2_power_256",
        bound=4, actions=rows, selected_index=selected,
        selected_action=rows[selected]["action"],
        selected_whole_policy_digest=rows[selected]["lower_policy_digest"],
        selected_policy_lower=lower, frozen_family_upper=upper,
        conditional_frozen_family_gap=upper-lower,
        producer_record_b64=base64.b64encode(producer_record).decode("ascii"),
        producer_record_digest=sha(producer_record),
        scope="ONE_FROZEN_CONTINUATION_PER_LEGAL_FIRST_ACTION",
        target_matches_owner_objective=(
            target.objective_digest == view["run"]["objective"]),
        execution_permission="DENY_ALL", global_policy_gap=None,
        physical_regret_bound=None, continuation_from_slot=view["slot"],
        calibration_error=None, full_host_cost=None,
        storage_admission_proven=False)
    raw = _step(work, trace, "encode", lambda: encode(record, MAX_RECORD))
    result = Decision(raw, sha(raw))
    trace["provisional"] = result
    _step(work, trace, "final", lambda: None)
    return result


def select(snapshot, target, values, producer_record, *, work, trace):
    """Bounds concern the same frozen policy per row, never the full policy optimum."""
    need(type(trace) is dict and not trace, "FRESH_CALLER_TRACE")
    trace.update(work=work, attempted=[], validated_rows=[], last_completed=None,
                 provisional=None, returned=False, primary=None,
                 primary_traceback=None, inputs=(snapshot, target, values, producer_record))
    try:
        need(all(callable(getattr(work, name, None))
                 for name in ("take", "check")), "CALLER_WORK_REQUIRED")
        work.check()
        result = _pick(snapshot, target, values, producer_record, work, trace)
        trace["returned"] = True
        return result
    except BaseException as exc:
        trace["primary"], trace["primary_traceback"] = exc, exc.__traceback__
        raise


def replay(decision, *, work, trace):
    """Check one historical record; never substitute a restored management epoch."""
    need(type(trace) is dict and not trace, "FRESH_CALLER_TRACE")
    trace.update(work=work, stage="decode", selection={}, returned=False,
                 primary=None, primary_traceback=None, source=decision)
    try:
        work.take("four_selection.replay_decode")
        need(type(decision) is Decision, "DECISION_TYPE")
        need(type(decision.raw) is bytes and len(decision.raw) <= MAX_RECORD,
             "DECISION_CAP")
        need(sha(decision.raw) == digest(decision.digest), "DECISION_IDENTITY")
        row = decode(decision.raw, MAX_RECORD)
        need(row.get("schema") == VERSION and type(row.get("actions")) is list
             and 1 <= len(row["actions"]) <= 5, "DECISION_VERSION")
        raw = encode(row["source_snapshot"], MAX_SNAPSHOT)
        snapshot = Snapshot(raw, row["source_snapshot_digest"])
        target = Target(**row["target"])
        values = tuple(ActionValue(item["action"], item["lower"], item["upper"],
            base64.b64decode(item["lower_policy_b64"], validate=True),
            item["fixed_continuation_evidence_digest"]) for item in row["actions"])
        source = base64.b64decode(row["producer_record_b64"], validate=True)
        trace["stage"] = "selection"
        result = select(snapshot, target, values, source, work=work,
                        trace=trace["selection"])
        need(result == decision, "HISTORICAL_REPLAY_MISMATCH")
        trace["provisional"] = result
        work.check()
        trace["returned"], trace["stage"] = True, "returned"
        return result
    except BaseException as exc:
        trace["primary"], trace["primary_traceback"] = exc, exc.__traceback__
        raise
