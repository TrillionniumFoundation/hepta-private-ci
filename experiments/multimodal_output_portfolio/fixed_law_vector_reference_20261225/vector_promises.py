"""Owner-bound public selections carry child risks and work without resetting."""
from dataclasses import dataclass
from vector_contracts import LawViolation, coordinates, work
from vector_solver import Compiled


@dataclass(frozen=True)
class Selection:
    _owner: object
    record: object
    law_ids: tuple
    bounds: tuple
    remaining_work: int
    _parent: object = None
    _event: object = None


def checked(owner, selection):
    if (type(owner) is not Compiled or type(selection) is not Selection
            or selection._owner is not owner or owner._issued.get(id(selection)) is not selection
            or owner._records.get(id(selection.record)) is not selection.record):
        raise ValueError("An issued selection of this exact compiled model and history is required")
    return selection


def _issue(owner, record, ids, bounds, remaining, parent=None, event=None):
    if (owner._records.get(id(record)) is not record or record.law_ids != ids
            or len(bounds) != len(ids) or record.max_work > remaining
            or any(value > bound for value, bound in zip(record.moments, bounds))):
        raise ValueError("A complete same-history witness must meet every carried coordinate and work cap")
    selected = Selection(owner, record, ids, bounds, remaining, parent, event)
    owner._issued[id(selected)] = selected
    return selected


def _best(owner, node_id, ids, bounds, cap, minimum_utility=None):
    choices = [r for r in owner.frontiers.get(node_id, ())
               if r.law_ids == ids and r.max_work <= cap
               and all(v <= b for v, b in zip(r.moments, bounds))
               and (minimum_utility is None or r.utility >= minimum_utility)]
    return min(choices, key=lambda r: (-r.utility, r.ordinal)) if choices else None


def select_root(owner, moment_bounds, work_cap=None):
    if type(owner) is not Compiled:
        raise ValueError("A completed finite compilation is required")
    rows = coordinates(moment_bounds, "root moment promise", positive=True)
    ids = owner.admitted.model.family.law_ids
    if tuple(k for k, _ in rows) != ids:
        raise ValueError("Root promises cannot omit or reorder a declared law")
    cap = owner.root_cap if work_cap is None else work(work_cap)
    if cap > owner.root_cap:
        raise ValueError("A selection cannot expand its compiled hard work class")
    bounds = tuple(v for _, v in rows)
    candidate = _best(owner, owner.admitted.model.root, ids, bounds, cap)
    owner.trace.emit("root_selection", bounds=bounds, work_cap=cap,
                     selected=None if candidate is None else candidate.ordinal)
    return None if candidate is None else _issue(owner, candidate, ids, bounds, cap)


def follow_visible(owner, selected, observation):
    selected = checked(owner, selected)
    if type(observation) is not int or observation not in (0, 1):
        raise ValueError("Only the actual public binary event is accepted")
    record = selected.record
    if not record.children:
        raise ValueError("A stopped witness has no continuation")
    child = record.children[observation]
    if child is None:
        raise LawViolation("The observation is impossible under every still-active fixed law")
    remaining = selected.remaining_work-record.local_work
    owner.trace.emit("follow_visible", parent=record.ordinal, event=observation,
                     child=child.ordinal, active=child.law_ids,
                     carried_bounds=child.moments, remaining_work=remaining)
    return _issue(owner, child, child.law_ids, child.moments, remaining, selected, observation)


def replan(owner, selected):
    selected = checked(owner, selected)
    candidate = _best(owner, selected.record.node_id, selected.law_ids, selected.bounds,
                     selected.remaining_work, selected.record.utility)
    if candidate is None:
        raise AssertionError("The old admitted witness must remain feasible under its own carried promise")
    owner.trace.emit("replan", history=selected.record.node_id, old=selected.record.ordinal,
                     selected=candidate.ordinal, bounds=selected.bounds,
                     remaining_work=selected.remaining_work)
    return _issue(owner, candidate, selected.law_ids, selected.bounds, selected.remaining_work,
                 selected._parent, selected._event)


def replace_child(owner, parent, observation, replacement):
    """Offline complete-witness verification of a lawful local replan."""
    parent, replacement = checked(owner, parent), checked(owner, replacement)
    if (replacement._parent is not parent or replacement._event != observation
            or type(observation) is not int or observation not in (0, 1)):
        raise ValueError("A replacement must originate from this exact parent/event promise")
    children = list(parent.record.children)
    if not children or children[observation] is None:
        raise LawViolation("There is no risk-possible child to replace")
    original = children[observation]
    if (replacement.law_ids != original.law_ids or replacement.bounds != original.moments
            or replacement.remaining_work != parent.remaining_work-parent.record.local_work):
        raise ValueError("The original child promise or remaining work was reset")
    children[observation] = replacement.record
    matches = [r for r in owner.frontiers[parent.record.node_id]
               if r.action_id == parent.record.action_id and r.children == tuple(children)]
    if len(matches) != 1:
        raise ValueError("The complete shared public witness is absent from this finished frontier")
    record = matches[0]
    if record.utility < parent.record.utility:
        raise FloatingPointError("Frozen F64 nominal reassembly decreased; no monotonicity repair is applied")
    return _issue(owner, record, parent.law_ids, parent.bounds, parent.remaining_work,
                 parent._parent, parent._event)


def selection_payload(selection):
    return {"model_id": selection._owner.admitted.model_id,
            "node": selection.record.node_id, "record": selection.record.ordinal,
            "law_ids": selection.law_ids, "bounds": selection.bounds,
            "remaining_work": selection.remaining_work,
            "nominal_utility": selection.record.utility,
            "nominal_zero_extension": selection._owner.admitted.histories[
                selection.record.node_id].zero_nominal_extension}
