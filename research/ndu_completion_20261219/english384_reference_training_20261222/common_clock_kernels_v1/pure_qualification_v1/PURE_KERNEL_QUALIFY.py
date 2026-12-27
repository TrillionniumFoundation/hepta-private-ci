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
    initial_reason = "abstain" if not first_queue else None
    initial_status = "terminal" if not first_queue else "ready"
    events = []
    check("initial state", snapshot(state),
          expected_state(events, first_queue, initial_status, initial_reason))
    service_index = 0
    for block_index, block in enumerate(blocks):
        services = [tuple(v) for v in block["services"]]
        for position, (kind, side) in enumerate(services):
            tail = services[position:]
            original = snapshot(state)
            running = C("start_next", work, state)
            check("launch preserves prior value", snapshot(state), original)
            check("launch %d %s" % (service_index, kind), snapshot(running),
                  expected_state(events, tail, "pending", pending=(kind, side)))
            if service_index == fail_index:
                failed = C("finish_failure", work, running, case["fault_code"], settlement)
                events.append({"kind": kind, "side": side, "outcome": "failure",
                               "settled": settlement, "payload": None})
                status = "terminal" if settlement else "failed_unsettled"
                check("fault settlement state", snapshot(failed),
                      expected_state(events, [], status, "service_failure", case["fault_code"]))
                if settlement:
                    expected = terminal_expectation(events)
                    errors = tuple(0 if expected["completed_mask"] & (1 << a) else None for a in (0, 1))
                    check("known fault terminal", C("terminal_reference", work, failed, errors), expected)
                    if kind == "head" and side == 1:
                        exact = Q(-577, 512) if case["program"] == "fixed" else Q(-4621, 4096)
                        check("independent second-head fee fixture", expected["utility"], exact)
                else:
                    reject("unknown settlement has no terminal assessment",
                           lambda: C("terminal_reference", work, failed, (0, None)),
                           clock.Rejected)
                return failed, events, work
            if kind in ("router", "critic"):
                result = (tuple(last_scores) if stop_at_selection and block_index == len(blocks) - 1
                          else forced_scores(block["choice"]))
            elif kind == "head":
                result = side
            else:
                result = None
            state = C("finish_success", work, running, result)
            events.append({"kind": kind, "side": side, "outcome": "success",
                           "settled": True, "payload": result})
            after_queue = services[position + 1:]
            if kind in ("router", "critic"):
                status, reason = "select", None
                scope = "root" if kind == "router" else "child"
                scores = result
            elif kind == "head" and side == 1:
                status, reason, scope, scores = "terminal", "delivered_pair", None, None
            elif not after_queue:
                status, reason, scope, scores = "terminal", "abstain", None, None
            else:
                status, reason, scope, scores = "ready", None, None, None
            check("return %d %s" % (service_index, kind), snapshot(state),
                  expected_state(events, after_queue, status, reason, scores=scores, scope=scope))
            service_index += 1
        if block["choice"] is not None:
            if stop_at_selection and block_index == len(blocks) - 1:
                return state, events, work
            choice = block["choice"]
            check("selected declared action", C("selected_action", work, state), choice)
            state = C("commit_selection", work, state)
            next_queue = ([tuple(v) for v in blocks[block_index + 1]["services"]]
                          if block_index + 1 < len(blocks) else [])
            status, reason = ("terminal", "abstain") if choice == 3 else ("ready", None)
            check("choice successor", snapshot(state), expected_state(events, next_queue, status, reason))
    check("declared terminal reason", state["reason"], case["terminal_reason"])
    expected = terminal_expectation(events)
    errors = tuple(0 if expected["completed_mask"] & (1 << a) else None for a in (0, 1))
    check("terminal reference", C("terminal_reference", work, state, errors), expected)
    if case["program"] == "fixed" and case["route"] == [0, 1] and case["end"] == "emit":
        check("cheap LR analytic cost", expected["utility"], Q(-65, 512))
    if case["id"] == "R4.queried_compiled_lr":
        check("charged compiled analytic cost", expected["utility"], Q(-521, 4096))
    if case["id"] in ("R4.queried_both01_emit", "R4.queried_both10_emit"):
        check("full queried analytic cost", expected["utility"], Q(-525, 4096))
    return state, events, work

def select_fixture(depth=0, scores=None):
    blocks = [{"services": [["router", None]], "choice": 1}]
    if depth >= 1:
        blocks.append({"services": [["refine", 0], ["preference", None], ["critic", None]], "choice": 2})
    if depth >= 2:
        blocks.append({"services": [["refine", 1], ["preference", None], ["critic", None]], "choice": 0})
    case = {"id": "selector-prefix", "program": "queried", "route": [], "end": "emit", "blocks": blocks}
    return walk(case, stop_at_selection=True, last_scores=scores or forced_scores(0))


