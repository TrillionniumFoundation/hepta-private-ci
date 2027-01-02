"""One-input local repair using the existing finite integer constraint solver."""
from dataclasses import dataclass
import hashlib
from itertools import product

from ...numeric import _integer, forward
from ...repair import Obligation, RepairRejected, propose
from ..policy import Model


def bits(values, width, label):
    if type(values) not in (tuple, list) or len(values) != width:
        raise ValueError(label + ": binary vector shape")
    return tuple(_integer(v, 0, 1, label) for v in values)


@dataclass(frozen=True)
class Target:
    state: tuple
    event: int
    next_state: tuple
    output: tuple

    def __post_init__(self):
        object.__setattr__(self, "state", bits(self.state, 4, "state"))
        object.__setattr__(self, "next_state", bits(self.next_state, 4, "next state"))
        object.__setattr__(self, "output", bits(self.output, 6, "output"))
        _integer(self.event, 0, 8, "event")

    @classmethod
    def from_dict(cls, value):
        if type(value) is not dict or set(value) != {"state", "event", "next_state", "output"}:
            raise ValueError("target field keys")
        return cls(**value)

    def to_dict(self):
        return dict(state=list(self.state), event=self.event,
                    next_state=list(self.next_state), output=list(self.output))


def repair_model(parent, target, *, max_changed_coordinates, max_l1):
    """Protect every other binary input and minimize entrywise integer L1.

    This function knows no failure case, semantic event name, rule name or
    expected coefficient. Guards and the observed input choose the editable
    column. A shared-column incompatibility is a refusal, not a wider edit.
    The returned model is a proposal for a fresh owner, never live adoption.
    """
    if type(parent) is not Model or type(target) is not Target:
        raise ValueError("validated immutable parent and target required")
    weights = parent.program
    width = weights.state_width + weights.output_width
    _integer(max_changed_coordinates, 0, width, "changed-coordinate budget")
    _integer(max_l1, 0, 2 * weights.state_width + weights.output_width, "L1 budget")
    before = parent.dumps()
    original = forward(weights, target.state, target.event)
    selected = tuple(i for i, on in enumerate(original.active) if on)
    if len(selected) > 1:
        raise AssertionError("first-match architecture returned multiple active columns")
    obligations, old_steps = [], {}
    for state in product((0, 1), repeat=weights.state_width):
        for event in range(weights.event_width):
            old = forward(weights, state, event)
            old_steps[state, event] = old
            allowed = (state, event) == (target.state, target.event)
            obligations.append(Obligation(state, event,
                target.next_state if allowed else old.state,
                target.output if allowed else old.output,
                "explicit-target" if allowed else "protected-parent-transition"))
    if not selected:
        if (original.state, original.output) != (target.next_state, target.output):
            raise RepairRejected("target has no active column under the frozen guards")
        candidate = weights
        solver = dict(editable_rules=[], changed_parameters=[], obligation_count=len(obligations),
                      coordinate_candidates_checked=0, objective="minimum entrywise L1 change",
                      gradient_calls=0, optimizer_steps=0)
    else:
        proposal = propose(weights, obligations, selected)
        candidate, solver = proposal.candidate, proposal.report()
    differences = tuple((name, i, old, new)
        for name in ("update_weights", "output_weights")
        for i, (old, new) in enumerate(zip(getattr(weights, name), getattr(candidate, name)))
        if old != new)
    distance = sum(abs(new - old) for _, _, old, new in differences)
    if len(differences) > max_changed_coordinates or distance > max_l1:
        raise RepairRejected("minimum feasible edit exceeds the declared change budget")
    child = Model(candidate, parent.point_bytes)
    changed_transitions = []
    for (state, event), old in old_steps.items():
        new = forward(child.program, state, event)
        if (state, event) != (target.state, target.event) and old != new:
            raise AssertionError("protected transition changed after materialization")
        if old != new:
            changed_transitions.append(dict(state=list(state), event=event,
                before=dict(state=list(old.state), output=list(old.output)),
                after=dict(state=list(new.state), output=list(new.output))))
    if parent.dumps() != before or child.point_bytes != parent.point_bytes:
        raise AssertionError("parent or protected geometric bytes changed")
    return child, dict(schema="hepta.object-task.trace-repair.edit.v1",
        parent_model_id=parent.identity, child_model_id=child.identity,
        parent_program_id=weights.identity, child_program_id=child.program.identity,
        point_sha256=hashlib.sha256(parent.point_bytes).hexdigest(),
        target=target.to_dict(), editable_rules=list(selected), solver=solver,
        changes=[dict(field=f, index=i, before=b, after=a) for f, i, b, a in differences],
        changed_coordinate_count=len(differences), entrywise_l1=distance,
        protected_transition_count=len(obligations) - 1,
        checked_transition_count=len(obligations), changed_transitions=changed_transitions,
        parent_unchanged=True, point_bytes_unchanged=True,
        adoption="fresh_session_only", production_adoption=False)
