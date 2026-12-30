"""Conditional ideal-real error bounds for two-event Hepta DCT stems.

This is algebra on ideal real scalars, with quantization only at the declared
recurrence. Floating point products and cross-platform trigonometric differences
are outside the statement. Only the event and template norm diagnostics use data.
"""
import json
from math import exp, sqrt


def analyze(layers, input_norm_floor=0.53, template_norm_cap=1.001):
    if layers not in (24, 30, 38):
        raise ValueError("unsupported layer count")
    a, b, c = 469/2474, 2944/11133, 640/3711
    call = 0.5*(3*a+6*b)+(4/27)*(a+4*b)+2*c
    put, hit = 3/exp(1), 0.75
    drive = max(hit, .1875*hit + .75*(3*call+9*put)/16)
    if drive >= .84:
        raise ArithmeticError("drive derivative cap")
    # Each layer moves by at most .00375/sqrt(layers) in RMS norm.
    floor = max(0, input_norm_floor/8-.00375*sqrt(layers))
    rho = sqrt(floor**2 + 1e-6)
    step_error = 2**-24 + 1.5*2**-38
    sensitivity = 12*(.84*.25+.2375*.125)+.9375*.125
    scale = .001/sqrt(layers)
    multiplier = 1+scale*sensitivity/rho
    injected = 12*scale*step_error
    rms = 0.0
    for _ in range(layers):
        rms = multiplier*rms+injected
    score = 8*sqrt(2)*template_norm_cap*rms
    return {"layers": layers, "drive_force_lipschitz_bound": drive,
            "rms_denominator_floor": rho, "hidden_error_multiplier": multiplier,
            "hidden_rms_error_bound": rms, "template_score_error_bound": score,
            "sufficient_strict_margin": 2*score}


if __name__ == "__main__":
    import numpy as np
    from sklearn.datasets import load_digits
    from tools.hcsn.renewal_organ_20261229 import ink

    x = ink.features(load_digits().images).astype(np.float64)
    t, _ = ink.bank()
    mn = float(np.linalg.norm(x, axis=2).min())
    mx = float(np.linalg.norm(t.reshape(len(t), 64).astype(np.float64), axis=1).max())
    if not (mn >= .53 and mx <= 1.001):
        raise ValueError("norm assumptions fail")
    print(json.dumps({"scope": "ideal orthonormal DCT, exact real arithmetic outside Q38/Q24",
                      "condition": "both event norms >= 0.53, template norm <= 1.001, admitted rows",
                      "prefix_only": False, "events_checked_for_norm_only": int(x.shape[0]*2),
                      "min_input_norm_observed": mn, "max_template_norm_observed": mx,
                      "templates_checked": int(len(t)),
                      "model_forwards": 0, "cases": [analyze(L) for L in (24,30,38)]}, indent=2))
