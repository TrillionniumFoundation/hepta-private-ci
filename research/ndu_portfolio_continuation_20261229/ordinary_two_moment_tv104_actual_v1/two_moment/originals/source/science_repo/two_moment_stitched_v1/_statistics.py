"""One immutable row/function statistic; imported history remains unverified."""
from ._types import D0, MAX_N, MAX_EVENT, MomentState, _SEAL, made
from ._catalog import bind_scope
from ._work import operation, uint


def statistics(n, s1, s2, last_event, run):
    uint(n, MAX_N, "N", run)
    uint(s1, MAX_N * D0, "S1", run)
    uint(s2, MAX_N * D0 * D0, "S2", run)
    run.work["state_checks"] += 1
    run.work["statistics"] = dict(N=str(n), S1=str(s1), S2=str(s2),
        last_event_id=None, consistency="PENDING")
    if n == 0:
        if s1 != 0 or s2 != 0 or last_event is not None:
            raise ValueError("empty statistics require zero sums and no last event")
    else:
        uint(last_event, MAX_EVENT, "last event id", run)
        if last_event < n - 1:
            raise ValueError("last event cannot support N increasing nonnegative ids")
        run.work["statistics"]["last_event_id"] = str(last_event)
    run.tick("statistics_products")
    limits = (n * D0, n * D0 * D0, D0 * s1, s1 * s1, n * s2)
    run.work["statistics"]["necessary_bounds"] = [str(x) for x in limits]
    if s1 > limits[0] or s2 > limits[2] or limits[3] > limits[4]:
        raise ValueError("necessary moment consistency inequalities fail")
    run.work["statistics"]["consistency"] = "NECESSARY_ALGEBRA_ONLY"
    return limits


def checked_state(epoch, state, run):
    if type(state) is not MomentState or getattr(state, "_seal", None) is not _SEAL:
        raise TypeError("validated MomentState required")
    if state._epoch is not epoch:
        raise ValueError("state requires its original frozen epoch object")
    bind_scope(epoch, state._row, state._function, run)
    limits = statistics(state._n, state._s1, state._s2, state._last_event, run)
    uint(state._imported_prefix_n, state._n, "imported prefix N", run)
    if (type(state._origin) is not str or state._origin not in
            ("LOCAL_APPEND_TRANSITIONS", "IMPORTED_NECESSARY_ONLY")):
        raise ValueError("unknown state origin")
    if state._origin == "LOCAL_APPEND_TRANSITIONS" and state._imported_prefix_n != 0:
        raise ValueError("local state cannot contain an imported prefix")
    if type(state._limits) is not tuple or state._limits != limits:
        raise ValueError("stored statistic bounds changed")
    run.work["input_statistics"] = dict(run.work["statistics"])
    return state


def _state(epoch, row, function, n, s1, s2, last_event, imported, origin, limits, run):
    result = made(MomentState, _epoch=epoch, _row=row, _function=function,
        _n=n, _s1=s1, _s2=s2, _last_event=last_event,
        _imported_prefix_n=imported, _origin=origin, _limits=limits)
    run.work["objects_created"] += 1
    return result


def empty_state(epoch, *, row_index, function_index, work, checkpoint):
    with operation(work, checkpoint, "empty_state") as run:
        row, function = bind_scope(epoch, row_index, function_index, run)
        limits = statistics(0, 0, 0, None, run)
        return run.finish(_state(epoch, row, function, 0, 0, 0, None, 0,
            "LOCAL_APPEND_TRANSITIONS", limits, run))


def import_statistics(epoch, *, row_index, function_index, n, s1, s2,
                      last_event_id, work, checkpoint):
    with operation(work, checkpoint, "import_statistics") as run:
        row, function = bind_scope(epoch, row_index, function_index, run)
        limits = statistics(n, s1, s2, last_event_id, run)
        return run.finish(_state(epoch, row, function, n, s1, s2, last_event_id,
            n, "IMPORTED_NECESSARY_ONLY", limits, run))


def append_observation(epoch, state, *, event_id, u, work, checkpoint):
    with operation(work, checkpoint, "append_observation") as run:
        old = checked_state(epoch, state, run)
        uint(event_id, MAX_EVENT, "event id", run)
        uint(u, D0, "observation u", run)
        if old._n == MAX_N:
            raise ValueError("observation count exhausted")
        if old._last_event is not None and event_id <= old._last_event:
            raise ValueError("event id must strictly increase from the supplied state")
        run.work["observation"] = dict(event_id=str(event_id), u=str(u))
        run.tick("before_append_arithmetic")
        n, s1, s2 = old._n + 1, old._s1 + u, old._s2 + u * u
        run.work["local_append_arithmetic_completed"] += 1
        limits = statistics(n, s1, s2, event_id, run)
        result = _state(epoch, old._row, old._function, n, s1, s2, event_id,
            old._imported_prefix_n, old._origin, limits, run)
        return run.finish(result)
