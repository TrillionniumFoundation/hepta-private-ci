"""Independent killed-transition / first-passage observation reference.

No candidate posterior, score, or sufficient-statistic routine is imported.
This finite reference uses mpmath at declared precision; high precision is
reported as a numerical comparison, not as a rigorous interval guarantee.
"""
from fractions import Fraction
import mpmath as mp


REFERENCE_DOMAIN = {
    "cells": [1, 2], "diffusion": ["1/4", "2"],
    "active_distance": ["1/20", "4"], "nohit_endpoint": ["1/20", "4"],
    "active_duration": ["1/100", "2"], "absolute_effective_drift_max": "4",
}


def _mp(value):
    q = Fraction(value)
    return mp.mpf(q.numerator)/mp.mpf(q.denominator)


def _density_domain(diffusion, drift, distance, duration, endpoint=None):
    d, b, x, t = map(Fraction, (diffusion, drift, distance, duration))
    if not Fraction(1, 4) <= d <= 2:
        raise ValueError("reference diffusion outside declared domain")
    if not abs(b) <= 4 or not Fraction(1, 20) <= x <= 4:
        raise ValueError("reference drift/distance outside declared domain")
    if not Fraction(1, 100) <= t <= 2:
        raise ValueError("reference duration outside declared domain")
    if endpoint is not None and not Fraction(1, 20) <= Fraction(endpoint) <= 4:
        raise ValueError("reference endpoint outside declared domain")


def _gaussian(diffusion, duration, displacement):
    return mp.exp(-displacement*displacement/(4*diffusion*duration))/mp.sqrt(
        4*mp.pi*diffusion*duration)


def _killed(diffusion, drift, distance, endpoint, duration):
    return (_gaussian(diffusion, duration, endpoint-distance+drift*duration)
            - mp.exp(drift*distance/diffusion)
              * _gaussian(diffusion, duration, endpoint+distance+drift*duration))


def _hit(diffusion, drift, distance, duration):
    return distance/mp.sqrt(4*mp.pi*diffusion*duration**3)*mp.exp(
        -(distance-drift*duration)**2/(4*diffusion*duration))


