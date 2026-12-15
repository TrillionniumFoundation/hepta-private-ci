"""Physical execution costs, distinct from one logical episode's utility.

These intervals cover the supplied execution records. A controller must also
provide every started attempt that produced no readable checkpoint. Startup,
wall-clock rent and unlisted operations are not part of the registered tariff.
"""
from fractions import Fraction as F

from analyze import NAMES, costs_for


def price_counts(counts, task, profile):
    tariff = costs_for(task, profile)
    if any(type(counts.get(k, 0)) is not int or counts.get(k, 0) < 0 for k in NAMES):
        raise ValueError("invalid accumulated resource counter")
    return sum((tariff.prices[j]*counts.get(k, 0) for j, k in enumerate(NAMES)), F(0))


def vector(counts):
    if set(counts) != set(NAMES) or any(type(v) is not int or v < 0 for v in counts.values()):
        raise ValueError("physical execution requires a complete nonnegative integer vector")
    return dict(counts)


def add(vectors):
    result = dict.fromkeys(NAMES, 0)
    for item in vectors:
        checked = vector(item)
        for k in NAMES:
            result[k] += checked[k]
    return result


def interval(value, n):
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or any(type(x) is not int for x in value) or not 0 <= value[0] < value[1] <= n):
        raise ValueError("invalid physical execution interval")
    return value[0], value[1]


def additional_development_bill(records, task, profile):
    """Price controller-provided bounds for otherwise unrepresented training jobs.

    The launch record must establish the claimed execution upper bound. This
    reader checks the record's shape and arithmetic, not its external truth.
    """
    ids, lower, upper = set(), [], []
    for record in records:
        identity, sha = record.get("execution_id"), record.get("launch_record_sha256")
        if not isinstance(identity, str) or not identity or identity in ids:
            raise ValueError("unrepresented training process is duplicated or unnamed")
        if (not isinstance(sha, str) or len(sha) != 64
                or any(c not in "0123456789abcdef" for c in sha)):
            raise ValueError("unrepresented training process lacks a launch record")
        lo, hi = vector(record["physical_cost_lower"]), vector(record["physical_cost_upper"])
        if any(lo[k] > hi[k] for k in NAMES):
            raise ValueError("training cost interval is reversed")
        ids.add(identity)
        lower.append(lo)
        upper.append(hi)
    return dict(physical_cost_lower=price_counts(add(lower), task, profile),
        physical_cost_upper=price_counts(add(upper), task, profile),
        execution_ids=sorted(ids), records=list(records),
        bound_basis="controller launch/resource records; external completeness required")