def test_outward(case):
    work = new_meter()
    got = C("outward", work, raw_interval(case["value"]))
    check("Q96 outward endpoints", got, raw_interval(case["expected"]))
    value = rat(case["value"][0])
    check("point enclosed", got[0] <= value <= got[1], True)
    check("at most one grid cell", got[1] - got[0] <= Q(1, 1 << 96), True)

def test_exponential(case):
    work = new_meter()
    got = C("exp_enclosure", work, rat(case["argument"]))
    check("independent closed-polynomial exponential fixture", got, raw_interval(case["expected"]))
    check("strict remainder bound", got[1] - got[0] < Q(1, 1 << 192), True)
    check("positive exponential box", 1 <= got[0] <= got[1] < 3, True)
    check("all 48 terms counted", work["exp_terms"], 48)

def test_flow(case):
    work = new_meter()
    got = C("flow", work, tuple(case["p"]), case["duration"], raw_interval(case["value"]))
    check("independent frozen flow enclosure", got, raw_interval(case["expected"]))
    check("one flow counted", work["flow_calls"], 1)
    check("48 terms counted", work["exp_terms"], 48)

def test_algebra(case):
    work = new_meter()
    fixture = case["fixture"]
    if fixture == "mobius":
        value = C("mobius", work, Q(3, 2), C("mobius", work, Q(5, 4), Q(-1)))
        check("semigroup analytic value", value, Q(-20, 13))
        check("inverse analytic value",
              C("mobius", work, Q(2, 3), C("mobius", work, Q(3, 2), Q(-1))), Q(-1))
        for endpoint in (Q(-4), Q(0)):
            check("endpoint fixed", C("mobius", work, Q(3, 2), endpoint), endpoint)
        check("secant unequal points", C("mobius_secant", work, Q(3, 2), Q(-1), Q(-11, 10)), Q(320, 273))
        check("secant coincident points", C("mobius_secant", work, Q(3, 2), Q(-1), Q(-1)), Q(32, 27))
    elif fixture == "filtration":
        children = [(1, (Q(0), Q(0))), (1, (Q(-2), Q(-2)))]
        check("same-law conditional mean", C("conditional_mean", work, children), (Q(-1), Q(-1)))
        check("late backup keeps flow after expectation",
              C("late_backup", work, (0, 0), 1, children), raw_interval(case["late_expected"]))
        early = (C("mobius", work, Q(3, 2), Q(0)) + C("mobius", work, Q(3, 2), Q(-2))) / 2
        late = C("mobius", work, Q(3, 2), Q(-1))
        check("exact early-late gap", early - late, Q(2, 15))
        # Atomic values are a fixed algebraic contrast, not execution of the old atomic module.
        atomic_early, atomic_late = Q(-33, 32), Q(-67, 64)
        check("declared atomic contrast", atomic_early - atomic_late, Q(1, 64))
        check("multiplicity mean", C("conditional_mean", work, [(1, (Q(-1), Q(-1))), (3, (Q(-3), Q(-3)))]),
              (Q(-5, 2), Q(-5, 2)))
    elif fixture == "prefix":
        gain = (C("mobius", work, Q(3, 2), Q(-11, 10)) - C("mobius", work, Q(3, 2), Q(-1))
                + C("mobius", work, Q(3, 2), Q(-289, 100)) - C("mobius", work, Q(3, 2), Q(-3))) / 2
        check("post-prefix unweighted mean", (Q(-11, 10) + 1 + Q(-289, 100) + 3) / 2, Q(1, 200))
        check("transported mean changes sign", gain, Q(-160, 11011))
    elif fixture == "maximum":
        check("maximum enclosure",
              C("maximum_enclosure", work, [(Q(-3), Q(-1)), (Q(-2), Q(-3, 2)), (Q(-4), Q(-2))]),
              (Q(-2), Q(-1)))

def test_path(case):
    walk(case)

def test_fault(case):
    walk(case, fail_index=case["fail_index"], settlement=case["settlement_complete"])

def test_selector(case):
    fixture = case["fixture"]
    if fixture == "before_return":
        work = new_meter()
        state = C("new_state", work, dict(P_TABLE), "queried")
        reject("no free selection at ready root", lambda: C("commit_selection", work, state), clock.Rejected)
        pending = C("start_next", work, state)
        reject("no selection from pending query", lambda: C("selected_action", work, pending), clock.Rejected)
        return
    if fixture == "illegal_scores":
        state, _, work = select_fixture(2, (0, 4 * (1 << 32), 4 * (1 << 32), -(1 << 32)))
        check("illegal scores excluded", C("selected_action", work, state), 0)
        return
    if fixture == "tie_with_abstain":
        scores, expected = (0, -(1 << 32), -(1 << 32), 0), 3
    elif fixture == "tie_without_abstain":
        scores, expected = (0, 0, -(1 << 32), -(1 << 32)), 3
    else:
        scores, expected = forced_scores(0), 0
    state, _, work = select_fixture(0, scores)
    check("selector result", C("selected_action", work, state), expected)
    if fixture == "consumed_successor":
        successor = C("commit_selection", work, state)
        reject("successor has consumed ticket", lambda: C("commit_selection", work, successor), clock.Rejected)
        check("pure parent remains a reviewable branch value", state["status"], "select")

