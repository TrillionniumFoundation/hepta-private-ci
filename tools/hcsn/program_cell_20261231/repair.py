"""Finite constraint inversion of isolated rule columns, without gradients."""
from dataclasses import dataclass, replace

from .numeric import Weights, forward, _integer


class RepairRejected(ValueError):
    """No permitted column edit satisfies the supplied boundary conditions."""


@dataclass(frozen=True)
class Obligation:
    state: tuple
    event: int
    next_state: tuple
    output: tuple
    label: str


@dataclass(frozen=True)
class Proposal:
    parent_sha256: str
    candidate: Weights
    editable_rules: tuple
    changed_parameters: tuple
    obligation_count: int
    coordinate_candidates_checked: int

    def report(self):
        return dict(parent_sha256=self.parent_sha256, candidate_sha256=self.candidate.identity,
                    editable_rules=list(self.editable_rules),
                    changed_parameters=[dict(field=f, index=i, before=b, after=a)
                                        for f, i, b, a in self.changed_parameters],
                    obligation_count=self.obligation_count,
                    coordinate_candidates_checked=self.coordinate_candidates_checked,
                    gradient_calls=0, optimizer_steps=0,
                    objective="minimum entrywise L1 change on independent finite coordinates")


def protected_columns_equal(parent, candidate, protected):
    if not isinstance(parent, Weights) or not isinstance(candidate, Weights):
        return False
    for name in ("state_width", "event_width", "output_width", "rule_count",
                 "initial_state", "guard_weights", "guard_bias"):
        if getattr(parent, name) != getattr(candidate, name):
            return False
    r = parent.rule_count
    for col in protected:
        _integer(col, 0, r - 1, "protected rule")
        for field, width in (("update_weights", parent.state_width),
                             ("output_weights", parent.output_width)):
            if any(getattr(parent, field)[row * r + col] !=
                   getattr(candidate, field)[row * r + col] for row in range(width)):
                return False
    return True


def propose(parent, obligations, editable_rules):
    if not isinstance(parent, Weights):
        raise TypeError("validated parent weights required")
    r = parent.rule_count
    editable = tuple(_integer(i, 0, r - 1, "editable rule") for i in editable_rules)
    if not editable or len(set(editable)) != len(editable):
        raise ValueError("nonempty unique editable rule mask required")
    obligations = tuple(obligations)
    if not 1 <= len(obligations) <= 4096:
        raise ValueError("obligation count outside bounded domain")
    grouped = {}
    for item in obligations:
        if not isinstance(item, Obligation) or type(item.label) is not str:
            raise ValueError("typed labeled obligation required")
        actual = forward(parent, item.state, item.event)
        for values, width in ((item.next_state, parent.state_width), (item.output, parent.output_width)):
            if not isinstance(values, tuple) or len(values) != width:
                raise ValueError("boundary shape mismatch")
            for value in values:
                _integer(value, 0, 1, "boundary bit")
        selected = next((i for i, value in enumerate(actual.active) if value), None)
        if selected not in editable:
            if (actual.state, actual.output) != (item.next_state, item.output):
                raise RepairRejected("immutable or unmatched transition contradicts target")
        else:
            grouped.setdefault(selected, []).append(item)
    updates, outputs = list(parent.update_weights), list(parent.output_weights)
    examined = 0
    for col, records in grouped.items():
        for row in range(parent.state_width):
            index, feasible = row * r + col, []
            for value in (-1, 0, 1):
                examined += 1
                if all(int(item.state[row] + value >= 1) == item.next_state[row] for item in records):
                    feasible.append(value)
            if not feasible:
                raise RepairRejected("incompatible state boundary conditions")
            old = updates[index]
            updates[index] = min(feasible, key=lambda value: (abs(value - old), abs(value), value))
        for row in range(parent.output_width):
            targets = {item.output[row] for item in records}
            if len(targets) != 1:
                raise RepairRejected("incompatible output boundary conditions")
            outputs[row * r + col] = targets.pop()
    candidate = replace(parent, update_weights=tuple(updates), output_weights=tuple(outputs))
    if not protected_columns_equal(parent, candidate, (i for i in range(r) if i not in editable)):
        raise AssertionError("materialized edit violates the exact protection subspace")
    for item in obligations:
        actual = forward(candidate, item.state, item.event)
        if (actual.state, actual.output) != (item.next_state, item.output):
            raise AssertionError("materialized edit fails its boundary obligation")
    changed = tuple((name, i, old, new) for name in ("update_weights", "output_weights")
                    for i, (old, new) in enumerate(zip(getattr(parent, name), getattr(candidate, name)))
                    if old != new)
    return Proposal(parent.identity, candidate, tuple(sorted(editable)), changed, len(obligations), examined)


def merge_disjoint(parent, proposals):
    """Compose isolated children of one immutable parent; overlaps are rejected."""
    proposals = tuple(proposals)
    if not proposals:
        raise ValueError("at least one child required")
    owned = set()
    updates, outputs = list(parent.update_weights), list(parent.output_weights)
    for child in proposals:
        if not isinstance(child, Proposal) or child.parent_sha256 != parent.identity:
            raise RepairRejected("child does not bind this exact parent")
        mask = set(child.editable_rules)
        if owned & mask:
            raise RepairRejected("overlapping rule ownership")
        if not protected_columns_equal(parent, child.candidate,
                                       (i for i in range(parent.rule_count) if i not in mask)):
            raise RepairRejected("child modifies an unowned column or frozen guard")
        for col in mask:
            _integer(col, 0, parent.rule_count - 1, "child rule")
            for row in range(parent.state_width):
                i = row * parent.rule_count + col
                updates[i] = child.candidate.update_weights[i]
            for row in range(parent.output_width):
                i = row * parent.rule_count + col
                outputs[i] = child.candidate.output_weights[i]
        owned.update(mask)
    return replace(parent, update_weights=tuple(updates), output_weights=tuple(outputs))
