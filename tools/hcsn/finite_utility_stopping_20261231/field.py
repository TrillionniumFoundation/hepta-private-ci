"""Exact direct weights for finite terminal utilities on one binary odds orbit.

Derived from the arbitrary-prior source; this extension has its own schema and
source/runtime identity and inherits no execution result. The constructor solves
a stated model contract. Loaded inference reads stored weights. No encoder,
fitted observation law, gradient or device action is implemented here.
"""

from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import sys


SCHEMA = "hepta.finite-utility-stopping.v1"
MAX_TERMINAL_ACTIONS = 16
MAX_BYTES = 1024 * 1024
MAX_DEPTH = 32
INPUT_BITS = 32
SOURCE_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


RUNTIME_ID = digest({"source": SOURCE_SHA256, "python": sys.version,
                     "implementation": sys.implementation.name,
                     "arithmetic": "stdlib-fraction-exact"})


def require(condition, message):
    if not condition:
        raise ValueError(message)


class BudgetExceeded(ValueError):
    """Engineering refusal; it does not disprove the mathematical solution."""


def ratio(value):
    require(type(value) is Fraction, "exact Fraction required")
    return f"{value.numerator}/{value.denominator}"


def parse_ratio(text, bits=8192):
    require(type(text) is str and len(text) <= 5000, "fraction spelling")
    require(re.fullmatch(r"-?(0|[1-9][0-9]*)/[1-9][0-9]*", text) is not None,
            "fraction spelling")
    n, d = text.split("/")
    require(len(n.lstrip("-")) <= 2467 and len(d) <= 2467, "fraction width")
    result = Fraction(int(n), int(d))
    require(max(abs(result.numerator).bit_length(), result.denominator.bit_length())
            <= bits and ratio(result) == text, "fraction width or canonical form")
    return result


def strict_json(payload):
    require(type(payload) is bytes and len(payload) <= MAX_BYTES, "payload extent")
    try:
        text = payload.decode("ascii")
    except UnicodeError as error:
        raise ValueError("ASCII JSON required") from error
    depth, quoted, escaped = 0, False, False
    for byte in payload:
        if quoted:
            if escaped:
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                quoted = False
        elif byte == 34:
            quoted = True
        elif byte in (91, 123):
            depth += 1
            require(depth <= MAX_DEPTH, "JSON depth")
        elif byte in (93, 125):
            depth -= 1
            require(depth >= 0, "JSON depth")

    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "duplicate JSON key")
            out[key] = value
        return out

    def reject(_):
        raise ValueError("JSON floating value")

    def integer(text):
        require(len(text.lstrip("-")) <= 10, "JSON integer width")
        return int(text)

    try:
        result = json.loads(text, object_pairs_hook=pairs, parse_int=integer,
                            parse_float=reject, parse_constant=reject)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as error:
        raise ValueError("JSON syntax") from error
    require(canonical(result) == payload, "canonical JSON required")
    return result


@dataclass(frozen=True)
class Task:
    """Assumed calibrated prior and IID likelihood; calibration is not proved."""

    b: Fraction
    p: Fraction
    c: Fraction
    utilities: tuple

    def __post_init__(self):
        require(type(self.utilities) is tuple and 1 <= len(self.utilities) <= MAX_TERMINAL_ACTIONS,
                "one to sixteen terminal utility pairs required")
        require(all(type(row) is tuple and len(row) == 2 for row in self.utilities),
                "immutable binary utility rows required")
        for value in (self.b, self.p, self.c, *(x for row in self.utilities for x in row)):
            require(type(value) is Fraction, "task Fraction required")
            require(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
                    <= INPUT_BITS, "32-bit task input")
        require(0 <= self.b <= 1 and Fraction(1, 2) < self.p < 1 and self.c > 0,
                "task domain")

    def document(self):
        return {"prior_h0": ratio(self.b), "observation_accuracy": ratio(self.p),
                "observation_cost": ratio(self.c),
                "terminal_utilities": [[ratio(x) for x in row] for row in self.utilities],
                "terminal_action_order": list(range(len(self.utilities))), "discount": "1/1",
                "assumption": "static-hidden-binary-conditionally-iid"}

    @property
    def identity(self):
        return digest(self.document())


