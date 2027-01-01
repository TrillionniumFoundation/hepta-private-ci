"""Fixed-P0 moment backups with signed child gradients and closed-box endpoints."""
from categorical256_ndu_interval_v1 import interval_fixed as f
from .inherited_arithmetic import BOX

SIGNED_GRADIENT_BOX = f.Interval(-f.SCALE, f.SCALE)
VARIANCE_BOX = f.Interval(0, 81 * f.SCALE // 4)
TILT_FACTOR_BOX = f.Interval(0, 2 * f.SCALE)


def _moments(values, probabilities, a, progress):
    progress.completed["moments_started"] = progress.completed.get("moments_started", 0) + 1
    mean = second = f.ZERO
    for probability, value in zip(probabilities, values):
        mean = a.call("add", mean, a.call("mul", probability, value))
        second = a.call("add", second, a.call("mul", probability, a.call("square", value)))
    lo, hi = a.trace.step("hull_scan",
        lambda: (min(x.lo for x in values), max(x.hi for x in values)), 2 * len(values))
    mean = a.call("intersect", mean, a.interval(lo, hi))
    variance = a.call("intersect",
        a.call("sub", second, a.call("square", mean)), VARIANCE_BOX)
    progress.completed["moments"] = progress.completed.get("moments", 0) + 1
    return mean, variance


def _phi(units, probabilities, a, progress):
    progress.completed["phi_started"] = progress.completed.get("phi_started", 0) + 1
    values = tuple(a.call("point", x) for x in units)
    mean, variance = _moments(values, probabilities, a, progress)
    s = a.call("sqrt_bounds", a.call("add", f.ONE, variance))
    value = a.call("intersect", a.call("sub", mean,
        a.call("mul", f.BETA, a.call("sub", s, f.ONE))), BOX)
    progress.completed["phi_calls"] = progress.completed.get("phi_calls", 0) + 1
    return value


def backup(index, node, fee, k, a, progress):
    progress.completed["backups_started"] = progress.completed.get("backups_started", 0) + 1
    record = dict(children=node.children, probabilities=progress.laws[index], fee=fee,
                  coefficients=[], gradient=[f.ZERO] * k)
    progress.node_records[index] = record
    values = tuple(a.call("intersect", progress.nodes[child][0], BOX)
                   for child in node.children)
    gradients = tuple(progress.nodes[child][1] for child in node.children)
    probabilities = record["probabilities"]
    record["lower"] = _phi(tuple(x.lo for x in values), probabilities, a, progress)
    record["upper"] = _phi(tuple(x.hi for x in values), probabilities, a, progress)
    record["rhs"] = a.call("sub",
        a.interval(record["lower"].lo, record["upper"].hi), fee)
    progress.completed["inverse_attempts"] = progress.completed.get("inverse_attempts", 0) + 1
    record["value"] = a.inverse(record["rhs"])
    progress.completed["inverse_calls"] = progress.completed.get("inverse_calls", 0) + 1
    mean, variance = _moments(values, probabilities, a, progress)
    record.update(mean=mean, variance=variance)
    record["risk_scale"] = a.call("sqrt_bounds", a.call("add", f.ONE, variance))
    record["slope"] = a.slope(record["value"])
    for probability, value, gradient in zip(probabilities, values, gradients):
        factor = a.call("intersect", a.call("sub", f.ONE,
            a.call("div", a.call("mul", f.BETA, a.call("sub", value, mean)),
                   record["risk_scale"])), TILT_FACTOR_BOX)
        coefficient = a.call("div", a.call("mul", probability, factor), record["slope"])
        record["coefficients"].append(coefficient)
        for j in range(k):
            record["gradient"][j] = a.call("add", record["gradient"][j],
                                          a.call("mul", coefficient, gradient[j]))
    gradient = tuple(a.call("intersect", x, SIGNED_GRADIENT_BOX)
                     for x in record["gradient"])
    result = (record["value"], gradient)
    progress.nodes[index] = result
    progress.completed["backups"] = progress.completed.get("backups", 0) + 1
    a.trace.step("backup_complete", lambda: result)
    return result
