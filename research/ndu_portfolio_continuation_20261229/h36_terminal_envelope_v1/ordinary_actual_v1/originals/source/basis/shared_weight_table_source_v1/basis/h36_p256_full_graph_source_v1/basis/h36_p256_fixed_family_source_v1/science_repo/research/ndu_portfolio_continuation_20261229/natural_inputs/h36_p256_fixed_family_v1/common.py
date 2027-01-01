"""Caller-owned work and bounded partial records; no work or clock is constructed."""
from .inherited_work import Work
from .selection import need, encode

MAX_TRACE_STEPS = 5200


def begin(work, trace, inputs):
    need(type(trace) is dict and not trace, "FRESH_CALLER_TRACE")
    trace.update(work=work, inputs=inputs, attempted=[], completed=0,
        last_value=None, provisional=None, returned=False, primary=None,
        primary_traceback=None, secondary=[])


def entry(work, trace):
    need(isinstance(work, Work), "PINNED_SHARED_M4_WORK_REQUIRED")
    need(type(work.limit) is int and 0 <= work.limit <= 100000000
         and type(work.units) is int and 0 <= work.units <= work.limit
         and all(type(x) is int and 0 <= x < 1 << 63
                 for x in (work.calls, work.attempted_units, work.started_ns))
         and type(work.deadline_ns) is int and work.deadline_ns.bit_length() <= 63
         and type(work.expired) is bool, "ORIGINAL_FINITE_WORK_STATE")
    need(type(work.secondary) is list and len(work.secondary) <= 16
         and all(type(x) is str and len(x) <= 128 for x in work.secondary),
         "ORIGINAL_SECONDARY_TYPE_CAP")
    need(type(work.by_kind) is dict and len(work.by_kind) <= 256
         and type(work.library_observed) is dict and len(work.library_observed) <= 16,
         "BOUNDED_CALLER_WORK_MAPS")
    for mapping in (work.by_kind, work.library_observed):
        need(all(type(k) is str and 1 <= len(k) <= 128 and type(v) is int
                 and 0 <= v < 1 << 63 for k, v in mapping.items()), "WORK_MAP_FIELDS")
    need(sum(work.by_kind.values()) == work.units, "NONREFUNDABLE_WORK_LEDGER")
    work.check()
    trace["work_before"] = work.snapshot()
    encode(trace["work_before"], 65536)
    work.check()


def step(work, trace, label, function, units=1):
    need(len(trace["attempted"]) < MAX_TRACE_STEPS, "TRACE_STEP_CAP")
    trace["attempted"].append(label)
    work.check()
    work.take("h36_p256." + label, units)
    value = function()
    trace["last_value"] = value
    trace["completed"] += 1
    work.check()
    return value


def fail(trace, error):
    trace["primary"], trace["primary_traceback"] = error, error.__traceback__