@dataclass(frozen=True)
class Profile:
    max_internal: int = 31
    max_grid_steps: int = 512
    max_fraction_bits: int = 8192
    max_policy_evaluations: int = 64

    def __post_init__(self):
        for name, low, high in (("max_internal", 0, 31), ("max_grid_steps", 0, 512),
                                ("max_fraction_bits", 32, 8192),
                                ("max_policy_evaluations", 1, 64)):
            value = getattr(self, name)
            require(type(value) is int and low <= value <= high, "profile domain")


class Arithmetic:
    """Bounds every reduced Fraction operand/result, not transient gcd products."""

    def __init__(self, profile):
        self.limit = profile.max_fraction_bits
        self.peak = 0

    def check(self, value):
        value = Fraction(value)
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        if bits > self.limit:
            raise BudgetExceeded("reduced rational bit budget")
        self.peak = max(self.peak, bits)
        return value

    def add(self, a, b):
        return self.check(self.check(a) + self.check(b))

    def sub(self, a, b):
        return self.check(self.check(a) - self.check(b))

    def mul(self, a, b):
        return self.check(self.check(a) * self.check(b))

    def div(self, a, b):
        return self.check(self.check(a) / self.check(b))


def continuation_envelope(task, f):
    """Exact intersection of F(q)-g_a(q)>c for every terminal action."""
    r0 = max(row[0] for row in task.utilities)
    r1 = max(row[1] for row in task.utilities)
    low, high = Fraction(0), Fraction(1)
    for u0, u1 in task.utilities:
        a, b = f.sub(r0, u0), f.sub(r1, u1)
        slope = f.sub(a, b)
        if not slope:
            if b <= task.c:
                return None
            continue
        bound = f.div(f.sub(task.c, b), slope)
        if slope > 0:
            low = max(low, bound)
        else:
            high = min(high, bound)
        if low >= high:
            return None
    require(0 < low < high < 1, "positive-cost finite continuation envelope")
    return low, high


class Grid:
    def __init__(self, task, profile, arithmetic):
        self.task, self.profile, self.f = task, profile, arithmetic
        self.q = {0: arithmetic.check(task.b)}
        self.steps = 0
        self.internal = []
        self.saved = [0]
        self.envelope = continuation_envelope(task, arithmetic)
        self.trivial = task.b in (0, 1) or self.envelope is None
        if self.trivial:
            return
        k = 0
        lower, upper = self.envelope
        direction = 1 if self.q[k] <= lower else -1
        while not self.inside(self.q[k]):
            previous = self.q[k]
            k += direction
            current = self.at(k)
            if (previous <= lower and current >= upper) or (
                    previous >= upper and current <= lower):
                self.saved = sorted({0, k, k - direction})
                return
        low = high = k
        while self.inside(self.at(low - 1)):
            low -= 1
            self.check_count(high - low + 1)
        while self.inside(self.at(high + 1)):
            high += 1
            self.check_count(high - low + 1)
        self.check_count(high - low + 1)
        self.internal = list(range(low, high + 1))
        self.saved = sorted({0, *range(low - 1, high + 2)})

    def check_count(self, count):
        if count > self.profile.max_internal:
            raise BudgetExceeded("internal-state budget")

    def inside(self, q):
        return self.envelope is not None and self.envelope[0] < q < self.envelope[1]

    def probability_plus(self, q):
        f, p = self.f, self.task.p
        return f.add(f.sub(1, p), f.mul(f.sub(f.mul(2, p), 1), q))

    def at(self, k):
        if k in self.q:
            return self.q[k]
        if self.steps >= self.profile.max_grid_steps:
            raise BudgetExceeded("grid-generation budget")
        if k - 1 in self.q:
            q, plus = self.q[k - 1], True
        elif k + 1 in self.q:
            q, plus = self.q[k + 1], False
        else:
            raise ValueError("nonadjacent grid request")
        f, p = self.f, self.task.p
        a = self.probability_plus(q)
        result = f.div(f.mul(q, p if plus else f.sub(1, p)),
                       a if plus else f.sub(1, a))
        self.q[k] = result
        self.steps += 1
        return result


