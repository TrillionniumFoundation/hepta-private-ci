"""Finite exact-input intervals for a semantic-feedback exponential field.

Only the pinned public Gaussian192 exponential and Budget are reused.
No Gaussian-density interpretation or numerical work at import.
"""
from dataclasses import dataclass
from fractions import Fraction as F

import gaussian_dyadic_reference as exp_ref

PROFILE = "semantic-feedback-exponential-interval-v1"
EXPONENTIAL_DEPENDENCY_SHA256 = "8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c"
MAX_BASIS, MAX_CLASSES, MAX_DIM, MAX_ROWS = 8, 8, 8, 16
INPUT_BITS, WORK_BITS, TEMP_BITS, GRID_BITS = 128, 8192, 16386, 192


class ProfileRefusal(ValueError):
    def __init__(self, code, work, category="input"):
        super().__init__(code)
        self.code, self.category, self.receipt = code, category, work.record()


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F


@dataclass(frozen=True)
class Field:
    H: tuple
    beta: tuple
    B: tuple
    T: F
    sigma: F
    nu: F
    delta: F
    p: int


def _budget(work):
    if work is None:
        return exp_ref.Budget()
    if type(work) is not exp_ref.Budget:
        raise TypeError("budget must be the pinned public Budget")
    return work


def _need(ok, code, work, category="input"):
    work.charge("profile_check")
    if not ok:
        raise ProfileRefusal(code, work, category)


def _number(x, work, external=False):
    _need(type(x) is F, "explicit_fraction_required", work)
    bits = INPUT_BITS if external else WORK_BITS
    _need(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= bits,
          "input_bits" if external else "working_bits", work, "budget")
    return x


def _fraction(n, d, work):
    work.charge("rational_normalization")
    _need(max(abs(n).bit_length(), abs(d).bit_length()) <= TEMP_BITS,
          "temporary_bits", work, "budget")
    _need(d != 0, "zero_denominator", work)
    return _number(F(n, d), work)


def _add(a, b, work):
    work.charge("rational_add")
    return _fraction(a.numerator*b.denominator+b.numerator*a.denominator,
                     a.denominator*b.denominator, work)


def _sub(a, b, work):
    return _add(a, -b, work)


def _mul(a, b, work):
    work.charge("rational_multiply")
    return _fraction(a.numerator*b.numerator, a.denominator*b.denominator, work)


def _div(a, b, work):
    work.charge("rational_divide")
    return _fraction(a.numerator*b.denominator, a.denominator*b.numerator, work)


def _sum(values, work):
    result = F(0)
    for x in values:
        result = _add(result, x, work)
    return result


def _dot(a, b, work):
    return _sum((_mul(x, y, work) for x, y in zip(a, b)), work)


