"""Once-only source-pinned pure-kernel qualification. No scientific input or fit."""
import time
START = time.monotonic()
import sys
import json
import hashlib
import signal
import resource
import types
from fractions import Fraction as Q

INPUT_BYTES = 65115
INPUT_SHA256 = "4aa5cb855f2c894e2e637063e356aa72c6179979a02959d2afeadd08ef6b0052"
WORK_SECONDS = 45
FINAL_SECONDS = 55
MEMORY_BYTES = 536870912
OUTPUT_BYTES = 524288
OBSERVATION_BYTES_LIMIT = 393216
RESOURCE_AXES = ("encoder", "task_reader", "critic_reader", "control", "preference")
COUNTER_KEYS = ("encoder", "head", "router", "critic", "preference")
LIMIT = (4, 2, 24, 12, 2)
SERVICE_VECTOR = {
    "refine": (1, 0, 0, 0, 0), "head": (0, 1, 0, 0, 0),
    "router": (0, 0, 8, 4, 0), "critic": (0, 0, 8, 4, 0),
    "preference": (0, 0, 0, 0, 1),
}
WORK_KEYS = ("guards", "bounded_values", "flow_calls", "exp_terms",
             "conditional_atoms", "transitions", "selectors")
PHASE = "work"
CURRENT_ID = None
OBS = []
OBSERVATION_BYTES = 0
METERS = []
CALLS = {"clock": {}, "affine": {}}
PRODUCTS = {"completed_affine_products_from_returned_receipts": 0,
            "legal_affine_dots_from_returned_receipts": 0}
LOADS = []
RESULTS = []
FIRST_FAILURE = None
clock = None
affine = None
INPUTS = None
P_TABLE = None

class CaseFailure(Exception):
    pass

class WorkDeadline(Exception):
    pass

class ReceiptLimit(Exception):
    pass

def alarm_handler(signum, frame):
    raise WorkDeadline(PHASE + " deadline")

def budget():
    if PHASE == "work" and time.monotonic() - START >= WORK_SECONDS:
        raise WorkDeadline("45-second work deadline")