def terminal_values(grid, k):
    f, q = grid.f, grid.at(k)
    return tuple(f.add(f.mul(q, u0), f.mul(f.sub(1, q), u1))
                 for u0, u1 in grid.task.utilities)


def stop_value(grid, k):
    return max(terminal_values(grid, k))


def perfect_value(grid, k):
    f, q = grid.f, grid.at(k)
    r0 = max(row[0] for row in grid.task.utilities)
    r1 = max(row[1] for row in grid.task.utilities)
    return f.add(f.mul(q, r0), f.mul(f.sub(1, q), r1))


def observation_value(grid, values, k):
    f, q, c = grid.f, grid.at(k), grid.task.c
    if grid.task.b in (0, 1):
        return f.sub(stop_value(grid, k), c)
    a = grid.probability_plus(q)
    left = values[k - 1] if k - 1 in values else stop_value(grid, k - 1)
    right = values[k + 1] if k + 1 in values else stop_value(grid, k + 1)
    return f.sub(f.add(f.mul(f.sub(1, a), left), f.mul(a, right)), c)


def evaluate_policy(grid, policy):
    f, indices = grid.f, grid.internal
    values = {k: stop_value(grid, k) for k in indices}
    position = 0
    while position < len(indices):
        if not policy[position]:
            position += 1
            continue
        end = position
        while end + 1 < len(indices) and policy[end + 1]:
            end += 1
        block = indices[position:end + 1]
        cp, dp = [], []
        for i, k in enumerate(block):
            a = grid.probability_plus(grid.at(k))
            left, right = f.sub(1, a), a
            lower, upper, rhs = -left if i else Fraction(0), -right, -grid.task.c
            if i == 0:
                rhs = f.add(rhs, f.mul(left, stop_value(grid, k - 1)))
            if i == len(block) - 1:
                rhs = f.add(rhs, f.mul(right, stop_value(grid, k + 1)))
                upper = Fraction(0)
            pivot = f.sub(1, f.mul(lower, cp[-1])) if i else Fraction(1)
            require(pivot > 0, "proper-policy pivot")
            cp.append(f.div(upper, pivot))
            dp.append(f.div(f.sub(rhs, f.mul(lower, dp[-1])) if i else rhs, pivot))
        following = Fraction(0)
        for i in range(len(block) - 1, -1, -1):
            following = f.sub(dp[i], f.mul(cp[i], following))
            values[block[i]] = following
        position = end + 1
    return values


def solve(grid, profile):
    policy = [False] * len(grid.internal)
    if not policy:
        return {}, []
    history = []
    for ordinal in range(profile.max_policy_evaluations):
        values = evaluate_policy(grid, policy)
        next_policy = [observation_value(grid, values, k) > stop_value(grid, k)
                       for k in grid.internal]
        require(all(not old or new for old, new in zip(policy, next_policy)),
                "all-stop policy monotonicity")
        history.append({"ordinal": ordinal + 1, "policy": list(policy),
                        "values": [ratio(values[k]) for k in grid.internal],
                        "next_policy": list(next_policy)})
        if next_policy == policy:
            return values, history
        policy = next_policy
    raise BudgetExceeded("policy-evaluation budget; no clamped result")


def document(grid, profile, values):
    rows, index = [], {k: i for i, k in enumerate(grid.saved)}
    for k in grid.saved:
        q = grid.at(k)
        observe = observation_value(grid, values, k)
        weights = (*terminal_values(grid, k), observe)
        value = max(weights)
        action = weights.index(value)
        children = ([index[k - 1], index[k + 1]]
                    if action == len(grid.task.utilities) else [-1, -1])
        expected = values[k] if k in values else stop_value(grid, k)
        require(value == expected, "whole-orbit Bellman equality")
        rows.append({"index": k, "belief_h0": ratio(q),
                     "weights": [ratio(x) for x in weights],
                     "value": ratio(value), "action": action, "children": children})
    return {"schema": SCHEMA, "source_sha256": SOURCE_SHA256, "runtime_id": RUNTIME_ID,
            "task": grid.task.document(), "task_id": grid.task.identity,
            "profile": asdict(profile), "encoding": "one-hot-orbit-state",
            "readout_order": [*[f"terminal_{a}" for a in range(len(grid.task.utilities))],
                              "observe"],
            "observation_order": [-1, 1], "internal_indices": grid.internal,
            "continuation_envelope": ([ratio(x) for x in grid.envelope]
                                      if grid.envelope is not None else []),
            "initial_state": index[0], "rows": rows}