def audit_bill(audit, profile, metadata=None, unreported_executions=()):
    """Validate merged counters without charging a checkpoint twice.

Optional unreported_executions are controller records for started processes
    without a readable artifact: execution_id, trial_interval, and a SHA256 of
    the launch record. Hashes bind the records; they do not authenticate them.
    """
    metadata = metadata or {}
    task = audit["task"]
    caps = dict(zip(NAMES, costs_for(task, profile).caps))
    plan = audit["dispatch_plan"]
    ordered = list(plan)
    n = len(plan)
    if audit.get("plan_total_trials", n) != n:
        raise ValueError("physical accounting changed the logical plan size")
    if audit.get("episode_operation_bounds", caps) != caps:
        raise ValueError("physical accounting changed registered episode caps")
    unique = {}
    for row in audit["rows"]:
        key = row["episode_id"]
        if key not in plan or key in unique:
            raise ValueError("duplicate or unplanned logical receipt")
        q = vector(row["op_counts"])
        if any(q[k] > caps[k] for k in NAMES):
            raise ValueError("logical receipt exceeds one-episode caps")
        unique[key] = q
    logical_known = add(unique.values())
    if "physical_executions" in audit:
        executions = audit["physical_executions"]
        if not isinstance(executions, list) or not executions:
            raise ValueError("merged physical execution records are absent")
        merged = True
    else:
        merged = False
        start, stop = interval(audit.get("trial_interval", [0, n]), n)
        if list(unique) != ordered[start:start+len(unique)] or len(unique) > stop-start:
            raise ValueError("one execution must report its original contiguous prefix")
        execution_id = metadata.get("execution_id")
        if "trial_interval" in audit and not execution_id:
            raise ValueError("v2 execution lacks a physical process identity")
        # v1 had one physical process. It cannot silently represent v2 retries.
        execution_id = execution_id or "legacy-single-process"
        tail = stop-start-len(unique)
        executions = [dict(execution_id=execution_id, trial_interval=[start, stop],
            reported_rows=len(unique), unreported_tail_trials=tail,
            physical_cost_lower=logical_known,
            physical_cost_upper={k: logical_known[k]+tail*caps[k] for k in NAMES})]
    lower_parts, upper_parts, ids = [], [], set()
    reported, unknown = 0, 0
    for execution in executions:
        identity = execution["execution_id"]
        if not isinstance(identity, str) or not identity or identity in ids:
            raise ValueError("duplicate physical process accounting")
        ids.add(identity)
        start, stop = interval(execution["trial_interval"], n)
        count = execution["reported_rows"]
        if type(count) is not int or not 0 <= count <= stop-start:
            raise ValueError("invalid reported physical row count")
        tail = stop-start-count
        if execution["unreported_tail_trials"] != tail:
            raise ValueError("unknown attempt tail was removed")
        lo, hi = vector(execution["physical_cost_lower"]), vector(execution["physical_cost_upper"])
        if any(lo[k] > count*caps[k] or hi[k] != lo[k]+tail*caps[k] for k in NAMES):
            raise ValueError("physical cost interval is not its stated bounded tail")
        lower_parts.append(lo)
        upper_parts.append(hi)
        reported += count
        unknown += tail
    supplied_lower, supplied_upper = add(lower_parts), add(upper_parts)
    if merged and (vector(audit["physical_cost_lower"]) != supplied_lower
                   or vector(audit["physical_cost_upper"]) != supplied_upper):
        raise ValueError("merged physical totals do not sum their executions")
    if reported < len(unique) or any(supplied_lower[k] < logical_known[k] for k in NAMES):
        raise ValueError("reported physical executions undercount unique observed work")
    extra_records = []
    for execution in unreported_executions:
        identity, sha = execution.get("execution_id"), execution.get("launch_record_sha256")
        if not isinstance(identity, str) or not identity or identity in ids:
            raise ValueError("unreported process is duplicated or unnamed")
        if (not isinstance(sha, str) or len(sha) != 64
                or any(c not in "0123456789abcdef" for c in sha)):
            raise ValueError("unreported process lacks its bound launch record")
        start, stop = interval(execution["trial_interval"], n)
        ids.add(identity)
        tail = stop-start
        lower_parts.append(dict.fromkeys(NAMES, 0))
        upper_parts.append({k: tail*caps[k] for k in NAMES})
        unknown += tail
        extra_records.append(dict(execution))
    actual_lower, actual_upper = add(lower_parts), add(upper_parts)
    pending = n-len(unique)
    remaining = {k: pending*caps[k] for k in NAMES}
    repeated = {k: supplied_lower[k]-logical_known[k] for k in NAMES}
    price = lambda q: price_counts(q, task, profile)
    return dict(physical_cost_lower=price(actual_lower), physical_cost_upper=price(actual_upper),
        physical_counts_lower=actual_lower, physical_counts_upper=actual_upper,
        physical_execution_count=len(ids), physical_execution_ids=sorted(ids),
        reported_physical_rows=reported, unique_reported_logical_rows=len(unique),
        duplicate_reported_rows=reported-len(unique), unknown_attempt_tail_trials=unknown,
        reported_duplicate_cost=price(repeated),
        unknown_attempt_cost_upper=price({k: actual_upper[k]-actual_lower[k] for k in NAMES}),
        logical_once_cost_lower=price(logical_known),
        logical_once_cost_upper=price(add([logical_known, remaining])),
        missing_logical_trials=pending, additional_unreported_executions=extra_records,
        completion_without_new_failures_upper=price(add([actual_upper, remaining])),
        bound_scope="provided physical attempts, conditional on a complete started-job inventory",
        unlisted_hardware_and_wall_clock_costs_included=False)
