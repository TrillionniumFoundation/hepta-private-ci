"""Compile authored task lifecycle knowledge to the existing integer ProgramCell."""
from dataclasses import dataclass, replace
import hashlib
import json
from itertools import product

import numpy as np

from ..compiler import compile_program
from ..numeric import Weights, Step, forward, _integer
from ...foundation_20261227.editor import apply
from .objects import _int

EVENTS = ("start", "candidate", "missing", "ambiguous", "verified", "no_effect", "uncertain", "tick", "cancel")
OUTPUTS = ("observe", "act", "verify", "complete", "stop", "wait")
STATES = ("armed", "pending", "done", "failed")


def source(recover):
    if type(recover) is not bool:
        raise ValueError("recover must be explicit Boolean")
    active = {"armed": True, "done": False, "failed": False}
    rules = [
        ("cancel", "cancel", {"done": False}, {"armed": False, "pending": False, "failed": True}, ["stop"]),
        ("start", "start", {"armed": False, "done": False, "failed": False}, {"armed": True}, ["observe"]),
        ("confirmed", "verified", {**active, "pending": True}, {"pending": False, "done": True, "armed": False}, ["complete"]),
        ("uncertain", "uncertain", active, {"pending": False, "failed": True, "armed": False}, ["stop"]),
        ("retry", "no_effect", {**active, "pending": True},
         {"pending": False} if recover else {"pending": False, "failed": True, "armed": False},
         ["observe"] if recover else ["stop"]),
        ("act", "candidate", {**active, "pending": False}, {"pending": True}, ["act"]),
        ("pending", "candidate", {**active, "pending": True}, {}, ["verify"]),
        ("missing", "missing", {**active, "pending": False}, {}, ["observe"]),
        ("ambiguous", "ambiguous", {**active, "pending": False}, {}, ["wait"]),
        ("verify", "tick", {**active, "pending": True}, {}, ["verify"]),
        ("wait", "tick", {**active, "pending": False}, {}, ["wait"]),
    ]
    return {"schema": "hepta.program-cell.source.v1", "state": list(STATES),
            "events": list(EVENTS), "outputs": list(OUTPUTS), "initial": [0] * 4,
            "rules": [dict(id=i, event=e, when=w, set=s, emit=o) for i, e, w, s, o in rules]}