def _iv(lo, hi, work):
    lo, hi = _number(lo, work), _number(hi, work)
    _need(lo <= hi, "unordered_interval", work)
    if lo == hi:
        return Interval(lo, hi)
    work.charge("outward_interval_grid", 2)
    scale = 1 << GRID_BITS
    lower = (lo.numerator*scale)//lo.denominator
    upper = -((-hi.numerator*scale)//hi.denominator)
    return Interval(_fraction(lower, scale, work), _fraction(upper, scale, work))


def _iadd(a, b, work):
    return _iv(_add(a.lo, b.lo, work), _add(a.hi, b.hi, work), work)


def _scale(q, a, work):
    lo, hi = _mul(q, a.lo, work), _mul(q, a.hi, work)
    return _iv(min(lo, hi), max(lo, hi), work)


def _times(a, b, work):
    values = [_mul(x, y, work) for x in (a.lo, a.hi) for y in (b.lo, b.hi)]
    return _iv(min(values), max(values), work)


def _isum(values, work):
    result = Interval(F(0), F(0))
    for x in values:
        result = _iadd(result, x, work)
    return result


def _normalize(terms, work):
    total = _isum(terms, work)
    _need(total.lo > 0 and all(x.lo >= 0 for x in terms),
          "positive_normalizer_unavailable", work, "precision")
    result = []
    for x in terms:
        value = _iv(_div(x.lo, total.hi, work),
                    min(F(1), _div(x.hi, total.lo, work)), work)
        result.append(Interval(max(F(0), value.lo), min(F(1), value.hi)))
    return tuple(result)


def _validate(field, work):
    _need(type(field) is Field, "field_type", work)
    _need(type(field.B) is tuple and 1 <= len(field.B) <= MAX_BASIS,
          "basis_shape", work)
    _need(type(field.B[0]) is tuple and 1 <= len(field.B[0]) <= MAX_CLASSES,
          "class_shape", work)
    k, v = len(field.B), len(field.B[0])
    _need(type(field.H) is tuple and 1 <= len(field.H) <= MAX_DIM, "H_shape", work)
    d = len(field.H)
    _need(type(field.beta) is tuple and len(field.beta) == k, "beta_shape", work)
    _need(type(field.p) is int and 1 <= field.p <= 53, "storage_precision", work)
    for value in (field.T, field.sigma, field.nu, field.delta):
        _number(value, work, True)
        _need(value > 0, "positive_parameter", work)
    _need(field.delta < F(1, v), "delta_domain", work)
    for row in field.H:
        _need(type(row) is tuple and len(row) == v, "H_rectangular", work)
        for value in row:
            _number(value, work, True)
    for value in field.beta:
        _number(value, work, True)
    for row in field.B:
        _need(type(row) is tuple and len(row) == v, "B_rectangular", work)
        for value in row:
            _number(value, work, True)
            _need(value >= field.delta, "B_floor", work)
            _need((1 << field.p) % value.denominator == 0, "B_grid", work)
        _need(_sum(row, work) == 1, "B_simplex", work)
    sigma2 = _mul(field.sigma, field.sigma, work)
    lam = _div(sigma2, field.nu, work)
    directions = tuple(tuple(_dot(row, hrow, work) for hrow in field.H)
                       for row in field.B)
    norms = tuple(_dot(row, row, work) for row in directions)
    return {"k": k, "v": v, "d": d, "sigma2": sigma2, "lam": lam,
            "directions": directions, "norms": norms}


def _point(x, d, work):
    _need(type(x) is tuple and len(x) == d, "point_shape", work)
    for value in x:
        _number(value, work, True)


def _label(label, classes, work):
    _need(type(label) is int and 0 <= label < classes, "label", work)


def _row(field, time, x, info, work):
    factor = _div(_mul(info["sigma2"], time, work),
                  _mul(F(2), _mul(info["lam"], info["lam"], work), work), work)
    logits = tuple(_sub(_sub(beta, _div(_dot(v, x, work), info["lam"], work), work),
                        _mul(factor, norm, work), work)
                   for beta, v, norm in zip(field.beta, info["directions"], info["norms"]))
    highest = max(logits)
    terms = []
    for q in logits:
        enclosed = exp_ref.exp_negative_bounds(_sub(highest, q, work), budget=work)
        terms.append(Interval(enclosed.lo, enclosed.hi))
    gates = _normalize(tuple(terms), work)
    upper = _sub(F(1), _mul(F(info["v"]-1), field.delta, work), work)
    semantic = []
    for v in range(info["v"]):
        value = _isum((_scale(field.B[j][v], gates[j], work)
                       for j in range(info["k"])), work)
        lo, hi = max(field.delta, value.lo), min(upper, value.hi)
        _need(lo <= hi, "semantic_enclosure_intersection", work)
        semantic.append(Interval(lo, hi))
    return logits, tuple(terms), gates, tuple(semantic)


def _posterior(field, terms, label, work):
    return _normalize(tuple(_scale(field.B[j][label], value, work)
                            for j, value in enumerate(terms)), work)


def field_row(field, time, x, label=None, *, budget=None):
    """Enclose ideal p/R/Z/drift; optional label gives the same-parent posterior."""
    work = _budget(budget)
    info = _validate(field, work)
    _number(time, work, True)
    _need(F(0) <= time <= field.T, "time_domain", work)
    _point(x, info["d"], work)
    if label is not None:
        _label(label, info["v"], work)
    logits, terms, gates, semantic = _row(field, time, x, info, work)
    pairs = [(j, k, _times(gates[j], gates[k], work))
             for j in range(info["k"]) for k in range(j+1, info["k"])]
    prefactor = _div(-field.sigma, info["lam"], work)
    z = []
    for v in range(info["v"]):
        row = []
        for a in range(info["d"]):
            values = []
            for j, k, probability in pairs:
                work.charge("covariance_pair")
                coefficient = _mul(_sub(field.B[j][v], field.B[k][v], work),
                                   _sub(info["directions"][j][a],
                                        info["directions"][k][a], work), work)
                values.append(_scale(coefficient, probability, work))
            row.append(_scale(prefactor, _isum(values, work), work))
        z.append(tuple(row))
    drift = tuple(_scale(-field.nu, _isum(
        (_scale(info["directions"][j][a], gates[j], work)
         for j in range(info["k"])), work), work) for a in range(info["d"]))
    return {"profile": PROFILE, "logits": logits, "gates": gates, "R": semantic,
            "Z": tuple(z), "drift": drift,
            "posterior": None if label is None else _posterior(field, terms, label, work),
            "budget": work.record()}


def parent_statistics(field, xs, labels, raw_weights, *, budget=None):
    """Fresh current-parent mean gradients; zero weight has no mean objective."""
    work = _budget(budget)
    info = _validate(field, work)
    _need(type(xs) is tuple and 1 <= len(xs) <= MAX_ROWS, "sample_shape", work)
    _need(type(labels) is tuple and type(raw_weights) is tuple
          and len(labels) == len(xs) == len(raw_weights), "sample_alignment", work)
    for x, y, weight in zip(xs, labels, raw_weights):
        _point(x, info["d"], work)
        _label(y, info["v"], work)
        _number(weight, work, True)
        _need(weight >= 0, "negative_weight", work)
    weight = _sum(raw_weights, work)
    binding = {"parent": field, "xs": xs, "labels": labels, "raw_weights": raw_weights}
    if weight == 0:
        return {"status": "zero_weight", "W": weight, "g_beta": None, "g_B": None,
                "L_star": None, "binding": binding, "budget": work.record()}
    zero = Interval(F(0), F(0))
    counts = [[zero for _ in range(info["v"])] for _ in range(info["k"])]
    gbeta = [zero for _ in range(info["k"])]
    gB = [[zero for _ in range(info["v"])] for _ in range(info["k"])]
    posteriors, norm_sum = [], F(0)
    for x, y, raw_weight in zip(xs, labels, raw_weights):
        if raw_weight == 0:
            posteriors.append(None)
            continue
        _, terms, gates, _ = _row(field, F(0), x, info, work)
        posterior = _posterior(field, terms, y, work)
        posteriors.append(posterior)
        z = tuple(_div(_sum((_mul(field.H[a][v], x[a], work)
                            for a in range(info["d"])), work), info["lam"], work)
                  for v in range(info["v"]))
        norm_sum = _add(norm_sum, _mul(raw_weight, _dot(z, z, work), work), work)
        for j in range(info["k"]):
            difference = _iadd(gates[j], _scale(F(-1), posterior[j], work), work)
            gbeta[j] = _iadd(gbeta[j], _scale(raw_weight, difference, work), work)
            counts[j][y] = _iadd(counts[j][y], _scale(raw_weight, posterior[j], work), work)
            for v in range(info["v"]):
                factor = _mul(-raw_weight, z[v], work)
                gB[j][v] = _iadd(gB[j][v], _scale(factor, difference, work), work)
    inverse_weight = _div(F(1), weight, work)
    for j in range(info["k"]):
        for v in range(info["v"]):
            emission = _scale(_div(F(-1), field.B[j][v], work), counts[j][v], work)
            gB[j][v] = _scale(inverse_weight, _iadd(gB[j][v], emission, work), work)
    curvature = _add(_mul(F(1, 2), _add(F(1), _div(norm_sum, weight, work), work), work),
                     _div(F(1), _mul(field.delta, field.delta, work), work), work)
    return {"status": "enclosed", "W": weight,
            "raw_counts": tuple(tuple(row) for row in counts), "posteriors": tuple(posteriors),
            "g_beta": tuple(_scale(inverse_weight, g, work) for g in gbeta),
            "g_B": tuple(tuple(row) for row in gB), "L_star": curvature,
            "binding": binding, "budget": work.record()}


def _update_contract(parent, candidate, box, c, work):
    old, new = _validate(parent, work), _validate(candidate, work)
    fixed = ("H", "T", "sigma", "nu", "delta", "p")
    _need(all(getattr(parent, k) == getattr(candidate, k) for k in fixed)
          and len(parent.B) == len(candidate.B), "fixed_profile_mismatch", work)
    _point(box, old["d"], work)
    _need(all(x >= 0 for x in box), "negative_box_radius", work)
    _number(c, work, True)
    _need(F(0) < c < F(1), "coefficient_retention_domain", work)
    _need(all(new_value >= _mul(c, old_value, work)
              for row0, row1 in zip(parent.B, candidate.B)
              for old_value, new_value in zip(row0, row1)),
          "coefficient_retention_rejected", work, "policy")
    return old, new


def _oscillation(parent, candidate, box, old, new, work):
    delta_beta = tuple(_sub(a, b, work) for a, b in zip(candidate.beta, parent.beta))
    delta_v = tuple(tuple(_sub(a, b, work) for a, b in zip(v1, v0))
                    for v0, v1 in zip(old["directions"], new["directions"]))
    delta_norm = tuple(_sub(a, b, work) for a, b in zip(new["norms"], old["norms"]))
    factor = _div(_mul(old["sigma2"], parent.T, work),
                  _mul(F(2), _mul(old["lam"], old["lam"], work), work), work)
    omega = F(0)
    for j in range(old["k"]):
        for k in range(old["k"]):
            support = _sum((_mul(radius, abs(_sub(a, b, work)), work)
                            for radius, a, b in zip(box, delta_v[j], delta_v[k])), work)
            at_zero = _add(_sub(delta_beta[j], delta_beta[k], work),
                           _div(support, old["lam"], work), work)
            at_T = _sub(at_zero, _mul(factor,
                                      _sub(delta_norm[j], delta_norm[k], work), work), work)
            omega = max(omega, at_zero, at_T)
    return omega


def _retained(omega, c, work):
    bound = exp_ref.exp_negative_bounds(omega, budget=work)
    lower = max(bound.lo, F(0), _sub(F(1), omega, work))
    return _scale(c, Interval(lower, bound.hi), work)


def retention_bound(parent, candidate, box, c, *, budget=None):
    """Actual-parameter bound on all times and the declared closed box."""
    work = _budget(budget)
    old, new = _update_contract(parent, candidate, box, c, work)
    omega = _oscillation(parent, candidate, box, old, new, work)
    retained = _retained(omega, c, work)
    return {"profile": PROFILE, "box": box, "time_interval": (F(0), parent.T),
            "omega": omega, "output_retention": retained, "budget": work.record()}


def verify_candidate(parent, candidate, xs, labels, raw_weights, box, c,
                     minimum_retention, minimum_gain, *, budget=None):
    """Recompute the parent gradient and check an exact saved candidate.

    No field or file is mutated. Accepted refers to these rational model objects;
    disk provenance and native deployment execution are not authenticated.
    """
    work = _budget(budget)
    report = {"profile": PROFILE, "accepted": False, "selected": parent,
              "parent": parent, "candidate": candidate, "kept_parent": True,
              "stored_bytes_authenticated": False}
    try:
        old, new = _update_contract(parent, candidate, box, c, work)
        for value in (minimum_retention, minimum_gain):
            _number(value, work, True)
        _need(F(0) < minimum_retention <= 1 and minimum_gain >= 0,
              "acceptance_threshold_domain", work)
        stats = parent_statistics(parent, xs, labels, raw_weights, budget=work)
        report["parent_statistics"] = stats
        if stats["W"] == 0:
            report.update(status="zero_weight_noop", nll_decrease_lower=None,
                          output_retention_lower=None)
        else:
            gradients = list(stats["g_beta"])+[x for row in stats["g_B"] for x in row]
            delta = [_sub(a, b, work) for a, b in zip(candidate.beta, parent.beta)]
            delta += [_sub(a, b, work) for row0, row1 in zip(parent.B, candidate.B)
                      for b, a in zip(row0, row1)]
            midpoint_dot, error_charge = F(0), F(0)
            for gradient, change in zip(gradients, delta):
                mid = _div(_add(gradient.lo, gradient.hi, work), F(2), work)
                radius = _div(_sub(gradient.hi, gradient.lo, work), F(2), work)
                midpoint_dot = _add(midpoint_dot, _mul(mid, change, work), work)
                error_charge = _add(error_charge, _mul(radius, abs(change), work), work)
            squared_change = _dot(delta, delta, work)
            quadratic = _mul(_div(stats["L_star"], F(2), work), squared_change, work)
            gain = _sub(_sub(-midpoint_dot, error_charge, work), quadratic, work)
            omega = _oscillation(parent, candidate, box, old, new, work)
            retained = _retained(omega, c, work)
            descent_ok = gain > 0 and gain >= minimum_gain
            retention_ok = retained.lo >= minimum_retention
            accepted = descent_ok and retention_ok
            status = ("accepted" if accepted else
                      "gain_requirement_not_proven" if not descent_ok else "retention_not_proven")
            report.update(status=status, accepted=accepted, kept_parent=not accepted,
                          selected=candidate if accepted else parent,
                          midpoint_dot_delta=midpoint_dot, gradient_error_charge=error_charge,
                          squared_change=squared_change, L_star=stats["L_star"],
                          nll_decrease_lower=gain, omega=omega,
                          output_retention_lower=retained.lo,
                          descent_gate=descent_ok, retention_gate=retention_ok)
    except (ProfileRefusal, exp_ref.ReferenceRefusal) as error:
        code = getattr(error, "code", None)
        report.update(status="inconclusive_numeric" if
                      isinstance(error, exp_ref.ReferenceRefusal) or
                      getattr(error, "category", "") in ("budget", "precision") else "refused",
                      refusal={"type": type(error).__name__, "message": str(error),
                               "code": code, "category": getattr(error, "category", None)})
    report["budget"] = work.record()
    return report

