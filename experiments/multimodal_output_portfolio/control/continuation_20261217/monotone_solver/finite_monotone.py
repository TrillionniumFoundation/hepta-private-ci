"""Restricted finite-row point evaluators; no rigorous floating-point enclosure."""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math

MAX_ATOMS, MAX_FACETS, MAX_DIM = 256, 32, 16


class InputError(ValueError):
    pass


class NumericalFailure(ArithmeticError):
    pass


@dataclass(frozen=True)
class Atom:
    probability: float
    reward: float
    continuation: float
    innovation: object
    next_state: str
    cost: float = 0.0
    reset: str = "none"
    terminal: bool = False


@dataclass(frozen=True)
class Facet:
    beta: tuple
    cost: float


def _need(ok, reason):
    if not ok:
        raise InputError(reason)


def _number(x, name):
    _need(type(x) in (int, float), name + ": number type")
    try:
        y = float(x)
    except OverflowError as error:
        raise InputError(name + ": finite number") from error
    _need(math.isfinite(y), name + ": finite number")
    return y


def _finite(x, name):
    if not math.isfinite(x):
        raise NumericalFailure(name + ": nonfinite arithmetic")
    return x


def _sum(values, name):
    try:
        return _finite(math.fsum(values), name)
    except (OverflowError, ValueError) as error:
        raise NumericalFailure(name + ": invalid sum") from error


def _label(x):
    _need(type(x) is str and 0 < len(x) <= 128, "bounded identity label")
    return x


def _digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _admit(row, identities, require_innovation):
    _need(type(identities) in (tuple, list) and len(identities) == 3, "three identities")
    ids = tuple(_label(x) for x in identities)
    _need(type(row) in (tuple, list) and 0 < len(row) <= MAX_ATOMS, "bounded joint row")
    atoms = tuple(row)
    p, x, w, words = [], [], [], []
    for atom in atoms:
        _need(type(atom) is Atom, "Atom records required")
        pi = _number(atom.probability, "probability")
        r, v = _number(atom.reward, "reward"), _number(atom.continuation, "continuation")
        cost = _number(atom.cost, "cost")
        _need(0 <= pi <= 1, "probability range")
        _need(cost >= 0, "nonnegative recorded cost")
        _need(type(atom.terminal) is bool, "terminal bool")
        nxt, reset = _label(atom.next_state), _label(atom.reset)
        wi = atom.innovation
        if wi is None:
            _need(not require_innovation, "paired innovation required")
        else:
            _need(type(wi) in (tuple, list) and 0 < len(wi) <= MAX_DIM, "innovation shape")
            wi = tuple(_number(t, "innovation") for t in tuple(wi))
        p.append(pi)
        x.append(_finite(r + v, "reward plus continuation"))
        w.append(wi)
        words.append([pi.hex(), r.hex(), v.hex(), None if wi is None else [t.hex() for t in wi],
                      nxt, cost.hex(), reset, atom.terminal])
    _need(sum((Fraction(t) for t in p), Fraction(0)) == 1, "exact binary probabilities sum to one")
    dims = {len(wi) for wi in w if wi is not None}
    _need(len(dims) <= 1, "common innovation dimension")
    return p, x, w, {"declared_ids": ids, "paired_input_sha256": _digest(words)}


def _tilt(p, offsets):
    logits = [_finite(math.log(pi) + offset, "log weight") if pi > 0 else None
              for pi, offset in zip(p, offsets)]
    peak = max(t for t in logits if t is not None)
    weights = [math.exp(_finite(t - peak, "centered log weight")) if t is not None else 0.0
               for t in logits]
    if any(pi > 0 and weight == 0 for pi, weight in zip(p, weights)):
        raise NumericalFailure("positive tilted weight underflow")
    total = _sum(weights, "tilted denominator")
    q = [weight / total for weight in weights]
    if any(pi > 0 and qi == 0 for pi, qi in zip(p, q)):
        raise NumericalFailure("positive normalized weight underflow")
    return q, _finite(peak + math.log(total), "log normalizer")


def _output(scheme, value, provenance, driver, weights, sensitivity):
    return {"scheme": scheme, "value": _finite(value, "value"), "provenance": provenance,
            "driver_input_sha256": _digest(driver), "tilted_weights_f64": weights,
            "sensitivity_f64": sensitivity, "numerical_contract": "binary64/libm point estimates",
            "sensitivity_holds_fixed": "probabilities, innovations, driver and metadata; differentiates X_i=r_i+C_i",
            "row_metadata": "caller declarations only; cost already included once in reward; no budget or STOP execution",
            "weights_contract": "approximations to normalized ideal weights; F64 sums are reported, not forced to one",
            "rigorous_interval": False, "operator_error_bound": None, "accepted": False}