def fixed_ready(work, route=(), end="emit"):
    return C("new_state", work, dict(P_TABLE), "fixed", tuple(route), end)

def succeeded(work, state, result=None):
    return C("finish_success", work, C("start_next", work, state), result)

def test_clock_negative(case):
    work = new_meter("negative")
    fixture = case["fixture"]
    if fixture == "interval_outside":
        thunk = lambda: C("interval", work, (Q(-5), Q(0)))
    elif fixture == "p_outside":
        thunk = lambda: C("coefficient", work, ((1 << 32) + 1, 0))
    elif fixture == "duration10":
        thunk = lambda: C("flow", work, (0, 0), 10, (Q(-1), Q(-1)))
    elif fixture == "duration_bool":
        thunk = lambda: C("flow", work, (0, 0), True, (Q(-1), Q(-1)))
    elif fixture == "conditional_empty":
        thunk = lambda: C("conditional_mean", work, [])
    elif fixture == "conditional_total65":
        thunk = lambda: C("conditional_mean", work, [(64, (Q(-1), Q(-1))), (1, (Q(-1), Q(-1)))])
    elif fixture == "maximum5":
        thunk = lambda: C("maximum_enclosure", work, [(Q(-1), Q(-1))] * 5)
    elif fixture == "deadline_launch":
        state = fixed_ready(work, (0, 1))
        state["t"] = 9
        thunk = lambda: C("start_next", work, state)
    elif fixture == "fourth_query":
        state, _, work = select_fixture(2)
        state = C("copy_state", state)
        state.update(status="ready", scores=None, select_scope=None, queue=[("critic", None)])
        thunk = lambda: C("start_next", work, state)
    elif fixture == "repeat_refine":
        state = succeeded(work, fixed_ready(work, (0, 1)))
        state["queue"][0] = ("refine", 0)
        thunk = lambda: C("start_next", work, state)
    elif fixture == "repeat_head":
        state = succeeded(work, fixed_ready(work), 0)
        state["queue"][0] = ("head", 0)
        thunk = lambda: C("start_next", work, state)
    elif fixture == "held_mismatch":
        state = C("start_next", work, fixed_ready(work, (0,)))
        state["pending"]["cost"] = (2, 0, 0, 0, 0)
        thunk = lambda: C("finish_success", work, state)
    elif fixture == "bad_head_result":
        state = C("start_next", work, fixed_ready(work))
        thunk = lambda: C("finish_success", work, state, 2)
    elif fixture == "bad_query_result":
        state = C("start_next", work, C("new_state", work, dict(P_TABLE), "queried"))
        thunk = lambda: C("finish_success", work, state, (0, 0, 0, 4 * (1 << 32) + 1))
    elif fixture == "bad_primitive_result":
        state = C("start_next", work, fixed_ready(work, (0,)))
        thunk = lambda: C("finish_success", work, state, 0)
    elif fixture == "bad_settlement_fact":
        state = C("start_next", work, fixed_ready(work))
        thunk = lambda: C("finish_failure", work, state, "fixture", 1)
    elif fixture == "missing_completed_error":
        state = succeeded(work, fixed_ready(work), 0)
        state = succeeded(work, state, 1)
        thunk = lambda: C("terminal_reference", work, state, (None, 0))
    elif fixture == "invented_missing_error":
        state = fixed_ready(work, (), "abstain")
        thunk = lambda: C("terminal_reference", work, state, (0, None))
    else:
        raise CaseFailure("unknown fixed negative fixture")
    reject(fixture, thunk, clock.Rejected)

def test_offline_mask(case):
    work = new_meter("offline-algebra-only")
    state = fixed_ready(work, (), "abstain")
    state.update(t=1, paid_mask=2, completed_mask=2, outputs=[None, 1],
                 reason="offline_right_only_fixture")
    state["used"][1] = 1
    state["remaining"][1] = 1
    state["counts"]["head"] = 1
    check("right-only terminal algebra, not a reachable path",
          C("terminal_reference", work, state, (None, 0)),
          {"utility": Q(-1089, 1024), "risk": (1, 0), "cost": Q(65, 1024),
           "completed_mask": 2, "paid_mask": 2})


def product_profile(d=1, radius=Q(4), bias=Q(1)):
    return {"blocks": (("l2", tuple(range(d)), rp(radius)),),
            "bias_box": (rp(-bias), rp(bias))}