def normalize(value):
    if isinstance(value, Q):
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {str(k): normalize(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [normalize(v) for v in value]
    if value is None or type(value) in (str, bool, int, float):
        return value
    return {"unsupported_type": type(value).__name__}

def check(label, actual, expected):
    global OBSERVATION_BYTES
    budget()
    a, e = normalize(actual), normalize(expected)
    entry = {"label": label, "expected": e, "actual": a, "pass": a == e}
    OBS.append(entry)
    OBSERVATION_BYTES += len(json.dumps(entry, ensure_ascii=True, separators=(",", ":")))
    if OBSERVATION_BYTES > OBSERVATION_BYTES_LIMIT:
        raise ReceiptLimit("bounded observation receipt limit")
    if a != e:
        raise CaseFailure(label)

def reject(label, thunk, exception):
    try:
        thunk()
    except (WorkDeadline, ReceiptLimit):
        raise
    except Exception as error:
        check(label, type(error).__name__, exception.__name__)
        OBS[-1]["rejection_message"] = str(error)[:512]
        return
    check(label, "no exception", exception.__name__)

def rat(pair):
    return Q(int(pair[0]), int(pair[1]))

def rp(value):
    value = Q(value)
    return (value.numerator, value.denominator)

def ip(pair):
    return (int(pair[0]), int(pair[1]))

def raw_interval(value):
    return tuple(rat(x) for x in value)

def new_meter(label="main"):
    work = clock.meter()
    METERS.append((CURRENT_ID, label, work))
    return work

def invoke(family, name, *args, **kwargs):
    budget()
    counts = CALLS[family].setdefault(name, {"attempted": 0, "returned": 0, "raised": 0})
    counts["attempted"] += 1
    module = clock if family == "clock" else affine
    try:
        result = getattr(module, name)(*args, **kwargs)
    except BaseException:
        counts["raised"] += 1
        raise
    counts["returned"] += 1
    if family == "affine":
        receipts = [result] if name == "exact_value_gradient" else (
            [result["before"], result["after"]]
            if name == "verify_projected_rounded_candidate" else [])
        for receipt in receipts:
            PRODUCTS["completed_affine_products_from_returned_receipts"] += receipt["completed_affine_products"]
            PRODUCTS["legal_affine_dots_from_returned_receipts"] += receipt["legal_affine_dots"]
    return result

def C(name, *args, **kwargs):
    return invoke("clock", name, *args, **kwargs)

def A(name, *args, **kwargs):
    return invoke("affine", name, *args, **kwargs)

def work_summary(entries):
    total = {key: 0 for key in WORK_KEYS}
    total["max_bits"] = 0
    total["meter_count"] = len(entries)
    total["kernel_complete_true_count"] = 0
    total["first_errors"] = []
    for _, label, work in entries:
        for key in WORK_KEYS:
            total[key] += work[key]
        total["max_bits"] = max(total["max_bits"], work["max_bits"])
        total["kernel_complete_true_count"] += int(work["complete"])
        if work["first_error"] is not None:
            total["first_errors"].append({"meter": label, "error": work["first_error"]})
    return total

def pending_vector(item):
    if item is None:
        return None
    return (item["kind"], item["side"], item["start"], item["duration"],
            tuple(item["cost"]), tuple(item["held_p"]))

def snapshot(state):
    # Capture values, not mutable aliases, before invoking another transition.
    return (state["t"], tuple(state["history"]), tuple(state["true_p"]), tuple(state["p_hat"]), state["p_hat_at"],
            tuple(state["used"]), tuple(state["held"]), tuple(state["remaining"]),
            tuple(state["counts"][key] for key in COUNTER_KEYS),
            state["paid_mask"], state["completed_mask"], tuple(state["outputs"]),
            state["status"], state["reason"], state["first_error"],
            tuple(tuple(operation) for operation in state["queue"]),
            pending_vector(state["pending"]),
            None if state["scores"] is None else tuple(state["scores"]), state["select_scope"])

def expected_state(events, queue, status, reason=None, first_error=None,
                   pending=None, scores=None, scope=None):
    # Closed accounting from a fixed event prefix, not the candidate transition code.
    attempted = list(events)
    if pending is not None:
        attempted.append({"kind": pending[0], "side": pending[1], "outcome": "pending",
                          "settled": False, "payload": None})
    counts = {"encoder": 2, "head": 0, "router": 0, "critic": 0, "preference": 0}
    used, held = [2, 0, 0, 0, 0], [0] * 5
    paid, completed = 0, 0
    outputs = [None, None]
    history, p_hat, p_hat_at = (), (0, 0), 0
    for index, event in enumerate(attempted):
        kind, side = event["kind"], event["side"]
        counts["encoder" if kind == "refine" else kind] += 1
        destination = used if event["settled"] else held
        for axis, cost in enumerate(SERVICE_VECTOR[kind]):
            destination[axis] += cost
        if kind == "head":
            paid |= 1 << side
        if event["outcome"] == "success":
            if kind == "refine":
                history += (side,)
            elif kind == "preference":
                p_hat, p_hat_at = P_TABLE[history], index + 1
            elif kind == "head":
                completed |= 1 << side
                outputs[side] = event["payload"]
    remaining = [limit - used[i] - held[i] for i, limit in enumerate(LIMIT)]
    pending_fields = None
    if pending is not None:
        kind, side = pending
        pending_fields = (kind, side, len(events), 1, SERVICE_VECTOR[kind], P_TABLE[history])
    return (len(events), history, P_TABLE[history], p_hat, p_hat_at, used, held, remaining,
            tuple(counts[key] for key in COUNTER_KEYS), paid, completed, outputs,
            status, reason, first_error, queue, pending_fields, scores, scope)

def forced_scores(action):
    values = [-(1 << 32)] * 4
    values[action] = 0
    return tuple(values)

def terminal_expectation(events):
    counts = {"encoder": 2, "head": 0, "router": 0, "critic": 0, "preference": 0}
    paid, completed = 0, 0
    for event in events:
        key = "encoder" if event["kind"] == "refine" else event["kind"]
        counts[key] += 1
        if event["kind"] == "head":
            paid |= 1 << event["side"]
            if event["outcome"] == "success":
                completed |= 1 << event["side"]
    errors = tuple(0 if completed & (1 << side) else 1 for side in (0, 1))
    cost = Q(counts["encoder"], 32) + Q(counts["head"], 1024)
    cost += Q(counts["router"] + counts["critic"] + counts["preference"], 4096)
    return {"utility": -sum(errors) - cost, "risk": errors, "cost": cost,
            "completed_mask": completed, "paid_mask": paid}

def walk(case, fail_index=None, settlement=None, stop_at_selection=False, last_scores=None):
    work = new_meter("phase")
    state = C("new_state", work, dict(P_TABLE), case["program"],
              tuple(case["route"]), case["end"])
    blocks = case["blocks"]
    first_queue = [tuple(v) for v in blocks[0]["services"]]