@dataclass(frozen=True)
class Model:
    """Immutable program plus a directly written 2-by-5 F32 geometric head."""
    program: Weights
    point_bytes: bytes

    def __post_init__(self):
        if not isinstance(self.program, Weights) or type(self.point_bytes) is not bytes or len(self.point_bytes) != 40:
            raise ValueError("validated program and ten F32 words required")
        if (self.program.state_width, self.program.event_width, self.program.output_width) != (4, 9, 6):
            raise ValueError("object-task program dimensions must be (4, 9, 6)")
        p = self.point_matrix
        if not np.isfinite(p).all() or np.any(p < 0) or np.any(p > 1):
            raise ValueError("point head must be finite convex weights")
        if (np.any(p[0, :2] <= 0) or np.any(p[0, :2] >= 1)
                or np.any(p[1, 2:4] <= 0) or np.any(p[1, 2:4] >= 1)
                or p[0, 2:].any() or p[1, :2].any() or p[1, 4] != 0
                or float(p[0, :2].sum(dtype=np.float64)) != 1
                or float(p[1, 2:4].sum(dtype=np.float64)) != 1):
            raise ValueError("point head must stay inside the observed bounding box")

    @property
    def point_matrix(self):
        return np.frombuffer(self.point_bytes, dtype="<f4").reshape(2, 5)

    @property
    def identity(self):
        return hashlib.sha256(self.program.canonical_bytes() + self.point_bytes).hexdigest()

    @classmethod
    def authored(cls, *, recover=False, x_fraction=.5, y_fraction=.5):
        for value in (x_fraction, y_fraction):
            if type(value) not in (int, float) or not 0 < value < 1:
                raise ValueError("strictly interior finite fractions required")
        requested = (x_fraction, y_fraction)
        # A shared 24-bit dyadic grid makes both F32 complements exact. Ordinary
        # decimal fractions are rounded, including the two strictly interior ends.
        denominator = 2**24
        x_fraction, y_fraction = (min(denominator-1, max(1, round(value*denominator))) / denominator
                                  for value in requested)
        target = np.array([[1-x_fraction, x_fraction, 0, 0], [0, 0, 1-y_fraction, y_fraction]])
        head, receipt = apply(np.zeros((2, 5)), np.eye(5)[:, :4], target, np.eye(5)[:, 4:],
                              tolerance=1e-7, dtype=np.float32)
        model = cls(compile_program(source(recover)).weights, head.astype("<f4").tobytes())
        receipt.update(point_fraction_quantization="nearest interior dyadic; denominator=2**24",
                       requested_fractions=list(requested), compiled_fractions=[x_fraction, y_fraction])
        return model, receipt

    def point(self, bounds):
        if type(bounds) is not tuple or len(bounds) != 4:
            raise ValueError("immutable four-coordinate bounds required")
        x0, y0, x1, y1 = (_int(value, -16384, 16384) for value in bounds)
        if x1 <= x0 or y1 <= y0:
            raise ValueError("positive bounds required")
        point = tuple(float(x) for x in self.point_matrix.astype(np.float64) @ [x0, x1, y0, y1, 1])
        if not x0 < point[0] < x1 or not y0 < point[1] < y1:
            raise ValueError("point head must produce a strictly interior point")
        return point

    def dumps(self):
        return (json.dumps({"schema": "hepta.object-task.model.v1", "program": self.program.to_dict(),
                            "point_f32_le": self.point_bytes.hex(), "identity": self.identity},
                           sort_keys=True, separators=(",", ":")) + "\n").encode()

    @classmethod
    def loads(cls, raw):
        from ..numeric import _unique_object
        if type(raw) is not bytes or not 0 < len(raw) <= 131072:
            raise ValueError("bounded model bytes required")
        obj = json.loads(raw, object_pairs_hook=_unique_object)
        if (type(obj) is not dict or set(obj) != {"schema", "program", "point_f32_le", "identity"}
                or obj["schema"] != "hepta.object-task.model.v1"
                or type(obj["point_f32_le"]) is not str or type(obj["identity"]) is not str):
            raise ValueError("model schema mismatch")
        model = cls(Weights.from_dict(obj["program"]), bytes.fromhex(obj["point_f32_le"]))
        if model.identity != obj["identity"] or model.dumps() != raw:
            raise ValueError("noncanonical or changed model")
        return model

    def step(self, state, event, *, kernel=None):
        if type(event) is not str or event not in EVENTS:
            raise ValueError("declared object-task event required")
        if not isinstance(state, (tuple, list)) or len(state) != len(STATES):
            raise ValueError("state shape mismatch")
        state = tuple(_integer(value, 0, 1, "state") for value in state)
        if kernel is not None and not callable(kernel):
            raise ValueError("callable program kernel required")
        result = (forward if kernel is None else kernel)(self.program, state, EVENTS.index(event))
        if (not isinstance(result, Step) or not isinstance(result.state, (tuple, list))
                or not isinstance(result.output, (tuple, list))
                or len(result.state) != len(STATES) or len(result.output) != len(OUTPUTS)):
            raise ValueError("program kernel returned an invalid state/output shape")
        next_state = tuple(_integer(value, 0, 1, "result state") for value in result.state)
        output = tuple(_integer(value, 0, 1, "result output") for value in result.output)
        return next_state, tuple(name for name, on in zip(OUTPUTS, output) if on)