def problem(d=1, ridge=Q(0), profile=None, features=None, masks=None, targets=None):
    if features is None:
        features = ((1 << 24,) * d,)
    features = tuple(tuple(row) for row in features)
    if masks is None:
        masks = tuple((True,) * 4 for _ in features)
    masks = tuple(tuple(row) for row in masks)
    if targets is None:
        targets = tuple(tuple((0, 1) if active else None for active in row) for row in masks)
    targets = tuple(tuple(row) for row in targets)
    return A("prepare", features, targets, masks, rp(ridge),
             profile if profile is not None else product_profile(d))

def theta_columns(columns):
    return tuple(tuple(rp(v) for v in column) for column in columns)

def uniform_theta(weight, bias, d=1):
    return theta_columns([([Q(weight)] * d) + [Q(bias)] for _ in range(4)])

def test_dyadic(case):
    raw = ip(case["pair"])
    if case["accept"]:
        check("finite binary64 dyadic accepted", A("binary64_dyadic", raw), rat(case["expected"]))
    else:
        reject("invalid binary64 pair rejected", lambda: A("binary64_dyadic", raw), affine.Invalid)

def test_prepare_negative(case):
    fixture = case["fixture"]
    mask = ((True, True, True, False),)
    targets = (((0, 1), (0, 1), (0, 1), (0, 1)),)
    if fixture == "illegal_target":
        thunk = lambda: problem(masks=mask, targets=targets)
    elif fixture == "no_column_support":
        thunk = lambda: problem(masks=mask)
    else:
        target = (((1, 8), (0, 1), (0, 1), (0, 1)),)
        thunk = lambda: problem(targets=target)
    reject(fixture, thunk, affine.Invalid)

def test_joint_fixture(case):
    positive = case["fixture"] == "positive"
    ridge = Q(1, 8) if positive else Q(0)
    p = problem(ridge=ridge)
    theta = uniform_theta(Q(1, 32) if positive else Q(0), Q(1, 32))
    got = A("exact_value_gradient", p, theta, with_gradient=True)
    data, penalty, total = ((Q(1, 256), Q(1, 2048), Q(9, 2048))
                            if positive else (Q(1, 1024), Q(0), Q(1, 1024)))
    check("joint data value", got["data_value"], rp(data))
    check("ridge once without bias", got["ridge_value"], rp(penalty))
    check("joint total", got["value"], rp(total))
    gradient = (rp(Q(5, 128)), rp(Q(1, 32))) if positive else (rp(Q(1, 64)),) * 2
    check("joint exact gradient", got["gradient"], (gradient,) * 4)
    check("completed affine product counters",
          (got["rows_completed"], got["legal_affine_dots"], got["completed_affine_products"]), (1, 4, 8))
    matrix = []
    expected = []
    for ar in range(8):
        a, r = divmod(ar, 2)
        actual_row, expected_row = [], []
        for bs in range(8):
            b, s = divmod(bs, 2)
            actual_row.append(A("exact_hessian_entry", p, (a, r), (b, s)))
            value = Q(13, 8) if a == b else Q(-3, 8)
            if positive and a == b and r == s == 0:
                value += Q(1, 4)
            expected_row.append(rp(value))
        matrix.append(actual_row)
        expected.append(expected_row)
    check("independent analytic joint Hessian", matrix, expected)
    bound = A("joint_step_bound", p)
    expected_bound = (Q(17, 4), Q(23, 4), Q(14), Q(17, 4), Q(4, 17)) if positive else (
        Q(4), Q(11, 2), Q(13), Q(4), Q(1, 4))
    check("joint bounds and exact trace",
          tuple(bound[key] for key in ("L_sum_operator_norms", "L_gershgorin_upper",
                                       "exact_hessian_trace", "L_selected", "eta_max")),
          tuple(rp(x) for x in expected_bound))
    expected_rows = ((rp(Q(23, 4)), rp(Q(11, 2))),) * 4 if positive else (
        (rp(Q(11, 2)), rp(Q(11, 2))),) * 4
    check("all Gershgorin row bounds", bound["gershgorin_row_bounds"], expected_rows)

