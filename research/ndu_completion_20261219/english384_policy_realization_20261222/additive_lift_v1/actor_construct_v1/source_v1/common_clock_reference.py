"""Draft common-clock reference primitives. SOURCE ONLY; no experiment is run.

This is a proposed NEW objective/profile. It does not replace atomic Phi.
Only Fraction is imported. No I/O, model, training, clock, subprocess or network.
The adapter must admit the joint data, full observed-history groups and program.
The five-dimensional resource profile is the English reference profile, not PEN15.
"""
from fractions import Fraction

Q32 = 1 << 32
GRID = 1 << 96
DEADLINE = 9
DIMENSIONS = ("encoder", "task_reader", "critic_reader", "control", "preference")
LIMIT = (4, 2, 24, 12, 2)
HISTORIES = ((), (0,), (1,), (0, 1), (1, 0))
COST = {
    "refine": (1, 0, 0, 0, 0),
    "head": (0, 1, 0, 0, 0),
    "router": (0, 0, 8, 4, 0),
    "critic": (0, 0, 8, 4, 0),
    "preference": (0, 0, 0, 0, 1),
}
CAPS = {"guards": 4000000, "bounded_values": 2000000, "flow_calls": 4096,
        "exp_terms": 196608, "conditional_atoms": 262144,
        "transitions": 32768, "selectors": 4096}
BITS = 8192


class Rejected(ValueError):
    pass


def meter():
    return {**{key: 0 for key in CAPS}, "max_bits": 0,
            "complete": False, "first_error": None}


def charge(work, key, count=1):
    if (key not in CAPS or type(count) is not int or count < 0
            or work[key] + count > CAPS[key]):
        if work["first_error"] is None:
            work["first_error"] = "bounded reference work: " + key
        raise Rejected("bounded reference work: " + key)
    work[key] += count


def need(work, condition, rule):
    charge(work, "guards")
    if not condition:
        if work["first_error"] is None:
            work["first_error"] = rule
        raise Rejected(rule)


def bounded(work, value):
    charge(work, "bounded_values")
    need(work, type(value) in (int, Fraction), "exact rational only")
    value = Fraction(value)
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length(), 1)
    work["max_bits"] = max(work["max_bits"], bits)
    need(work, bits <= BITS, "8192-bit rational result")
    return value


def interval(work, value):
    need(work, type(value) is tuple and len(value) == 2, "interval pair")
    lo, hi = (bounded(work, item) for item in value)
    need(work, -4 <= lo <= hi <= 0, "continuation in [-4,0]")
    return lo, hi