def record_likelihood_reference(model, windows, *, dps=200):
    """Bayes by multiplying full nohit and hit observation densities."""
    if type(dps) is not int or not 100 <= dps <= 300:
        raise ValueError("reference precision must lie in [100,300]")
    n = len(model["diffusion"])
    if n not in (1, 2):
        raise ValueError("finite reference admits one or two cells")
    with mp.workdps(dps):
        likelihood = [mp.mpf(1), mp.mpf(1)]
        rows = []
        states = []
        for state in model["initial_states"]:
            if state["phase"] == "active":
                states.append(["active", Fraction(state["distance"]), Fraction(0)])
            else:
                states.append(["refractory", Fraction(0), Fraction(state["age"])])
        now = Fraction(model["absolute_start"])
        for j, window in enumerate(windows):
            end = Fraction(window["absolute_end"])
            if not now < end <= Fraction(model["absolute_deadline"]):
                raise ValueError("reference windows are not ordered within the root horizon")
            if len(window["records_by_cell"]) != n or len(window["actions"]) != n:
                raise ValueError("reference requires all cells")
            for i, records in enumerate(window["records_by_cell"]):
                elapsed = Fraction(0)
                action = Fraction(window["actions"][i])
                if not -Fraction(model["caps"][i]) <= action <= Fraction(model["caps"][i]):
                    raise ValueError("reference action outside the original cap")
                for k, record in enumerate(records):
                    duration = Fraction(record["duration"])
                    if duration <= 0:
                        raise ValueError("reference duration must be positive")
                    elapsed += duration
                    kind = record["kind"]
                    phase, distance, age = states[i]
                    if kind == "wait":
                        if phase != "refractory":
                            raise ValueError("reference waiting phase mismatch")
                        new_age = age+duration
                        refractory = Fraction(model["refractory"][i])
                        if new_age > refractory:
                            raise ValueError("reference waiting extends beyond release")
                        states[i] = (["active", Fraction(model["reset"][i]), Fraction(0)]
                                     if new_age == refractory
                                     else ["refractory", Fraction(0), new_age])
                        rows.append(dict(window=j, cell=i, record=k, kind="wait",
                                         density_by_environment=["1", "1"]))
                        continue
                    if phase != "active" or kind not in ("nohit", "hit"):
                        raise ValueError("reference active phase mismatch")
                    endpoint = Fraction(record["end_distance"]) if kind == "nohit" else Fraction(0)
                    if kind == "nohit" and endpoint <= 0:
                        raise ValueError("reference nohit endpoint must be positive")
                    values = []
                    for theta in (0, 1):
                        diffusion = Fraction(model["diffusion"][i])
                        drift = Fraction(model["beta_by_environment"][theta][i])-action
                        _density_domain(diffusion, drift, distance, duration,
                                        endpoint if kind == "nohit" else None)
                        d, b, x, t = map(_mp, (diffusion, drift, distance, duration))
                        density = (_killed(d, b, x, _mp(endpoint), t)
                                   if kind == "nohit" else _hit(d, b, x, t))
                        if not mp.isfinite(density) or density <= 0:
                            raise ArithmeticError("nonpositive or nonfinite independent density")
                        likelihood[theta] *= density
                        values.append(mp.nstr(density, dps))
                    rows.append(dict(window=j, cell=i, record=k, kind=kind,
                                     density_by_environment=values))
                    states[i] = (["refractory", Fraction(0), Fraction(0)]
                                 if kind == "hit" else ["active", endpoint, Fraction(0)])
                if elapsed != end-now:
                    raise ValueError("reference omits or exceeds a cell observation tail")
            now = end
        prior = Fraction(model["prior_one"])
        p = _mp(prior)
        weighted = [(1-p)*likelihood[0], p*likelihood[1]]
        if sum(weighted) <= 0:
            raise ArithmeticError("independent observation mixture has zero density")
        posterior = weighted[1]/sum(weighted)
        if model["beta_by_environment"][0] == model["beta_by_environment"][1]:
            # Identical hypotheses have identical record likelihood, exactly.
            posterior = p
        if prior == 0 or prior == 1:
            posterior = p
        return dict(
            dps=dps, likelihood_by_environment=[mp.nstr(x, dps) for x in likelihood],
            unnormalized_posterior=[mp.nstr(x, dps) for x in weighted],
            posterior_one=mp.nstr(posterior, dps), density_records=rows,
            reference_domain=REFERENCE_DOMAIN,
            source="killed_image_difference_and_first_hit_density",
            candidate_score_calls=0, candidate_imports=0,
            rigorous_reference_interval=False)


def density_mass_reference(diffusion, drift, distance, duration, *, dps=200):
    """Check absorbed plus surviving mass and independent boundary flux."""
    _density_domain(diffusion, drift, distance, duration)
    with mp.workdps(dps):
        d, b, x, t = map(_mp, (diffusion, drift, distance, duration))
        surviving = mp.quad(lambda y: _killed(d, b, x, y, t), [0, x, mp.inf])
        absorbed = mp.quad(lambda s: _hit(d, b, x, s), [0, t/4, t/2, t])
        flux = d*mp.diff(lambda y: _killed(d, b, x, y, t), mp.mpf(0))
        hit = _hit(d, b, x, t)
        return dict(dps=dps, survival_mass=mp.nstr(surviving, dps),
                    hit_mass=mp.nstr(absorbed, dps),
                    total_mass=mp.nstr(surviving+absorbed, dps),
                    mass_residual=mp.nstr(surviving+absorbed-1, dps),
                    boundary_flux=mp.nstr(flux, dps), hit_density=mp.nstr(hit, dps),
                    flux_residual=mp.nstr(flux-hit, dps),
                    rigorous_reference_interval=False)
