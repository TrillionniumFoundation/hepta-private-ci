"""Integer weight-only recurrent program cell; no rule text is consumed here."""
from dataclasses import dataclass
import hashlib
import json


SCHEMA = "hepta.program-cell.numeric.v1"
DIMENSIONS = ("state_width", "event_width", "output_width", "rule_count")
ARRAYS = ("initial_state", "guard_weights", "guard_bias", "update_weights", "output_weights")
MAX_BYTES = 131_072


def _integer(value, lower, upper, name):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(f"{name}: expected integer in [{lower}, {upper}]")
    return value


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


@dataclass(frozen=True)
class Weights:
    state_width: int
    event_width: int
    output_width: int
    rule_count: int
    initial_state: tuple
    guard_weights: tuple
    guard_bias: tuple
    update_weights: tuple
    output_weights: tuple

    def __post_init__(self):
        n = _integer(self.state_width, 1, 32, "state_width")
        e = _integer(self.event_width, 1, 16, "event_width")
        o = _integer(self.output_width, 1, 32, "output_width")
        r = _integer(self.rule_count, 1, 128, "rule_count")
        lengths = (n, r * (n + e), r, n * r, o * r)
        bounds = ((0, 1), (-1, 1), (-n, 0), (-1, 1), (0, 1))
        for name, length, bound in zip(ARRAYS, lengths, bounds):
            values = getattr(self, name)
            if not isinstance(values, (tuple, list)) or len(values) != length:
                raise ValueError(f"{name}: wrong array length")
            values = tuple(_integer(x, *bound, name) for x in values)
            object.__setattr__(self, name, values)
        for row in range(r):
            weights = self.guard_weights[row * (n + e):(row + 1) * (n + e)]
            if any(x not in (0, 1) for x in weights[n:]) or sum(weights[n:]) != 1:
                raise ValueError("each guard must bind exactly one event")
            if self.guard_bias[row] != -sum(x == 1 for x in weights[:n]):
                raise ValueError("guard bias is not a canonical conjunction")

    @classmethod
    def from_dict(cls, value):
        if type(value) is not dict or set(value) != {"schema", *DIMENSIONS, *ARRAYS}:
            raise ValueError("numeric field keys mismatch")
        if value["schema"] != SCHEMA:
            raise ValueError("numeric schema mismatch")
        return cls(**{key: value[key] for key in (*DIMENSIONS, *ARRAYS)})

    @classmethod
    def from_bytes(cls, raw):
        if type(raw) is not bytes or len(raw) > MAX_BYTES:
            raise ValueError("numeric artifact exceeds bounded byte input")
        return cls.from_dict(json.loads(raw, object_pairs_hook=_unique_object))

    def to_dict(self):
        return {"schema": SCHEMA,
                **{name: getattr(self, name) for name in DIMENSIONS},
                **{name: list(getattr(self, name)) for name in ARRAYS}}

    def canonical_bytes(self):
        return (json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")) + "\n").encode()

    @property
    def identity(self):
        return hashlib.sha256(self.canonical_bytes()).hexdigest()

    @property
    def signal_width(self):
        return max(self.event_width, self.state_width + self.output_width)

    @property
    def parameter_count(self):
        return sum(len(getattr(self, name)) for name in ARRAYS if name != "initial_state")


@dataclass(frozen=True)
class Step:
    state: tuple
    output: tuple
    guards: tuple
    active: tuple


def forward(weights, state, event):
    """Dense integer affine/threshold layers with fixed first-match competition."""
    if not isinstance(weights, Weights):
        raise TypeError("validated numeric weights required")
    n, e, r = weights.state_width, weights.event_width, weights.rule_count
    if not isinstance(state, (tuple, list)) or len(state) != n:
        raise ValueError("state shape mismatch")
    state = tuple(_integer(x, 0, 1, "state") for x in state)
    event = _integer(event, 0, e - 1, "event")
    x = state + tuple(int(i == event) for i in range(e))
    guards = tuple(int(sum(w * v for w, v in zip(
        weights.guard_weights[i * (n + e):(i + 1) * (n + e)], x))
        + weights.guard_bias[i] >= 1) for i in range(r))
    # This lower triangular competition is fixed architecture, not task logic.
    active = tuple(int(guards[i] - sum(guards[:i]) >= 1) for i in range(r))
    next_state = tuple(int(state[j] + sum(w * a for w, a in zip(
        weights.update_weights[j * r:(j + 1) * r], active)) >= 1) for j in range(n))
    output = tuple(int(sum(w * a for w, a in zip(
        weights.output_weights[j * r:(j + 1) * r], active)) >= 1)
        for j in range(weights.output_width))
    return Step(next_state, output, guards, active)


def run(weights, events, initial=None):
    state = weights.initial_state if initial is None else tuple(initial)
    receipts = []
    for event in events:
        receipt = forward(weights, state, event)
        receipts.append(receipt)
        state = receipt.state
    return tuple(receipts)