def test_uneven(case):
    features = tuple((x,) for x in case["features"])
    masks = tuple(tuple(row) for row in case["masks"])
    p = problem(features=features, masks=masks)
    theta = tuple(tuple(ip(x) for x in column) for column in case["theta"])
    got = A("exact_value_gradient", p, theta, with_gradient=True)
    check("uneven-menu pairwise-polynomial value", got["value"], ip(case["expected_value"]))
    check("uneven-menu pairwise-polynomial gradient", got["gradient"],
          tuple(tuple(ip(x) for x in column) for column in case["expected_gradient"]))
    check("legal dots and products", (got["legal_affine_dots"], got["completed_affine_products"]), (10, 20))
    hessian = []
    for ar in range(8):
        hessian.append([A("exact_hessian_entry", p, divmod(ar, 2), divmod(bs, 2)) for bs in range(8)])
    expected_h = [[ip(x) for x in row] for row in case["expected_hessian"]]
    check("uneven-menu independently expanded Hessian", hessian, expected_h)
    check("Hessian symmetry", hessian, [list(row) for row in zip(*hessian)])
    plus, minus = [], []
    for column, delta in zip(case["theta"], case["delta"]):
        plus.append([rat(x) + rat(dx) for x, dx in zip(column, delta)])
        minus.append([rat(x) - rat(dx) for x, dx in zip(column, delta)])
    vp = A("exact_value_gradient", p, theta_columns(plus))["value"]
    vm = A("exact_value_gradient", p, theta_columns(minus))["value"]
    second = Q(*vp) + Q(*vm) - 2 * Q(*got["value"])
    check("quadratic centered difference equals delta-H-delta", second, rat(case["expected_second_difference"]))

def two_block_profile():
    return {"blocks": (("l1", (0, 1), rp(Q(1, 2))), ("l2", (2, 3), rp(Q(5, 8)))),
            "bias_box": (rp(Q(-1, 8)), rp(Q(1, 8)))}

def test_constraints(case):
    fixture = case["fixture"]
    profile = two_block_profile()
    if fixture in ("overlap", "uncovered", "duplicate", "negative_radius", "bias_excludes_zero"):
        if fixture == "overlap":
            profile["blocks"] = (("l1", (0, 1), rp(Q(1, 2))), ("l2", (1, 2, 3), rp(Q(5, 8))))
        elif fixture == "uncovered":
            profile["blocks"] = (("l1", (0, 1), rp(Q(1, 2))),)
        elif fixture == "duplicate":
            profile["blocks"] = (("l1", (0, 0, 1), rp(Q(1, 2))), ("l2", (2, 3), rp(Q(5, 8))))
        elif fixture == "negative_radius":
            profile["blocks"] = (("l1", (0, 1), rp(Q(-1, 2))), ("l2", (2, 3), rp(Q(5, 8))))
        else:
            profile["bias_box"] = (rp(Q(1, 16)), rp(Q(1, 8)))
        reject(fixture, lambda: A("validate_constraints", profile, 4), affine.Invalid)
        return
    p = problem(d=4, profile=profile, features=((0, 0, 0, 0),))
    columns = [[Q(3, 8), Q(1, 8), Q(3, 8), Q(1, 2), Q(0)] for _ in range(4)]
    columns[0][-1], columns[1][-1] = Q(-1, 8), Q(1, 8)
    expected = {"feasible": True, "violations": ()}
    step = Q(1, 1 << 40)
    if fixture == "l1_outside":
        columns[2][0] += step
        expected = {"feasible": False, "violations": ((2, "block", 0),)}
    elif fixture == "l2_outside":
        columns[3][3] += step
        expected = {"feasible": False, "violations": ((3, "block", 1),)}
    elif fixture == "bias_outside":
        columns[1][-1] += step
        expected = {"feasible": False, "violations": ((1, "bias", 0),)}
    check("exact original-product constraint decision", A("feasible", p, theta_columns(columns)), expected)

def test_candidate(case):
    fixture = case["fixture"]
    profile = {"blocks": (("l1", (0,), rp(Q(1, 256))),),
               "bias_box": (rp(Q(-1, 8)), rp(Q(1, 8)))}
    p = problem(profile=profile)
    before = uniform_theta(0, Q(1, 32))
    proposal = uniform_theta(Q(-1, 256), Q(7, 256))
    eta = Q(1, 4)
    expected_after, accepted = Q(9, 16384), True
    if fixture == "identical":
        proposal, expected_after = before, Q(1, 1024)
    elif fixture == "increase":
        proposal, expected_after, accepted = uniform_theta(0, Q(1, 16)), Q(1, 256), False
    elif fixture == "infeasible_decrease":
        proposal, expected_after, accepted = uniform_theta(Q(1, 128), Q(-1, 128)), Q(0), False
    elif fixture == "one_column_local_improvement":
        columns = [[Q(0), Q(1, 32)] for _ in range(4)]
        columns[0][1] = Q(0)
        proposal, expected_after, accepted = theta_columns(columns), Q(21, 16384), False
    elif fixture == "eta_zero":
        eta = Q(0)
    elif fixture == "eta_large":
        eta = Q(1, 2)
    elif fixture == "previous_infeasible":
        before = uniform_theta(Q(1, 128), Q(-1, 128))
    if fixture in ("eta_zero", "eta_large", "previous_infeasible"):
        reject(fixture,
               lambda: A("verify_projected_rounded_candidate", p, before, proposal, rp(eta)),
               affine.Invalid)
        return
    got = A("verify_projected_rounded_candidate", p, before, proposal, rp(eta))
    check("before objective", got["before"]["value"], rp(Q(1, 1024)))
    check("after objective", got["after"]["value"], rp(expected_after))
    check("whole-four-column acceptance", got["accepted"], accepted)
    check("atomic decision", got["commit"], "all_four_columns" if accepted else "retain_previous_all_four")
    check("exact nonincrease recorded", got["exact_nonincrease"], expected_after <= Q(1, 1024))
    check("no inferred execution or rate guarantees",
          tuple(got[k] for k in ("proposal_generation_verified", "f64_projection_is_exact",
                                "convergence_rate_certified", "clip_Q32_selector_evaluated")),
          (False, False, False, False))
    check("candidate constraint result", got["constraints"]["feasible"], fixture != "infeasible_decrease")


