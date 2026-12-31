"""Exact-rational envelopes for real-arithmetic HCSN output drift.

The envelope covers stored parameter values, not unbounded floating-point
execution error. A passed mathematical gate still needs numerical qualification.
"""
from fractions import Fraction as F
import math

import numpy as np


def _f(value):
    return F(float(value))


def _ceil_sqrt(value):
    lower = math.isqrt(value.numerator // value.denominator)
    return F(lower if F(lower*lower) == value else lower+1)


def _norm(matrix):
    a = np.asarray(matrix)
    if a.ndim == 1:
        return max((abs(_f(x)) for x in a), default=F(0))
    return max((sum((abs(_f(x)) for x in row), F(0)) for row in a), default=F(0))


def _difference_norm(left, right):
    if left.ndim == 1:
        return max((abs(_f(a)-_f(b)) for a, b in zip(left, right, strict=True)), default=F(0))
    return max((sum((abs(_f(a)-_f(b)) for a, b in zip(l, r, strict=True)), F(0))
                for l, r in zip(left, right, strict=True)), default=F(0))


def _upper_float(value):
    rounded = float(value)
    return math.nextafter(rounded, math.inf) if F(rounded) < value else rounded


def assess(base, candidate, *, max_events, drift_budget, input_bound=1.):
    """Reject changes whose sufficient all-history drift test fails.

Every history starts at the shared initial state, has at most max_events
events, inputs in the declared infinity-norm box, and legal elapsed times.
Rates-only changes have a stronger bound independent of event count.
No caller-supplied roundoff allowance is silently accepted as a proof.
"""
    if (base.config_json != candidate.config_json or base.encoder != candidate.encoder
            or base.contract != candidate.contract or base.exact_receipt != candidate.exact_receipt
            or base.backend != "numpy" or candidate.backend != "numpy"
            or base.rates.shape != candidate.rates.shape):
        raise ValueError("matching config, numeric encoder, output and state contracts required")
    if type(max_events) is not int or not 1 <= max_events <= 100000:
        raise ValueError("a positive bounded event horizon is required")
    if (isinstance(drift_budget, (bool, np.bool_)) or not math.isfinite(drift_budget)
            or drift_budget <= 0 or not math.isfinite(input_bound) or not 0 < input_bound <= 1):
        raise ValueError("positive finite drift budget and input bound in (0,1] required")
    budget, input_size = _f(drift_budget), _f(input_bound)
    c, d = base.config, base.config.width
    scale = abs(_f(c.effective_residual_scale))
    u_bound = _ceil_sqrt(F(d))
    rms_lipschitz = _ceil_sqrt(F(d) / _f(c.rms_eps))
    duration_range = _f(c.dt_max)-_f(c.dt_min)
    forcing_gain = min(_f(c.dt_max), F(2))
    layers = []
    old_h = _norm(base.core["input_projection.weight"])*input_size+_norm(base.core["input_projection.bias"])
    new_h = _norm(candidate.core["input_projection.weight"])*input_size+_norm(candidate.core["input_projection.bias"])
    input_delta = (_difference_norm(candidate.core["input_projection.weight"], base.core["input_projection.weight"])*input_size
                   + _difference_norm(candidate.core["input_projection.bias"], base.core["input_projection.bias"]))
    for i in range(c.layers):
        prefix = "blocks."+str(i)+"."
        row = {}
        for site in ("drive", "time", "gate", "out"):
            name = prefix+site
            row[site] = (_norm(candidate.core[name+".weight"]),
                         _difference_norm(candidate.core[name+".weight"], base.core[name+".weight"]),
                         _difference_norm(candidate.core[name+".bias"], base.core[name+".bias"]))
        old_h += scale*(F(15, 4)*_norm(base.core[prefix+"out.weight"])+_norm(base.core[prefix+"out.bias"]))
        new_h += scale*(F(15, 4)*_norm(candidate.core[prefix+"out.weight"])+_norm(candidate.core[prefix+"out.bias"]))
        layers.append(row)
    rate_gaps = [min(F(1), abs(_f(a)-_f(b))/(2*min(_f(a), _f(b))))
                 for a, b in zip(base.rates, candidate.rates, strict=True)]
    max_rate_gap = max(rate_gaps)
    old_mass = sum((_f(w) for w in base.memory_weights), F(0))
    new_mass = sum((_f(w) for w in candidate.memory_weights), F(0))
    weight_gap = sum((abs(_f(a)-_f(b)) for a, b in
                      zip(base.memory_weights, candidate.memory_weights, strict=True)), F(0))
    kernel_only = all(np.array_equal(base.core[k], candidate.core[k]) for k in base.core)
    old_feature_box = [old_h]*d+[max(F(1), 2*old_mass-1)]*4+[F(int(base.exact_receipt))]*2+[F(1)]
    new_feature_box = [new_h]*d+[max(F(1), 2*new_mass-1)]*4+[F(int(base.exact_receipt))]*2+[F(1)]
    old_w = [[_f(x) for x in row] for row in base.readout]
    new_w = [[_f(x) for x in row] for row in candidate.readout]
    changes = [[abs(a-b) for a, b in zip(left, right, strict=True)]
               for left, right in zip(old_w, new_w, strict=True)]
    offsets_old = [sum((a*b for a, b in zip(row, old_feature_box, strict=True)), F(0)) for row in changes]
    offsets_new = [sum((a*b for a, b in zip(row, new_feature_box, strict=True)), F(0)) for row in changes]
    maxima = [F(0)]*len(old_w)
    state_delta, memory_delta = [F(0)]*c.layers, F(0)
    steps = 1 if kernel_only else max_events
    for _ in range(steps):
        hidden_delta = input_delta
        if kernel_only:
            memory_feature_delta = 2*(sum((_f(w)*gap for w, gap in
                                          zip(candidate.memory_weights, rate_gaps, strict=True)), F(0))+weight_gap)
        else:
            for i, row in enumerate(layers):
                normalized_delta = min(2*u_bound, rms_lipschitz*hidden_delta)
                pre = {site: n*normalized_delta+dn*u_bound+db for site, (n, dn, db) in row.items()
                       if site != "out"}
                dt_delta = duration_range*min(F(1), pre["time"]/4)
                state_delta[i] = min(F(1), state_delta[i]+forcing_gain*pre["drive"]+dt_delta)
                mix_delta = min(F(6), 6*state_delta[i]+F(15, 4)*min(F(1), pre["gate"]/4))
                n, dn, db = row["out"]
                hidden_delta += scale*(n*mix_delta+F(15, 4)*dn+db)
            memory_delta = min(F(1), max(memory_delta, state_delta[-1])+max_rate_gap)
            memory_feature_delta = 2*(new_mass*memory_delta+weight_gap)
        feature_delta = [hidden_delta]*d+[memory_feature_delta]*4+[F(0)]*3
        for j, (ow, nw) in enumerate(zip(old_w, new_w, strict=True)):
            left = offsets_old[j]+sum((abs(a)*b for a, b in zip(nw, feature_delta, strict=True)), F(0))
            right = offsets_new[j]+sum((abs(a)*b for a, b in zip(ow, feature_delta, strict=True)), F(0))
            maxima[j] = max(maxima[j], min(left, right))
    bound = max(maxima)
    passed = bound <= budget
    return {
        "schema": "hepta.hcsn.real-drift-envelope.v1",
        "base_identity": base.identity, "candidate_identity": candidate.identity,
        "scope": {"max_events": max_events, "input_linf_bound": float(input_size),
                  "initial_state": "each model's shared fresh initial state",
                  "elapsed": "same legal elapsed times for both models"},
        "construction": "exact rational arithmetic on stored parameter values",
        "dynamics": "real-arithmetic continuous flow and exact real exponential lowpass",
        "bound_type": "all-time shared-core positive-kernel bound" if kernel_only else "finite-event nonlinear propagation bound",
        "shared_transition_core": kernel_only,
        "output_linf_upper_bound": _upper_float(bound),
        "output_linf_exact_rational_bound": str(bound),
        "worst_output_coordinate": maxima.index(bound),
        "per_output_upper_bounds": [_upper_float(x) for x in maxima],
        "drift_budget": float(budget), "mathematical_gate_passed": passed,
        "decision": "NUMERICAL_QUALIFICATION_REQUIRED" if passed else "REJECT_DRIFT_ENVELOPE",
        "production_admissible": False,
        "floating_execution_error_bounded": False,
        "reason": ("real bound passes; a whole-path floating execution error bound is still required"
                   if passed else "candidate fails the declared sufficient all-history drift test"),
        "holdout_used_for_envelope": False,
    }
