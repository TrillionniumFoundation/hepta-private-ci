"""Caller-owned work and bounded first-error/late-return evidence."""
from .work_gate import finite_work

MAX_CALLS = 512


class ControlInputError(ValueError):
    pass


def begin(work, trace, label):
    if type(trace) is not dict or trace:
        raise ControlInputError("fresh empty trace required")
    trace.update(label=label, returned=False, calls=[], actual_counts={},
                 primary=None, primary_traceback=None, secondary=[],
                 diagnostic_lost=False, stage="entry")
    binding = finite_work(work, 192)
    trace["entry_units_before"] = work.units
    trace["work_binding"] = binding
    trace["work_admitted"] = True
    work.take("input_work_gate", 65536)
    trace["work_before"] = work.snapshot()
    work.check()


def retained_call(work, trace, kind, reservation, function, retain):
    work.take("capture_entry", 64)
    if len(trace["calls"]) >= MAX_CALLS:
        raise ControlInputError("finite call record capacity")
    row = dict(kind=kind, attempted=False, local_returned=False,
               outer_completed=False, value=None, retained=None)
    trace["calls"].append(row)
    trace["stage"] = kind

    def call(_):
        row["attempted"] = True
        counts = trace["actual_counts"]
        counts[kind] = counts.get(kind, 0) + 1
        value = function()
        row["value"] = value
        row["local_returned"] = True
        row["retained"] = retain(value)
        return value

    value = work.atomic(kind, reservation, call, None)
    work.take("capture_exit", 32)
    work.check()
    row["outer_completed"] = True
    return value, row["retained"]


def remember_failure(trace, work, primary):
    """Never let diagnostics replace the exception being re-raised by the caller."""
    if type(trace) is not dict or "secondary" not in trace:
        return
    try:
        trace["primary"] = primary
        trace["primary_traceback"] = primary.__traceback__
    except BaseException:
        pass
    def snapshot():
        if trace.get("work_admitted") is not True:
            trace["work_snapshot_omitted"] = "work_not_admitted"
            return
        finite_work(work, 256)
        trace["work_after_failure"] = work.snapshot()
    tasks = (
        ("failed_flag", lambda: trace.update(returned=False)),
        ("primary_type", lambda: trace.update(primary_type=type(primary).__name__)),
        ("primary_message", lambda: trace.update(primary_message=str(primary)[:4096])),
        ("work_after_failure", snapshot),
    )
    for stage, task in tasks:
        try:
            task()
        except BaseException as secondary:
            try:
                if len(trace["secondary"]) < 16:
                    trace["secondary"].append((stage, secondary, secondary.__traceback__))
                else:
                    trace["diagnostic_lost"] = True
            except BaseException:
                try:
                    trace["diagnostic_lost"] = True
                except BaseException:
                    pass


def call_records(trace):
    return tuple(dict(kind=r["kind"], attempted=r["attempted"],
                      local_returned=r["local_returned"],
                      outer_completed=r["outer_completed"])
                 for r in trace["calls"])