DISPATCH = {
    "outward": test_outward, "exponential": test_exponential, "flow": test_flow,
    "algebra": test_algebra, "path": test_path, "selector": test_selector,
    "fault": test_fault, "offline_mask": test_offline_mask, "clock_negative": test_clock_negative,
    "dyadic": test_dyadic, "prepare_negative": test_prepare_negative,
    "joint_fixture": test_joint_fixture, "uneven": test_uneven,
    "constraints": test_constraints, "candidate": test_candidate,
}
SOURCE_PINS = {
    "common_clock_reference.py": (18142, "7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed"),
    "affine_coupled_objective.py": (14405, "cbc6f65165414fe1067500250331ffd51601ab89c1d718b3e49752da302f2d34"),
}
FORBIDDEN_ATTEMPTS = {}
AUDIT_COUNTS = {"compile": 0, "exec": 0}
COMPILED_IDS = set()
ALLOWED_FILENAMES = {"<pure-kernel:" + name + ">": name for name in SOURCE_PINS}
BOOTSTRAP_OBS = []
BOOTSTRAP_COMPLETE = False
RESOURCE_LIMITS = {}
STOPPED = None

def audit(event, arguments):
    forbidden = (event == "open" or event.startswith("socket.") or
                 event.startswith("subprocess.") or event in (
                     "os.system", "os.fork", "os.forkpty", "os.posix_spawn",
                     "os.exec", "os.spawn", "os.listdir", "os.scandir",
                     "os.remove", "os.rename", "os.mkdir", "os.rmdir"))
    if forbidden:
        FORBIDDEN_ATTEMPTS[event] = FORBIDDEN_ATTEMPTS.get(event, 0) + 1
        raise RuntimeError("pure qualification forbids " + event)
    if event == "compile":
        raw, filename = arguments
        name = ALLOWED_FILENAMES.get(filename)
        if name is None:
            raise RuntimeError("unregistered compile")
        raw = raw if isinstance(raw, bytes) else raw.encode("utf-8")
        expected_bytes, expected_sha = SOURCE_PINS[name]
        if len(raw) != expected_bytes or hashlib.sha256(raw).hexdigest() != expected_sha:
            raise RuntimeError("compile source pin mismatch")
        AUDIT_COUNTS["compile"] += 1
    elif event == "exec":
        code = arguments[0]
        if id(code) not in COMPILED_IDS or code.co_filename not in ALLOWED_FILENAMES:
            raise RuntimeError("unregistered exec")
        AUDIT_COUNTS["exec"] += 1

def first_failure(case_id, status, error):
    global FIRST_FAILURE
    if FIRST_FAILURE is None:
        FIRST_FAILURE = {"case_id": case_id, "status": status,
                         "exception": type(error).__name__, "message": str(error)[:512]}
        if OBS and not OBS[-1]["pass"]:
            FIRST_FAILURE["observation"] = OBS[-1]