def compile_head(task, profile=None):
    require(type(task) is Task, "Task required")
    profile = Profile() if profile is None else profile
    require(type(profile) is Profile, "Profile required")
    f = Arithmetic(profile)
    grid = Grid(task, profile, f)
    values, history = solve(grid, profile)
    payload = canonical(document(grid, profile, values))
    if len(payload) > MAX_BYTES:
        raise BudgetExceeded("head byte budget")
    trace = {"policy_evaluations": len(history), "policies": history,
             "grid_steps": grid.steps, "peak_reduced_fraction_bits": f.peak,
             "internal_states": len(grid.internal), "head_sha256":
                 hashlib.sha256(payload).hexdigest()}
    return payload, trace


@dataclass(frozen=True)
class State:
    head_sha256: str
    task_id: str
    runtime_id: str
    row: int


@dataclass(frozen=True, init=False)
class LoadedHead:
    """Admission verifies stored Bellman rows; forward never runs the solver.

    Loading performs bounded exact algebra and orbit construction. A state is
    structurally bound to this payload; it is not authenticated event history.
    """

    payload: bytes
    identity: str
    task_id: str
    initial_row: int
    weights: tuple
    children: tuple
    actions: tuple
    beliefs: tuple

    def __init__(self, payload):
        raw = strict_json(payload)
        require(type(raw) is dict, "head object")
        require(raw.get("schema") == SCHEMA and raw.get("source_sha256") == SOURCE_SHA256
                and raw.get("runtime_id") == RUNTIME_ID, "head source/runtime")
        t = raw.get("task")
        require(type(t) is dict, "task object")
        utilities = t.get("terminal_utilities")
        require(type(utilities) is list and 1 <= len(utilities) <= MAX_TERMINAL_ACTIONS,
                "terminal utilities extent")
        require(all(type(row) is list and len(row) == 2 for row in utilities),
                "terminal utility rows")
        task = Task(parse_ratio(t.get("prior_h0"), INPUT_BITS),
                    parse_ratio(t.get("observation_accuracy"), INPUT_BITS),
                    parse_ratio(t.get("observation_cost"), INPUT_BITS),
                    tuple(tuple(parse_ratio(x, INPUT_BITS) for x in row) for row in utilities))
        p = raw.get("profile")
        require(type(p) is dict and set(p) == set(asdict(Profile())), "profile fields")
        profile = Profile(**p)
        f = Arithmetic(profile)
        grid = Grid(task, profile, f)
        rows = raw.get("rows")
        require(type(rows) is list and len(rows) == len(grid.saved), "rows extent")
        values = {}
        for k, row in zip(grid.saved, rows):
            require(type(row) is dict and type(row.get("index")) is int
                    and row["index"] == k, "row index")
            v = f.check(parse_ratio(row.get("value"), profile.max_fraction_bits))
            require(stop_value(grid, k) <= v <= perfect_value(grid, k), "value range")
            if k in grid.internal:
                values[k] = v
            else:
                require(v == stop_value(grid, k), "forced terminal value")
        expected = document(grid, profile, values)
        require(canonical(expected) == payload, "full stored-head semantics")
        immutable = {
            "payload": payload, "identity": hashlib.sha256(payload).hexdigest(),
            "task_id": task.identity, "initial_row": expected["initial_state"],
            "weights": tuple(tuple(parse_ratio(x, profile.max_fraction_bits)
                                    for x in row["weights"]) for row in rows),
            "children": tuple(tuple(row["children"]) for row in rows),
            "actions": tuple(row["action"] for row in rows),
            "beliefs": tuple(parse_ratio(row["belief_h0"], profile.max_fraction_bits)
                             for row in rows),
        }
        for name, value in immutable.items():
            object.__setattr__(self, name, value)

    def genesis(self):
        return State(self.identity, self.task_id, RUNTIME_ID, self.initial_row)

    def _check(self, state):
        require(type(state) is State
                and all(type(x) is str for x in (state.head_sha256, state.task_id,
                                                 state.runtime_id))
                and state.head_sha256 == self.identity
                and state.task_id == self.task_id and state.runtime_id == RUNTIME_ID,
                "state identity")
        require(type(state.row) is int and 0 <= state.row < len(self.weights),
                "state row")

    def forward(self, state):
        self._check(state)
        row = self.weights[state.row]
        return {"head_sha256": self.identity, "task_id": self.task_id,
                "runtime_id": RUNTIME_ID, "row": state.row,
                "weights": row, "value": max(row), "action": row.index(max(row))}

    def observe(self, state, observation):
        self._check(state)
        require(type(observation) is int and observation in (-1, 1), "observation")
        require(self.actions[state.row] == len(self.weights[state.row]) - 1,
                "terminal state")
        row = self.children[state.row][int(observation == 1)]
        require(0 <= row < len(self.weights), "child row")
        return State(self.identity, self.task_id, RUNTIME_ID, row)

    def restore(self, state_payload):
        raw = strict_json(state_payload)
        require(type(raw) is dict and set(raw) == set(State.__dataclass_fields__),
                "state fields")
        state = State(**raw)
        self._check(state)
        return state

    def save_state(self, state):
        self._check(state)
        return canonical(asdict(state))


