"""A new wrapper profile; all actual witnesses/selections belong to one complete owner."""
from dataclasses import dataclass
from reuse_dependencies import reference
from reuse_index import best

ref = reference()
_OWNERS = {}


def checked(owner):
    if type(owner) is not ReusedCompiled or _OWNERS.get(id(owner)) is not owner:
        raise ValueError("An issued completed exact-reuse owner is required")
    return owner._complete


@dataclass(frozen=True, slots=True)
class ReusedCompiled:
    _complete: object
    index: object
    index_certificates: object
    execution: object
    cache_entries: tuple

    @property
    def records(self):
        return checked(self).records

    @property
    def frontiers(self):
        return checked(self).frontiers

    @property
    def ledger(self):
        return checked(self).ledger

    @property
    def admitted(self):
        return checked(self).admitted

    def select_root(self, moment_bounds, work_cap=None):
        owner = checked(self)
        rows = ref.contracts.coordinates(moment_bounds, "root moment promise", positive=True)
        ids = owner.admitted.model.family.law_ids
        if tuple(k for k, _ in rows) != ids:
            raise ValueError("Root promises cannot omit or reorder a declared law")
        cap = owner.root_cap if work_cap is None else ref.contracts.work(work_cap)
        if cap > owner.root_cap:
            raise ValueError("A selection cannot expand its compiled hard work class")
        bounds = tuple(v for _, v in rows)
        candidate = best(self.index, owner.admitted.model.root, ids, bounds, cap)
        owner.trace.emit("indexed_root_selection", bounds=bounds, work_cap=cap,
                         selected=None if candidate is None else candidate.ordinal)
        return None if candidate is None else ref.promises._issue(owner, candidate, ids, bounds, cap)

    def against_baseline(self, baseline):
        owner = checked(self)
        if (type(baseline) is not ref.solver.Record or owner._records.get(id(baseline)) is not baseline
                or baseline.node_id != owner.admitted.model.root):
            raise ValueError("The baseline must be a complete root witness from this exact compilation")
        return self.select_root(tuple(zip(baseline.law_ids, baseline.moments)))

    def commit_baseline(self, baseline):
        return checked(self).commit_baseline(baseline)

    def follow_visible(self, selected, observation):
        return ref.promises.follow_visible(checked(self), selected, observation)

    def replan(self, selected):
        owner = checked(self)
        selected = ref.promises.checked(owner, selected)
        candidate = best(self.index, selected.record.node_id, selected.law_ids, selected.bounds,
                         selected.remaining_work, selected.record.utility)
        if candidate is None:
            raise AssertionError("The complete old witness remains feasible under its own promise")
        owner.trace.emit("indexed_replan", old=selected.record.ordinal, selected=candidate.ordinal,
                         bounds=selected.bounds, remaining_work=selected.remaining_work)
        return ref.promises._issue(owner, candidate, selected.law_ids, selected.bounds,
                                   selected.remaining_work, selected._parent, selected._event)

    def replace_child(self, parent, observation, replacement):
        return ref.promises.replace_child(checked(self), parent, observation, replacement)


def _wrap(complete, index, certificates, execution, cache_entries):
    result = ReusedCompiled(complete, index, certificates, execution, cache_entries)
    _OWNERS[id(result)] = result
    return result