def bootstrap():
    global INPUTS, P_TABLE, clock, affine, CURRENT_ID, OBS, BOOTSTRAP_COMPLETE, BOOTSTRAP_OBS
    CURRENT_ID, OBS = "bootstrap", []
    check("Python target", tuple(sys.version_info[:2]), (3, 12))
    check("isolated/no-site/no-bytecode flags",
          (sys.flags.isolated, sys.flags.no_site, sys.flags.dont_write_bytecode), (1, 1, 1))
    raw = sys.stdin.buffer.read(262145)
    check("fixed stdin byte length", len(raw), INPUT_BYTES)
    check("fixed stdin SHA256", hashlib.sha256(raw).hexdigest(), INPUT_SHA256)
    INPUTS = json.loads(raw.decode("utf-8"))
    check("input schema", INPUTS["schema"], "hepta.pure-kernel-qualification.inputs.v1")
    check("fixed case count", len(INPUTS["cases"]), INPUTS["planned_case_count"])
    check("case ids unique", len(set(c["id"] for c in INPUTS["cases"])), len(INPUTS["cases"]))
    check("all twelve groups", sorted(set(c["group"] for c in INPUTS["cases"])),
          sorted("R" + str(i) for i in range(1, 13)))
    check("bounded fixed case list", len(INPUTS["cases"]) <= 256, True)
    check("exact two kernel names", sorted(s["name"] for s in INPUTS["kernel_sources"]), sorted(SOURCE_PINS))
    P_TABLE = {tuple(item["history"]): tuple(item["p"]) for item in INPUTS["p_table"]}
    sys.addaudithook(audit)
    for item in INPUTS["kernel_sources"]:
        name, text = item["name"], item["utf8"]
        raw_source = text.encode("utf-8")
        expected_bytes, expected_sha = SOURCE_PINS[name]
        check("kernel bytes " + name, len(raw_source), expected_bytes)
        check("kernel SHA256 " + name, hashlib.sha256(raw_source).hexdigest(), expected_sha)
        check("input source declaration " + name, (item["bytes"], item["sha256"]), (expected_bytes, expected_sha))
        receipt = {"name": name, "bytes": expected_bytes, "sha256": expected_sha,
                   "status": "pin_verified", "source_compiled": False, "definitions_loaded": False}
        LOADS.append(receipt)
        filename = "<pure-kernel:" + name + ">"
        code = compile(text, filename, "exec", dont_inherit=True, optimize=0)
        COMPILED_IDS.add(id(code))
        receipt["source_compiled"] = True
        module = types.ModuleType("qualification_" + name[:-3])
        module.__file__ = filename
        exec(code, module.__dict__)
        receipt["definitions_loaded"] = True
        receipt["status"] = "definitions_loaded"
        if name == "common_clock_reference.py":
            clock = module
        else:
            affine = module
    check("definition loading only twice", AUDIT_COUNTS, {"compile": 2, "exec": 2})
    BOOTSTRAP_OBS = list(OBS)
    BOOTSTRAP_COMPLETE = True

def execute_cases():
    global CURRENT_ID, OBS, STOPPED
    for case in INPUTS["cases"]:
        CURRENT_ID, OBS = case["id"], []
        first_meter = len(METERS)
        started = time.monotonic()
        status, error_record = "pass", None
        try:
            budget()
            DISPATCH[case["kind"]](case)
        except (WorkDeadline, ReceiptLimit) as error:
            status = "budget_stopped"
            error_record = {"type": type(error).__name__, "message": str(error)[:512]}
            first_failure(CURRENT_ID, status, error)
            STOPPED = error_record
        except Exception as error:
            status = "fail"
            error_record = {"type": type(error).__name__, "message": str(error)[:512]}
            first_failure(CURRENT_ID, status, error)
        RESULTS.append({
            "id": CURRENT_ID, "group": case["group"], "kind": case["kind"], "status": status,
            "boundary_fixture": bool(case.get("boundary_fixture", False)),
            "observations": OBS, "error": error_record,
            "wall_seconds": time.monotonic() - started,
            "kernel_work": work_summary(METERS[first_meter:]),
        })
        if status == "budget_stopped":
            break

