"""Value-only refractory edit, verified against the finite renewal operator."""
from decimal import Decimal
from fractions import Fraction
import math
from pathlib import Path
import numpy as np

def exact_interval(result, name="m"):
    value = Fraction.from_float(result["outputs"][name])
    error = Fraction.from_float(result["absolute_error_upper"][name])
    return value - error, value + error

def upper_float(value):
    return 0. if value == 0 else math.nextafter(float(value), math.inf)

def edit_refractory(network, parameters, base_result, output_directory):
    phi = np.asarray(parameters, dtype=np.float64)
    context = base_result["contexts"][1]
    values = list(context["parameters"])
    target_value = float(context["renewal"]["outputs"]["m"] + .002)
    target = Fraction.from_float(target_value)
    result = {"target": target_value, "interval": [.12, .28], "trace": [],
              "status": "started", "parameter_index": [1, 9],
              "update_rule": "interval-value bisection; no BP or GD updates"}
    network.last_edit_result = result
    rf = network.oracle
    # The imported model may use a private dynamic module; get canonicalization
    # through the already bound evaluate function rather than module registration.
    canonicalize = rf.evaluate.__globals__["point"]
    base = rf.evaluate.__globals__["BASE"]
    mp = rf.evaluate.__globals__["mp"]
    canon = [Fraction(Decimal(s)) for s in canonicalize(values)]
    lower_h = Fraction(Decimal(base.real_decimal(.12)))
    upper_h = Fraction(Decimal(base.real_decimal(.28)))
    x0, reset, drift, sigma, _, final = canon
    if not 0 < lower_h < upper_h < final:
        raise ValueError("Refractory inverse requires 0 < hL < hU < T")
    iv = lambda q: mp.iv.mpf(q.numerator) / q.denominator
    duration = base.hull(iv(final-upper_h).a, iv(final-lower_h).b)
    distance, diffusion, mu = iv(x0+reset), iv(sigma), iv(drift)
    density = distance / (diffusion * mp.iv.sqrt(2*mp.iv.pi*duration**3))
    density *= mp.iv.exp(-(distance+mu*duration)**2/(2*diffusion**2*duration))
    beta = math.nextafter(float(density.a), -math.inf)
    if not math.isfinite(beta) or beta <= 0:
        raise ArithmeticError("Positive derivative lower bound was not established")
    beta_exact = Fraction.from_float(beta)
    result["density_lower_bound"] = beta
    result["density_enclosure"] = str(density)
    def evaluate(delay):
        trial = values.copy()
        trial[4] = float(delay)
        return network.oracle_point(trial, "edit")
    left, right = evaluate(.12), evaluate(.28)
    result["endpoint_outputs"] = [left, right]
    if not (exact_interval(left)[0] > target > exact_interval(right)[1]):
        result["status"] = "target_not_bracketed"
        return result
    low, high = .12, .28
    chosen = None
    tolerance = Fraction(Decimal("1e-10"))
    parameter_tolerance = Fraction(Decimal("1e-8"))
    for index in range(32):
        midpoint = (low + high) / 2
        trial = evaluate(midpoint)
        lower, upper = exact_interval(trial)
        residual = max(abs(lower-target), abs(upper-target))
        root_error = residual / beta_exact
        accepted = residual <= tolerance and root_error <= parameter_tolerance
        result["trace"].append({"iteration": index, "h": midpoint,
                                "bracket_before": [low, high],
                                "residual_upper": upper_float(residual),
                                "root_error_upper": upper_float(root_error),
                                "residual_fraction": str(residual),
                                "accepted": accepted})
        if accepted:
            chosen = midpoint
            break
        if lower > target:
            low = midpoint
        elif upper < target:
            high = midpoint
        else:
            result["status"] = "point_precision_insufficient_for_bisection"
            return result
    if chosen is None:
        result["status"] = "iteration_limit"
        return result
    candidate = phi.copy()
    candidate[1, 9] = chosen
    result["candidate_parameters"] = candidate.tolist()
    result["candidate_h"] = chosen
    directory = Path(output_directory)
    directory.mkdir(parents=True, exist_ok=True)
    artifact = directory / "REFRACTORY_PARAMETERS.npy"
    if artifact.exists():
        raise FileExistsError("Refuse replacing an existing candidate")
    np.save(artifact, candidate, allow_pickle=False)
    loaded = np.load(artifact, allow_pickle=False)
    unchanged = (loaded.shape == (2, 10) and loaded.dtype == np.dtype("float64")
                 and loaded.ravel()[:-1].tobytes() == phi.ravel()[:-1].tobytes())
    if not unchanged:
        raise ArithmeticError("Stored candidate changed another parameter")
    terminal = evaluate(loaded[1, 9])
    lower, upper = exact_interval(terminal)
    residual = max(abs(lower-target), abs(upper-target))
    root_error = residual / beta_exact
    passed = residual <= tolerance and root_error <= parameter_tolerance
    result.update({"status": "accepted" if passed else "stored_candidate_rejected",
                   "h": float(loaded[1, 9]), "artifact": artifact.name,
                   "parameters": loaded.tolist(), "other_parameters_bitwise_preserved": unchanged,
                   "terminal": terminal, "target_residual_upper": upper_float(residual),
                   "root_error_upper": upper_float(root_error),
                   "target_residual_fraction": str(residual),
                   "root_error_fraction": str(root_error)})
    coarse = round(float(loaded[1, 9]), 2)
    trial = evaluate(coarse)
    lower, upper = exact_interval(trial)
    error = max(abs(lower-target), abs(upper-target))
    result["coarse_storage"] = {"h": coarse, "residual_upper": upper_float(error),
                               "accepted": error <= tolerance and
                               error / beta_exact <= parameter_tolerance,
                               "result": trial, "adopted": False}
    return result
