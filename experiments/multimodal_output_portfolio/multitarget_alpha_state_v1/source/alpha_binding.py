"""Bounded saved-point joins, not a certificate of Python object provenance."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
import re
import sys

from multitarget_control.profile import Profile

ROOT_TOLERANCE = 4e-14
JOIN_TOLERANCE = 256*sys.float_info.epsilon
FIELDS = (
    "value", "policy", "gradient", "initial_gradient", "gamma_full",
    "first_state", "last_state", "deadline", "late_rhs", "late",
    "late_roots", "outer_root", "root_rhs", "outer_slope", "weights",
    "late_factors", "mean", "variance", "atom_values", "event_probabilities",
    "risk_scale", "risk_partials", "late_slopes", "first_curve_values_slopes",
    "last_curve_values_slopes", "initial_partial_scope",
)


def scalar(value, name):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise ValueError("finite saved scalar required: "+name)
    return float(value)


def vector(value, size, name):
    if not isinstance(value, (list, tuple)) or len(value) != size:
        raise ValueError("fixed saved vector shape required: "+name)
    return [scalar(v, name) for v in value]


def matrix(value, rows, columns, name):
    if not isinstance(value, (list, tuple)) or len(value) != rows:
        raise ValueError("fixed saved matrix shape required: "+name)
    return [vector(row, columns, name) for row in value]


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def close(left, right, name):
    if abs(left-right) > JOIN_TOLERANCE*(1+abs(left)+abs(right)):
        raise ValueError("saved algebraic join failed: "+name)


def root_gate(root, value, name):
    if not isinstance(root, (list, tuple)) or len(root) != 3:
        raise ValueError("saved root triple required: "+name)
    x, residual = scalar(root[0], name), scalar(root[1], name)
    updates = root[2]
    if isinstance(updates, bool) or not isinstance(updates, int) or not 0 <= updates <= 64:
        raise ValueError("saved root iteration count outside original cap: "+name)
    if x != value or abs(residual) > ROOT_TOLERANCE*(1+abs(x)):
        raise ValueError("saved root residual not accepted: "+name)
    return {"name": name, "value": x, "observed_residual": residual,
            "updates": updates, "accepted": True, "formal_enclosure": False}


def accepted_solution(profile, solution):
    if not isinstance(solution, dict) or solution.get("schema") != "ndu.multi-target-initial-afw.v1":
        raise ValueError("original multi-target solve result required")
    if canonical(solution.get("profile")) != canonical(profile.binding()):
        raise ValueError("solve/profile binding mismatch")
    gate = solution.get("final_gate")
    if (solution.get("complete") is not True or solution.get("status") != "ObservedGapAccepted"
            or solution.get("first_error") is not None or not isinstance(gate, dict)
            or gate.get("accepted") is not True):
        raise ValueError("only an original accepted complete solve can supply an envelope proxy")
    checks = gate.get("checks")
    expected = {"dyadic_policy_feasible", "observed_policy_feasible", "full_twenty_dimensional_gap",
                "full_minus_proxy_matches_row_gaps", "proxy_close_to_full", "late_actual_row_gaps",
                "nonpositive_layers"}
    if not isinstance(checks, dict) or set(checks) != expected or any(v is not True for v in checks.values()):
        raise ValueError("original complete final-gate checks required")
    point = solution["final"]
    if not -1e-12 <= scalar(point["gamma_full"], "gamma_full") <= 1e-8:
        raise ValueError("saved full20D gap is outside the original acceptance gate")
    gaps = vector(point["weighted_row_gaps_observed"], 4, "row_gaps")
    if (min(gaps) < -1e-12 or max(gaps) > 5e-11
            or abs(scalar(point["gap_decomposition_error"], "gap_decomposition")) > 5e-11
            or abs(scalar(point["gamma_difference"], "gamma_difference")) > 5e-11):
        raise ValueError("saved late/proxy joins fail the original acceptance gate")
    return point


def bind(profile, point, forward_id, progress):
    if not isinstance(profile, Profile):
        raise TypeError("original immutable Profile required")
    if not isinstance(point, dict):
        raise TypeError("original full/reduced saved point required")
    if not isinstance(forward_id, str) or re.fullmatch(r"[A-Za-z0-9_./:-]{1,192}", forward_id) is None:
        raise ValueError("bounded caller forward label required")
    progress["phase"] = "saved_shapes"
    q = matrix(point["policy"], 5, 4, "policy")
    gradient = matrix(point["gradient"], 5, 4, "gradient")
    vector(point["initial_gradient"], 4, "initial_gradient")
    scalar(point["gamma_full"], "gamma_full")
    value = scalar(point["value"], "value")
    scalar(point["root_rhs"], "root_rhs")
    first = vector(point["first_state"], 4, "first_state")
    last = matrix(point["last_state"], 4, 4, "last_state")
    deadline = vector(point["deadline"], 4, "deadline")
    late = vector(point["late"], 4, "late")
    vector(point["late_rhs"], 4, "late_rhs")
    atoms = vector(point["atom_values"], 8, "atom_values")
    probabilities = vector(point["event_probabilities"], 8, "event_probabilities")
    if atoms != deadline+late or probabilities != list(profile.probability):
        raise ValueError("saved event order, atom, or complete law mismatch")
    if max(deadline+late+[value]) > 1e-12:
        raise ValueError("original nonpositive layer gate required")
    early = sum((Fraction(v) for v in q[0]), Fraction())
    slacks = [1-early-sum((Fraction(v) for v in row), Fraction()) for row in q[1:]]
    if min(v for row in q for v in row) < 0 or min(slacks) < 0:
        raise ValueError("saved full20D policy is not dyadically feasible")
    for i in range(4):
        if first[i] != math.fsum((profile.initial[i], q[0][i])):
            raise ValueError("first state is not from the bound profile and policy")
        if not 0 <= first[i] <= profile.length[i]:
            raise ValueError("first state outside declared absolute box")
        for j in range(4):
            if last[j][i] != math.fsum((profile.initial[i], q[0][i], q[j+1][i])):
                raise ValueError("late state is not from the bound profile and policy")
            if not 0 <= last[j][i] <= profile.length[i]:
                raise ValueError("late state outside declared absolute box")

    # All five original residual gates precede every H-slope division in this adapter.
    progress["phase"] = "saved_root_residuals"
    roots = point["late_roots"]
    if not isinstance(roots, (tuple, list)) or len(roots) != 4:
        raise ValueError("four original late root triples required")
    root_checks = []
    progress["accepted_root_residuals"] = root_checks
    for j in range(4):
        root_checks.append(root_gate(roots[j], late[j], "late_"+str(j)))
    root_checks.append(root_gate(point["outer_root"], value, "outer"))

    progress["phase"] = "saved_slopes_and_risk_joins"
    outer = scalar(point["outer_slope"], "outer_slope")
    slopes = vector(point["late_slopes"], 4, "late_slopes")
    a, b = profile.h_linear, profile.h_curvature
    # a+b is also valid for tiny positive F64 values allowed by the original gate.
    if any(not a-b <= slope <= a+b for slope in slopes+[outer]):
        raise ValueError("saved implicit slope outside global positive bounds")
    weights = vector(point["weights"], 8, "weights")
    factors = vector(point["late_factors"], 4, "late_factors")
    partials = vector(point["risk_partials"], 8, "risk_partials")
    mean, variance = scalar(point["mean"], "mean"), scalar(point["variance"], "variance")
    scale = scalar(point["risk_scale"], "risk_scale")
    if scale < 1 or variance < 0 or min(weights+factors+partials) <= 0:
        raise ValueError("strict positive saved risk weights/scale required")
    close(mean, math.fsum(p*v for p, v in zip(probabilities, atoms)), "mean")
    close(scale*scale, 1+variance/profile.dt, "risk_scale_squared")
    for e in range(8):
        close(weights[e]*outer, partials[e], "event_weight")
        close(partials[e], probabilities[e]*(1-profile.risk_weight*(atoms[e]-mean)/scale), "risk_partial")
    for j in range(4):
        close(factors[j]*slopes[j], weights[j+4], "late_factor")
    curves = matrix(point["first_curve_values_slopes"], 4, 2, "first_curves")
    rows = point["last_curve_values_slopes"]
    if not isinstance(rows, (tuple, list)) or len(rows) != 4:
        raise ValueError("four late curve rows required")
    late_curves = [matrix(row, 4, 2, "late_curves") for row in rows]
    for row in [curves]+late_curves:
        if any(not -JOIN_TOLERANCE <= h <= 1+JOIN_TOLERANCE or hs <= 0 for h, hs in row):
            raise ValueError("saved curve values or slopes outside declared box")
    if not isinstance(point["initial_partial_scope"], str) or len(point["initial_partial_scope"]) > 256:
        raise ValueError("bounded original partial scope required")
    snapshot = {"profile": profile.binding(), "forward_label": forward_id,
                "point": {name: deepcopy(point[name]) for name in FIELDS}}
    encoded = canonical(snapshot)
    if len(encoded) > 32768:
        raise ValueError("saved point binding exceeds the fixed 32 KiB cap")
    progress["binding_bytes"] = len(encoded)
    progress["binding_sha256"] = hashlib.sha256(encoded).hexdigest()
    return {"q": q, "gradient": gradient, "first": first, "last": last,
            "curves": curves, "late_curves": late_curves, "weights": weights,
            "factors": factors, "outer_slope": outer, "snapshot": snapshot,
            "root_checks": root_checks, "binding_sha256": progress["binding_sha256"]}
