"""High-precision constants for the explicit finite-memory coupling proof."""
import math
import mpmath as mp
import numpy as np


def compile_bound(recoveries, hazard_upper, influences, rates, coefficients,
                  delta=1., recovery_window=.5, dps=80, coefficient_profile="normalized"):
    """Return decimal strings, preserving positive rates far below F64.

    The caller supplies valid uniform bounds for its actual hazard functions.
    Normalized coefficients apply to Q'=lambda(R-Q). For raw q'=-lambda*q+R,
    pass its original weights with coefficient_profile='raw'; division by
    lambda then takes place at the declared high precision, before summation.
    """
    rho, upper, matrix, lam, coeff = [np.asarray(v, dtype=float)
        for v in (recoveries, hazard_upper, influences, rates, coefficients)]
    if not all(np.isfinite(v).all() for v in (rho, upper, matrix, lam, coeff)):
        raise ValueError("finite numerical input bounds required")
    if rho.ndim != 1 or not 1 <= len(rho) <= 128 or upper.shape != rho.shape:
        raise ValueError("finite cell vectors of matching dimensions required")
    if matrix.shape != (len(rho), len(rho)):
        raise ValueError("influence matrix has the wrong shape")
    if lam.ndim != 1 or not len(lam) or coeff.shape != lam.shape:
        raise ValueError("nonempty matching mode vectors required")
    if np.any(rho <= 0) or np.any(upper < 0) or np.any(matrix < 0) or np.any(lam <= 0) or np.any(coeff <= 0):
        raise ValueError("positive recovery/rates/coefficients and nonnegative rate bounds required")
    if not math.isfinite(delta) or not math.isfinite(recovery_window) or not 0 < recovery_window <= delta:
        raise ValueError("require 0 < recovery window <= preparation duration")
    if not isinstance(dps, int) or not 50 <= dps <= 400:
        raise ValueError("precision must be an integer from 50 to 400")
    if coefficient_profile not in ("normalized", "raw"):
        raise ValueError("coefficient profile must be normalized or raw")
    with mp.workdps(dps):
        delta, tau = mp.mpf(delta), mp.mpf(recovery_window)
        rho, upper, lam, coeff = [list(map(mp.mpf, v)) for v in (rho, upper, lam, coeff)]
        if coefficient_profile == "raw":
            coeff = [b/l for b, l in zip(coeff, lam)]
        influence_sum = mp.fsum(mp.mpf(x) for x in matrix.flat)
        log_epsilon = -delta*mp.fsum(upper)+mp.fsum(mp.log(-mp.expm1(-r*tau)) for r in rho)
        epsilon = mp.exp(log_epsilon)
        amplitudes = [influence_sum*b*mp.exp(-l*(delta-tau)) for l, b in zip(lam, coeff)]
        c = mp.fsum(a/l for a, l in zip(amplitudes, lam))
        d = mp.fsum(a/(l*l) for a, l in zip(amplitudes, lam))
        log_p = log_epsilon-c
        log_eta = min(mp.log(min(lam)/2), log_p-mp.log(2)-mp.log(delta+2*epsilon*d))
        p, eta = mp.exp(log_p), mp.exp(log_eta)
        fields = {"epsilon": epsilon, "log_epsilon": log_epsilon, "C": c, "D": d,
                  "success_probability": p, "log_success_probability": log_p,
                  "eta": eta, "log_eta": log_eta, "log10_eta": log_eta/mp.log(10),
                  "minimum_mode_rate": min(lam), "delta": delta,
                  "recovery_window": tau, "diameter": 2*len(rho),
                  "influence_sum": influence_sum,
                  "moment_gap_lower_bound": p/2,
                  "alignment_moment_upper_bound": 2*mp.exp(eta*delta)}
        return {"dps": dps, "cells": len(rho), "modes": len(lam), "coefficient_profile": coefficient_profile,
                **{k: mp.nstr(v, dps) for k, v in fields.items()},
                "amplitudes": [mp.nstr(v, dps) for v in amplitudes],
                "eta_representable_as_positive_f64": float(eta) > 0,
                "interpretation": "Uniform W1 forgetting bound, not initial-distance contraction or TV mixing."}


def normalized_distance_bound(constants, date):
    """Bound divided by diameter. This is a proof bound, not measured error."""
    if not math.isfinite(date) or date < 0:
        raise ValueError("finite nonnegative date required")
    with mp.workdps(constants["dps"]):
        eta, lam, delta = [mp.mpf(constants[k]) for k in ("eta", "minimum_mode_rate", "delta")]
        date = mp.mpf(date)
        value = min(mp.mpf(1), 2*mp.exp(eta*(delta-date/2))+mp.exp(-lam*date/2))
        return mp.nstr(value, constants["dps"])
