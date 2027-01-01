"""Raw library deltas and solver work relations; no arithmetic-kernel calls."""
from .q_contract import WORK_KINDS


def counters(fixed, elementary):
    value = {**{"fixed." + k: v for k, v in fixed.WORK.items()},
             **{"elementary." + k: v for k, v in elementary.WORK.items()}}
    expected = {"fixed.integer_square_root_calls", "elementary.h_evaluations",
        "elementary.cosh_series_terms", "elementary.log_series_terms",
        "elementary.inverse_calls", "elementary.inverse_point_calls",
        "elementary.inverse_iterations"}
    if set(value) != expected or any(type(v) is not int or v < 0 for v in value.values()):
        raise ValueError("LIBRARY_COUNTER_SCHEMA")
    return value


def delta(before, after):
    if set(before) != set(after) or any(after[k] < before[k] for k in before):
        raise ValueError("LIBRARY_COUNTER_RESET")
    return {k: after[k] - before[k] for k in before}


def solver_work(work, observed, limit, deadline):
    if type(work) is not dict:
        raise ValueError("MISSING_ORIGINAL_SOLVER_WORK")
    for key in ("reserved_units", "attempted_units", "reservation_limit",
                "metered_entries", "elapsed_ns", "deadline_ns"):
        if type(work.get(key)) is not int or work[key] < 0:
            raise ValueError("SOLVER_WORK_INTEGER")
    if (work["reservation_limit"] != limit or work["deadline_ns"] != deadline
            or not work["reserved_units"] <= limit
            or work["attempted_units"] < work["reserved_units"]):
        raise ValueError("SOLVER_WORK_LIMIT")
    kinds, library = work["by_kind"], work["library_observed"]
    if (type(kinds) is not dict or not set(kinds) <= WORK_KINDS
            or any(type(v) is not int or v < 0 for v in kinds.values())
            or sum(kinds.values()) != work["reserved_units"]
            or type(library) is not dict or set(library) - set(observed)
            or any(library.get(k, 0) != v for k, v in observed.items())):
        raise ValueError("SOLVER_WORK_CROSSLINK")
    if work["expired"] is not False or work["secondary_types"] != ():
        raise ValueError("SOLVER_WORK_FAILURE_FLAG")