def differentiate_recovery(parent):
    """Copy a frozen parent and edit one numeric no-effect rule column.

    Only (state=(1,1,0,0), event=no_effect) may change. All other 143
    state/event transitions, guards, initial state and point bytes are protected.
    Already differentiated parents produce an identical separate child.
    This function does not call the source compiler or regenerate parent weights.
    """
    if not isinstance(parent, Model):
        raise ValueError("frozen object-task parent Model required")
    before_bytes = parent.dumps()
    weights = parent.program
    event_index = EVENTS.index("no_effect")
    guard = (1, 1, -1, -1) + tuple(int(i == event_index) for i in range(len(EVENTS)))
    width, count = weights.state_width + weights.event_width, weights.rule_count
    rows = [row for row in range(count)
            if weights.guard_weights[row*width:(row+1)*width] == guard and weights.guard_bias[row] == -2]
    if len(rows) != 1:
        raise ValueError("one exact pending no-effect rule required")
    row = rows[0]
    updates = tuple(weights.update_weights[state*count+row] for state in range(len(STATES)))
    outputs = tuple(weights.output_weights[out*count+row] for out in range(len(OUTPUTS)))
    strict = ((-1, -1, 0, 1), (0, 0, 0, 0, 1, 0))
    recovery = ((0, -1, 0, 0), (1, 0, 0, 0, 0, 0))
    if (updates, outputs) not in (strict, recovery):
        raise ValueError("strict or already-recovery no-effect rule required")
    copied = {name: list(getattr(weights, name)) for name in ("update_weights", "output_weights")}
    edits = []
    for name, index, expected, replacement in (
            ("update_weights", row, -1, 0),
            ("update_weights", 3*count+row, 1, 0),
            ("output_weights", row, 0, 1),
            ("output_weights", 4*count+row, 1, 0)):
        old = copied[name][index]
        if old == replacement:
            continue
        if old != expected:
            raise ValueError("unexpected parent coefficient")
        copied[name][index] = replacement
        edits.append(dict(array=name, index=index, before=old, after=replacement))
    child_weights = replace(weights, **{name: tuple(values) for name, values in copied.items()})
    child = Model(child_weights, parent.point_bytes)
    allowed_state = (1, 1, 0, 0)
    expected_before = ((0, 0, 0, 1), strict[1]) if (updates, outputs) == strict else ((1, 0, 0, 0), recovery[1])
    protected, changed = [], []
    for state in product((0, 1), repeat=len(STATES)):
        events = []
        for index, event in enumerate(EVENTS):
            old = forward(weights, state, index)
            new = forward(child_weights, state, index)
            if state == allowed_state and index == event_index:
                if ((old.state, old.output) != expected_before
                        or (new.state, new.output) != ((1, 0, 0, 0), recovery[1])):
                    raise ValueError("no-effect rule is shadowed or has incompatible behavior")
                if old != new:
                    changed.append(dict(state=list(state), event=event,
                                        before=dict(state=list(old.state), output=list(old.output)),
                                        after=dict(state=list(new.state), output=list(new.output))))
            else:
                if old != new:
                    raise ValueError("differentiation changed a protected transition")
                events.append(event)
        protected.append(dict(state=list(state), events=events))
    if parent.dumps() != before_bytes:
        raise ValueError("parent changed during differentiation")
    receipt = dict(schema="hepta.object-task.differentiation.v1",
                   method="copied parent arrays; explicit four-coefficient no-effect edit",
                   parent_model_id=parent.identity, child_model_id=child.identity,
                   parent_program_id=weights.identity, child_program_id=child_weights.identity,
                   preserved_point_sha256=hashlib.sha256(parent.point_bytes).hexdigest(),
                   allowed_transitions=[dict(state=list(allowed_state), event="no_effect")],
                   protected_transitions=protected, protected_transition_count=143,
                   all_transitions_checked=144, changed_transitions=changed,
                   edits=edits, changed_coefficients=len(edits),
                   gradient_steps=0, optimizer_steps=0, idempotent=not edits)
    return child, receipt