def outward(work, value):
    lo, hi = interval(work, value)
    lower = Fraction((lo.numerator * GRID) // lo.denominator, GRID)
    upper = Fraction(-((-hi.numerator * GRID) // hi.denominator), GRID)
    return interval(work, (lower, upper))


def coefficient(work, p_q32):
    need(work, type(p_q32) is tuple and len(p_q32) == 2
         and all(type(item) is int and abs(item) <= Q32 for item in p_q32),
         "bounded true P")
    result = bounded(work, Fraction(4 * Q32 - sum(p_q32), 256 * Q32))
    need(work, Fraction(1, 128) <= result <= Fraction(3, 128), "coefficient box")
    return result


def exp_enclosure(work, argument):
    """Positive Taylor sum plus a proved geometric bound on the omitted tail."""
    u = bounded(work, argument)
    need(work, 0 <= u <= Fraction(27, 32), "finite clock exponential argument")
    term, total = Fraction(1), Fraction(1)
    for index in range(1, 49):
        charge(work, "exp_terms")
        term = bounded(work, term * u / index)
        total = bounded(work, total + term)
    next_term = bounded(work, term * u / 49)
    tail = bounded(work, next_term / (1 - u / 50))
    upper = bounded(work, total + tail)
    need(work, 1 <= total <= upper < 3, "bounded positive exponential")
    need(work, tail < Fraction(1, 1 << 192), "Taylor enclosure error")
    return total, upper


def mobius(work, multiplier, value):
    """Exact rational Mobius map. multiplier may be <1 for inverse comparisons."""
    E, y = bounded(work, multiplier), bounded(work, value)
    need(work, E > 0 and -4 <= y <= 0, "Mobius input")
    denominator = bounded(work, 4 + (1 - E) * y)
    need(work, denominator > 0, "strictly positive denominator")
    result = bounded(work, 4 * E * y / denominator)
    need(work, -4 <= result <= 0, "Mobius invariant box")
    return result


def mobius_secant(work, multiplier, left, right):
    E = bounded(work, multiplier)
    x, y = bounded(work, left), bounded(work, right)
    need(work, E > 0 and -4 <= x <= 0 and -4 <= y <= 0, "secant box")
    dx = bounded(work, 4 + (1 - E) * x)
    dy = bounded(work, 4 + (1 - E) * y)
    slope = bounded(work, 16 * E / (dx * dy))
    need(work, slope > 0, "strictly positive common-prefix transport")
    need(work, mobius(work, E, x) - mobius(work, E, y) == slope * (x - y),
         "exact common-prefix secant identity")
    return slope


def flow(work, p_q32, duration, value):
    """Late-reveal stage flow after conditional expectation, with outward bounds."""
    charge(work, "flow_calls")
    need(work, type(duration) is int and 0 <= duration <= DEADLINE,
         "declared integer service duration")
    lo, hi = interval(work, value)
    a = coefficient(work, p_q32)
    E_lo, E_hi = exp_enclosure(work, 4 * a * duration)
    # F is increasing in y and decreasing in E on this box.
    return outward(work, (mobius(work, E_hi, lo), mobius(work, E_lo, hi)))


def conditional_mean(work, children):
    need(work, type(children) is list and 1 <= len(children) <= 64,
         "positive finite conditional support")
    total, lower, upper = 0, Fraction(0), Fraction(0)
    for count, value in children:
        charge(work, "conditional_atoms")
        need(work, type(count) is int and 1 <= count <= 64, "positive multiplicity")
        lo, hi = interval(work, value)
        total += count
        lower = bounded(work, lower + count * lo)
        upper = bounded(work, upper + count * hi)
    need(work, 1 <= total <= 64, "same root-law conditional denominator")
    return interval(work, (bounded(work, lower / total), bounded(work, upper / total)))


def late_backup(work, p_q32, duration, children):
    # Never move flow inside this mean.
    return flow(work, p_q32, duration, conditional_mean(work, children))


def maximum_enclosure(work, actions):
    need(work, type(actions) is list and 1 <= len(actions) <= 4,
         "complete admitted scored menu")
    values = [interval(work, item) for item in actions]
    # This encloses the maximum; it does not certify an optimal risk policy.
    return max(x[0] for x in values), max(x[1] for x in values)


def copy_state(state):
    return {**state, "used": list(state["used"]), "held": list(state["held"]),
            "remaining": list(state["remaining"]), "counts": dict(state["counts"]),
            "outputs": list(state["outputs"]), "queue": list(state["queue"]),
            "pending": None if state["pending"] is None else dict(state["pending"]),
            "p_table": dict(state["p_table"])}


def check_state(work, state):
    need(work, type(state["t"]) is int and 0 <= state["t"] <= DEADLINE, "clock")
    need(work, state["history"] in HISTORIES, "ordered public history")
    coefficient(work, state["true_p"])
    coefficient(work, state["p_hat"])
    need(work, 0 <= state["p_hat_at"] <= state["t"], "P observation age")
    need(work, all(len(state[key]) == 5 for key in ("used", "held", "remaining")),
         "five-dimensional English ledger")
    for i, limit in enumerate(LIMIT):
        need(work, all(type(state[key][i]) is int and state[key][i] >= 0
                       for key in ("used", "held", "remaining")), "nonnegative ledger")
        need(work, state["used"][i] + state["held"][i] + state["remaining"][i] == limit,
             "used + held + remaining = limit")
    need(work, type(state["outputs"]) is list and len(state["outputs"]) == 2,
         "two output slots")
    need(work, type(state["p_table"]) is dict and set(state["p_table"]) == set(HISTORIES)
         and state["true_p"] == state["p_table"][state["history"]],
         "same declared true-P transition state")
    paid, done = state["paid_mask"], state["completed_mask"]
    need(work, type(paid) is int and type(done) is int
         and 0 <= paid <= 3 and 0 <= done <= 3 and (done & ~paid) == 0,
         "completed output was paid")
    for side, value in enumerate(state["outputs"]):
        need(work, (type(value) is int and value in (0, 1)) if done & (1 << side)
             else value is None, "only completed outputs are visible")
    c = state["counts"]
    need(work, set(c) == {"encoder", "head", "router", "critic", "preference"}
         and all(type(x) is int and x >= 0 for x in c.values()), "call counters")
    reserved = [state["used"][i] + state["held"][i] for i in range(5)]
    need(work, reserved == [c["encoder"], c["head"],
                           8 * (c["router"] + c["critic"]),
                           4 * (c["router"] + c["critic"]), c["preference"]],
         "nominal charged calls match reserved resources")
    need(work, c["router"] <= 1 and c["router"] + c["critic"] <= 3,
         "router shares original three-query cap")
    need(work, state["status"] in ("ready", "pending", "select", "terminal",
                                  "failed_unsettled"), "state status")
    need(work, (state["pending"] is not None) == (state["status"] == "pending"),
         "one pending service")
    return state


def new_state(work, p_table, program, route=(), terminal="emit"):
    """program is fixed before observing this episode; it is not a free router."""
    need(work, type(p_table) is dict and set(p_table) == set(HISTORIES),
         "complete declared true-P transition table")
    for p in p_table.values():
        coefficient(work, p)
    need(work, p_table[()] == (0, 0), "declared initial P")
    need(work, program in ("fixed", "queried"), "precommitted complete program")
    need(work, route in HISTORIES and terminal in ("emit", "abstain"), "fixed program")
    need(work, program == "fixed" or (route == () and terminal == "emit"),
         "no ignored route parameters for queried program")
    queue = ([("refine", side) for side in route]
             + ([("head", 0), ("head", 1)] if terminal == "emit" else []))
    state = {"t": 0, "history": (), "p_table": dict(p_table),
             "true_p": p_table[()], "p_hat": (0, 0), "p_hat_at": 0,
             "used": [2, 0, 0, 0, 0], "held": [0] * 5,
             "remaining": [2, 2, 24, 12, 2],
             "counts": {"encoder": 2, "head": 0, "router": 0, "critic": 0,
                        "preference": 0},
             "paid_mask": 0, "completed_mask": 0, "outputs": [None, None],
             "program": program, "queue": [("router", None)] if program == "queried" else queue,
             "end": terminal, "pending": None, "scores": None, "select_scope": None,
             "status": "ready", "reason": None, "first_error": None}
    if not state["queue"]:
        state.update(status="terminal", reason="abstain")
    return check_state(work, state)


def start_next(work, original):
    charge(work, "transitions")
    state = copy_state(check_state(work, original))
    need(work, state["status"] == "ready" and state["queue"], "scheduled next service")
    need(work, state["t"] + 1 <= DEADLINE, "no service beyond common deadline")
    kind, side = state["queue"][0]
    need(work, kind in COST, "registered service")
    if kind == "refine":
        need(work, side in (0, 1) and side not in state["history"]
             and state["paid_mask"] == 0, "unseen refine before Emit")
    if kind == "head":
        need(work, side in (0, 1) and not state["paid_mask"] & (1 << side),
             "head is paid at most once")
    if kind in ("router", "critic"):
        need(work, state["paid_mask"] == 0, "no query after Emit")
    cost = COST[kind]
    need(work, all(cost[i] <= state["remaining"][i] for i in range(5)),
         "full service reservation")
    for i in range(5):
        state["remaining"][i] -= cost[i]
        state["held"][i] += cost[i]
    counter = {"refine": "encoder", "head": "head", "router": "router",
               "critic": "critic", "preference": "preference"}[kind]
    state["counts"][counter] += 1
    if kind == "head":
        state["paid_mask"] |= 1 << side
    state["pending"] = {"kind": kind, "side": side, "start": state["t"],
                        "duration": 1, "cost": cost, "held_p": state["true_p"]}
    state["status"] = "pending"
    return check_state(work, state)


def settle(work, state):
    cost = state["pending"]["cost"]
    for i in range(5):
        need(work, state["held"][i] >= cost[i], "matching held reservation")
        state["held"][i] -= cost[i]
        state["used"][i] += cost[i]


def finish_success(work, original, result=None):
    charge(work, "transitions")
    state = copy_state(check_state(work, original))
    need(work, state["status"] == "pending", "running service")
    item = state["pending"]
    kind, side = item["kind"], item["side"]
    need(work, state["true_p"] == item["held_p"], "true P held through this service")
    if kind in ("router", "critic"):
        need(work, type(result) is tuple and len(result) == 4
             and all(type(q) is int and abs(q) <= 4 * Q32 for q in result),
             "four actually returned clipped utility-Q32 words")
    elif kind == "head":
        need(work, type(result) is int and result in (0, 1), "returned prediction")
    else:
        need(work, result is None, "no fabricated primitive payload")
    settle(work, state)
    state["t"] += 1
    state["queue"].pop(0)
    state["pending"], state["status"] = None, "ready"
    if kind == "refine":
        state["history"] += (side,)
        state["true_p"] = state["p_table"][state["history"]]
    elif kind == "preference":
        # New finite-world hypothesis: this paid service reveals the current P.
        # It is not a claim of executing the old learned preference implementation.
        state["p_hat"], state["p_hat_at"] = state["true_p"], state["t"]
    elif kind in ("router", "critic"):
        need(work, not state["queue"], "query return requires an explicit choice")
        state["scores"] = result
        state["select_scope"] = "root" if kind == "router" else "child"
        state["status"] = "select"
    elif kind == "head":
        state["completed_mask"] |= 1 << side
        state["outputs"][side] = result
    if state["completed_mask"] == 3:
        state.update(status="terminal", reason="delivered_pair", queue=[])
    elif state["t"] == DEADLINE:
        state.update(status="terminal", reason="deadline", queue=[])
    elif not state["queue"] and state["status"] == "ready":
        state.update(status="terminal", reason="abstain")
    return check_state(work, state)


def selected_action(work, state):
    charge(work, "selectors")
    check_state(work, state)
    need(work, state["status"] == "select" and state["scores"] is not None,
         "selection requires a paid returned query")
    mask = ((True, True, True, True) if state["select_scope"] == "root" else
            (True, 0 not in state["history"], 1 not in state["history"], True))
    available = [i for i, legal in enumerate(mask) if legal]
    highest = max(state["scores"][i] for i in available)
    ties = [i for i in available if state["scores"][i] == highest]
    return ties[0] if len(ties) == 1 else 3


def commit_selection(work, original):
    """Root action 0 is a CHARGED fixed-LR successor, never the free comparator."""
    charge(work, "transitions")
    action = selected_action(work, original)
    state = copy_state(original)
    root = state["select_scope"] == "root"
    state.update(scores=None, select_scope=None, status="ready")
    if action == 3:
        state.update(status="terminal", reason="abstain", queue=[])
    elif root and action == 0:
        need(work, state["history"] == (), "root compiled successor")
        state["queue"] = [("refine", 0), ("refine", 1), ("head", 0), ("head", 1)]
    elif action == 0:
        state["queue"] = [("head", 0), ("head", 1)]
    else:
        side = action - 1
        need(work, side not in state["history"], "legal selected refine")
        state["queue"] = [("refine", side), ("preference", None), ("critic", None)]
    return check_state(work, state)


def finish_failure(work, original, code, settlement_complete):
    """A declared end-of-service fault; unknown settlement never becomes success."""
    charge(work, "transitions")
    state = copy_state(check_state(work, original))
    need(work, state["status"] == "pending" and type(code) is str and 1 <= len(code) <= 128,
         "failed pending service")
    need(work, type(settlement_complete) is bool, "explicit settlement fact")
    if settlement_complete:
        settle(work, state)
    state["t"] += 1
    state.update(pending=None, queue=[], status="terminal" if settlement_complete
                 else "failed_unsettled", reason="service_failure")
    if state["first_error"] is None:
        state["first_error"] = code
    return check_state(work, state)


def terminal_reference(work, state, observed_errors):
    """Labels enter only this offline assessment, never a transition or selector."""
    check_state(work, state)
    need(work, state["status"] == "terminal" and not any(state["held"]),
         "complete known terminal accounting")
    need(work, type(observed_errors) is tuple and len(observed_errors) == 2,
         "two offline error slots")
    errors = []
    for side, error in enumerate(observed_errors):
        if state["completed_mask"] & (1 << side):
            need(work, type(error) is int and error in (0, 1), "completed-output error")
            errors.append(error)
        else:
            need(work, error is None, "missing output has no invented label result")
            errors.append(1)
    c = state["counts"]
    cost = bounded(work, Fraction(c["encoder"], 32) + Fraction(c["head"], 1024)
                   + Fraction(c["router"] + c["critic"] + c["preference"], 4096))
    utility = bounded(work, -sum(errors) - cost)
    need(work, Fraction(-8717, 4096) <= utility <= 0, "terminal box derived from caps")
    return {"utility": utility, "risk": tuple(errors), "cost": cost,
            "completed_mask": state["completed_mask"], "paid_mask": state["paid_mask"]}