def transform_objective(parent_payload, scale, offsets):
    """Rewrite stored Q weights for u'=scale*u+offset[H], c'=scale*c.

    Both payloads pass complete admission; no policy solver is called. A new
    task/head identity and genesis are required. This is a changed objective,
    not evidence of improvement under the parent's objective.
    """
    require(type(scale) is Fraction and scale > 0, "positive exact objective scale")
    require(type(offsets) is tuple and len(offsets) == 2, "two immutable offsets")
    for value in (scale, *offsets):
        require(type(value) is Fraction and
                max(abs(value.numerator).bit_length(), value.denominator.bit_length())
                <= INPUT_BITS, "32-bit exact objective transform")
    parent = LoadedHead(parent_payload)
    raw = strict_json(parent_payload)
    profile = Profile(**raw["profile"])
    f = Arithmetic(profile)
    old = raw["task"]
    utilities = tuple(tuple(parse_ratio(x, INPUT_BITS) for x in row)
                      for row in old["terminal_utilities"])
    task = Task(parse_ratio(old["prior_h0"], INPUT_BITS),
                parse_ratio(old["observation_accuracy"], INPUT_BITS),
                f.mul(scale, parse_ratio(old["observation_cost"], INPUT_BITS)),
                tuple((f.add(f.mul(scale, u0), offsets[0]),
                       f.add(f.mul(scale, u1), offsets[1])) for u0, u1 in utilities))
    require(task.identity != parent.task_id, "objective transform must change task")
    raw["task"], raw["task_id"] = task.document(), task.identity
    for index, row in enumerate(raw["rows"]):
        q = parent.beliefs[index]
        offset = f.add(f.mul(q, offsets[0]), f.mul(f.sub(1, q), offsets[1]))
        weights = tuple(f.add(f.mul(scale, w), offset) for w in parent.weights[index])
        value = max(weights)
        require(weights.index(value) == parent.actions[index], "positive-affine action invariant")
        row["weights"], row["value"] = [ratio(x) for x in weights], ratio(value)
    payload = canonical(raw)
    if len(payload) > MAX_BYTES:
        raise BudgetExceeded("transformed head byte budget")
    edited = LoadedHead(payload)
    require(edited.actions == parent.actions and edited.children == parent.children,
            "positive-affine policy and transition invariant")
    return payload, {
        "parent_head_sha256": parent.identity, "head_sha256": edited.identity,
        "source_sha256": SOURCE_SHA256, "runtime_id": RUNTIME_ID,
        "scale": ratio(scale), "offsets": [ratio(x) for x in offsets],
        "policy_evaluations": 0, "complete_payload_admissions": 2,
        "stored_rows_rewritten": len(edited.weights),
        "peak_reduced_fraction_bits_transform": f.peak,
        "same_objective_improvement_claim": False,
    }