def finalize():
    global PHASE
    PHASE = "finalize"
    remaining = FINAL_SECONDS - (time.monotonic() - START)
    if remaining <= 0:
        raise WorkDeadline("55-second finalization deadline")
    signal.setitimer(signal.ITIMER_REAL, remaining)
    planned = INPUTS["planned_case_count"] if INPUTS else None
    passed = sum(r["status"] == "pass" for r in RESULTS)
    failed = sum(r["status"] == "fail" for r in RESULTS)
    stopped = sum(r["status"] == "budget_stopped" for r in RESULTS)
    all_finished = bool(BOOTSTRAP_COMPLETE and planned is not None and len(RESULTS) == planned and not stopped)
    qualified = bool(all_finished and not failed and FIRST_FAILURE is None and not FORBIDDEN_ATTEMPTS)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report = {
        "schema": "hepta.pure-kernel-qualification.receipt.v1",
        "qualified": qualified,
        "all_planned_cases_finished": all_finished,
        "scope": "once-only tiny pure-kernel qualification; no scientific fit or adoption",
        "inputs": {"bytes": INPUT_BYTES, "sha256": INPUT_SHA256},
        "environment": {"python": sys.version.split()[0], "platform": sys.platform,
                        "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                        "dont_write_bytecode": sys.flags.dont_write_bytecode},
        "limits": {"work_seconds": WORK_SECONDS, "final_seconds": FINAL_SECONDS,
                   "H_timeout_seconds": 60, "requested_memory_bytes": MEMORY_BYTES,
                   "resource_limits": RESOURCE_LIMITS, "stdout_limit_bytes": OUTPUT_BYTES},
        "bootstrap_complete": BOOTSTRAP_COMPLETE,
        "bootstrap_observations": BOOTSTRAP_OBS if BOOTSTRAP_COMPLETE else OBS,
        "source_loads": LOADS,
        "definition_load_audit": AUDIT_COUNTS,
        "counts": {"planned_cases": planned, "attempted_cases": len(RESULTS),
                   "finished_cases": passed + failed, "passed_cases": passed,
                   "failed_cases": failed, "budget_stopped_cases": stopped,
                   "unattempted_cases": planned - len(RESULTS) if planned is not None else None,
                   "recorded_observations": sum(len(r["observations"]) for r in RESULTS),
                   "passed_observations": sum(o["pass"] for r in RESULTS for o in r["observations"])},
        "group_counts": {
            group: {
                "planned": sum(c["group"] == group for c in INPUTS["cases"]),
                "attempted": sum(r["group"] == group for r in RESULTS),
                "passed": sum(r["group"] == group and r["status"] == "pass" for r in RESULTS),
                "failed": sum(r["group"] == group and r["status"] == "fail" for r in RESULTS),
            }
            for group in sorted(set(c["group"] for c in INPUTS["cases"]))
        } if INPUTS else {},
        "coverage": {
            "successful_leaf_cases_passed": sum(r["group"] == "R4" and r["status"] == "pass" for r in RESULTS),
            "fault_cases_passed": sum(r["kind"] == "fault" and r["status"] == "pass" for r in RESULTS),
            "offline_mask_cases_passed": sum(r["kind"] == "offline_mask" and r["status"] == "pass" for r in RESULTS),
        },
        "first_failure": FIRST_FAILURE,
        "stop_reason": STOPPED,
        "state_columns": INPUTS["state_columns"] if INPUTS else None,
        "results": RESULTS,
        "kernel_work_totals": work_summary(METERS),
        "instrumented_top_level_calls": CALLS,
        "completed_affine_work_from_returned_receipts": PRODUCTS,
        "work_count_scope": "kernel meters and returned completed-product receipts; no all-ancillary-operation claim",
        "kernel_meter_complete_scope": "kernel complete flags are retained as returned; suite qualification is separate",
        "forbidden_effect_attempts": FORBIDDEN_ATTEMPTS,
        "scientific_fit_updates": 0, "model_calls": 0, "exports": 0,
        "FIT_CAL_TEST_reads": 0, "files_created_by_runner": 0,
        "network_calls_by_runner": 0, "Owner_run_calls": 0,
        "resource_usage": {"wall_seconds_before_serialization": time.monotonic() - START,
                           "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
                           "ru_maxrss_platform_units": usage.ru_maxrss},
    }
    output = json.dumps(report, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    if len(output.encode("utf-8")) + 1 > OUTPUT_BYTES:
        report = {"schema": report["schema"], "qualified": False,
                  "all_planned_cases_finished": False,
                  "complete_receipt_retained": False,
                  "first_failure": FIRST_FAILURE or {"case_id": "finalize", "status": "receipt_overflow"},
                  "inputs": report["inputs"], "source_loads": LOADS,
                  "counts": report["counts"], "required_receipt_bytes": len(output.encode("utf-8")) + 1,
                  "error": "full receipt exceeds frozen output ceiling; no qualification is certified"}
        output = json.dumps(report, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        qualified = False
    sys.stdout.write(output + "\n")
    sys.stdout.flush()
    signal.setitimer(signal.ITIMER_REAL, 0)
    return 0 if qualified else 1

EXIT_CODE = 1
try:
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, WORK_SECONDS - (time.monotonic() - START)))
    current_soft, current_hard = resource.getrlimit(resource.RLIMIT_AS)
    memory_cap = min(MEMORY_BYTES, current_hard) if current_hard != resource.RLIM_INFINITY else MEMORY_BYTES
    resource.setrlimit(resource.RLIMIT_AS, (memory_cap, memory_cap))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    RESOURCE_LIMITS = {"address_space_bytes": memory_cap, "core_bytes": 0}
    bootstrap()
    execute_cases()
except BaseException as error:
    first_failure(CURRENT_ID or "bootstrap", "stopped", error)
    STOPPED = {"type": type(error).__name__, "message": str(error)[:512]}
finally:
    try:
        EXIT_CODE = finalize()
    except BaseException as error:
        minimal = {"schema": "hepta.pure-kernel-qualification.receipt.v1",
                   "qualified": False, "all_planned_cases_finished": False,
                   "complete_receipt_retained": False,
                   "first_failure": FIRST_FAILURE,
                   "finalization_error": {"type": type(error).__name__, "message": str(error)[:512]},
                   "attempted_cases": len(RESULTS), "source_loads": LOADS}
        sys.stdout.write(json.dumps(minimal, separators=(",", ":")) + "\n")
        sys.stdout.flush()
        EXIT_CODE = 1
raise SystemExit(EXIT_CODE)