def polyhedral(row, facets, *, h, a, d, identities):
    """g(y,z)=a*y+d+max_j(beta_j.z-c_j), finite normalized-tilt scheme."""
    p, x, w, provenance = _admit(row, identities, True)
    h, a, d = _number(h, "h"), _number(a, "a"), _number(d, "d")
    _need(h > 0, "positive h")
    exact_kappa = 1 - Fraction(h) * Fraction(a)
    _need(exact_kappa > 0, "positive exact kappa")
    kappa = _finite(1 - h * a, "kappa")
    if kappa <= 0:
        raise NumericalFailure("positive kappa not represented")
    _need(type(facets) in (tuple, list) and 0 < len(facets) <= MAX_FACETS, "bounded facet catalog")
    catalog = []
    for facet in tuple(facets):
        _need(type(facet) is Facet, "Facet records required")
        _need(type(facet.beta) in (tuple, list) and len(facet.beta) == len(w[0]), "facet dimension")
        catalog.append((tuple(_number(b, "beta") for b in tuple(facet.beta)), _number(facet.cost, "facet cost")))
    qs, scores, logds = [], [], []
    for beta, cost in catalog:
        offsets = [_sum((_finite(b * t, "beta innovation product") for b, t in zip(beta, wi)), "dot product") for wi in w]
        qi, logd = _tilt(p, offsets)
        mean = _sum((_finite(q * xi, "weighted outcome") for q, xi in zip(qi, x)), "tilted mean")
        scores.append(_finite(mean - _finite(h * cost, "h facet cost"), "facet score"))
        qs.append(qi)
        logds.append(logd)
    best = max(scores)
    active = [j for j, score in enumerate(scores) if score == best]
    chosen = active[0]
    numerator = _finite(best + _finite(h * d, "h d"), "value numerator")
    sensitivity = [_finite(q / kappa, "sensitivity") for q in qs[chosen]]
    out = _output("finite_joint_row.finite_facets.normalized_tilt.v1", numerator / kappa,
                  provenance, [h.hex(), a.hex(), d.hex(), catalog], qs, sensitivity)
    out.update(kappa_f64=kappa, exact_kappa=str(exact_kappa), facet_scores_f64=scores,
               log_normalizers_f64=logds, weight_sums_f64=[_sum(q, "weight sum") for q in qs],
               computed_active_facets=active, canonical_facet=chosen,
               sensitivity_status="selected branch derivative; at a real tie one subgradient, not unique",
               tie_contract="exact equality of computed F64 scores; no claim of certified real active set",
               full_fenchel_solver=False)
    return out


def entropic(row, *, eta, identities):
    """Frozen positive eta, same finite paired law; no innovation requirement."""
    p, x, unused_w, provenance = _admit(row, identities, False)
    eta = _number(eta, "eta")
    _need(eta > 0, "positive eta")
    center = min(xi for pi, xi in zip(p, x) if pi > 0)
    offsets = []
    for pi, xi in zip(p, x):
        delta = _finite(xi - center, "centered outcome")
        offset = _finite(-eta * delta, "entropic exponent")
        if pi > 0 and delta != 0 and offset == 0:
            raise NumericalFailure("nonzero entropic exponent underflow")
        offsets.append(offset)
    q, logd = _tilt(p, offsets)
    terms = [pi * math.expm1(offset) if pi > 0 else 0.0 for pi, offset in zip(p, offsets)]
    if any(pi > 0 and offset != 0 and term == 0 for pi, offset, term in zip(p, offsets, terms)):
        raise NumericalFailure("nonzero entropic perturbation underflow")
    perturbation = _sum(terms, "partition perturbation")
    if perturbation > -0.5:
        logd = math.log1p(perturbation)  # exact input mass one avoids small-eta cancellation
    value = _finite(center - _finite(logd / eta, "scaled log normalizer"), "entropic value")
    out = _output("finite_joint_row.fixed_eta_entropic.v1", value, provenance, eta.hex(), q, list(q))
    out.update(eta=eta, center=center, log_centered_partition_f64=logd,
               weight_sum_f64=_sum(q, "weight sum"), sensitivity_status="smooth ideal finite-law derivative",
               general_driver_solver=False)
    return out
