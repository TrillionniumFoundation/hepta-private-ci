"""Explicit-target, value-only upper refractory root with retained failures."""
from decimal import Decimal
from fractions import Fraction
import math
from pathlib import Path
import numpy as np
from guard import exact_interval, directed_float, real_array, scalar


def solve_refractory_target(network, parameters, base_result, target, output_directory):
    """One target, one fixed bracket, at most 32 midpoint queries, one saved proposal."""
    target_value = scalar(target, "target")
    phi = real_array(parameters, (2, 10), "parameters")
    if base_result.get("status") != "completed" or len(base_result.get("contexts", [])) != 2:
        raise ValueError("Completed baseline forward required")
    recorded = real_array(base_result["parameters"], (2, 10), "baseline parameters")
    if recorded.tobytes() != phi.tobytes():
        raise ValueError("Baseline does not belong to the supplied parameters")
    values = real_array(base_result["contexts"][1]["parameters"], (6,), "baseline context").tolist()
    if np.asarray(values[4], dtype=np.float64).tobytes() != phi[1, 9].tobytes():
        raise ValueError("Baseline refractory coordinate does not match parameters")
    goal = Fraction.from_float(target_value)
    result = {"target": target_value, "target_fraction": str(goal), "interval": [.12,.28],
              "status": "started", "trace": [], "parameter_index": [1,9],
              "update_rule": "explicit-target interval-value bisection",
              "candidate_files_written": 0}
    network.last_edit_result = result
    try:
        rf = network.oracle
        canonicalize = rf.evaluate.__globals__["point"]
        base = rf.evaluate.__globals__["BASE"]
        mp = rf.evaluate.__globals__["mp"]
        canon = [Fraction(Decimal(s)) for s in canonicalize(values)]
        x0, reset, drift, sigma, _, final = canon
        lo_h = Fraction(Decimal(base.real_decimal(.12)))
        hi_h = Fraction(Decimal(base.real_decimal(.28)))
        if not 0 < lo_h < hi_h < final:
            raise ValueError("Require 0 < hL < hU < T")
        iv = lambda q: mp.iv.mpf(q.numerator) / q.denominator
        duration = base.hull(iv(final-hi_h).a, iv(final-lo_h).b)
        distance, diffusion, mu = iv(x0+reset), iv(sigma), iv(drift)
        density = distance / (diffusion * mp.iv.sqrt(2*mp.iv.pi*duration**3))
        density *= mp.iv.exp(-(distance+mu*duration)**2/(2*diffusion**2*duration))
        beta = math.nextafter(float(density.a), -math.inf)
        if not math.isfinite(beta) or beta <= 0:
            raise ArithmeticError("Positive full-bracket derivative bound not established")
        beta_exact = Fraction.from_float(beta)
        result.update(density_lower_bound=beta, density_enclosure=str(density))

        def evaluate(delay):
            trial = values.copy()
            trial[4] = float(delay)
            return network.oracle_point(trial, "edit")

        left, right = evaluate(.12), evaluate(.28)
        result["endpoint_outputs"] = [left, right]
        if not exact_interval(left)[0] > goal > exact_interval(right)[1]:
            result["status"] = "target_not_bracketed"
            return result
        low, high = .12, .28
        chosen = None
        tolerance, parameter_tolerance = Fraction("1e-10"), Fraction("1e-8")
        for index in range(32):
            middle = (low+high)/2
            trial = evaluate(middle)
            lower, upper = exact_interval(trial)
            residual = max(abs(lower-goal), abs(upper-goal))
            root_error = residual/beta_exact
            accepted = residual <= tolerance and root_error <= parameter_tolerance
            result["trace"].append({"iteration": index, "h": middle,
                "bracket_before": [low,high], "residual_fraction": str(residual),
                "root_error_fraction": str(root_error),
                "residual_upper": directed_float(residual,True),
                "root_error_upper": directed_float(root_error,True), "accepted": accepted})
            if accepted:
                chosen = middle
                break
            if lower > goal:
                low = middle
            elif upper < goal:
                high = middle
            else:
                result["status"] = "point_precision_insufficient_for_bisection"
                return result
        if chosen is None:
            result["status"] = "iteration_limit"
            return result
        candidate = phi.copy()
        candidate[1,9] = chosen
        result.update(candidate_parameters=candidate.tolist(),candidate_h=chosen)
        directory = Path(output_directory)
        directory.mkdir(parents=True,exist_ok=True)
        artifact = directory/"PROPOSED_PARAMETERS.npy"
        if artifact.exists():
            raise FileExistsError("Refuse replacing an existing proposal")
        np.save(artifact,candidate,allow_pickle=False)
        result["candidate_files_written"] = 1
        loaded = np.load(artifact,allow_pickle=False)
        if (loaded.shape != (2,10) or loaded.dtype != np.dtype("float64") or
                loaded.ravel()[:-1].tobytes() != phi.ravel()[:-1].tobytes()):
            raise ArithmeticError("Stored proposal changed another parameter")
        terminal = evaluate(loaded[1,9])
        lower, upper = exact_interval(terminal)
        residual = max(abs(lower-goal), abs(upper-goal))
        root_error = residual/beta_exact
        passed = residual <= tolerance and root_error <= parameter_tolerance
        result.update(status="numerically_qualified" if passed else "stored_proposal_rejected",
            parameters=loaded.tolist(),h=float(loaded[1,9]),artifact=artifact.name,
            other_parameters_bitwise_preserved=True,terminal=terminal,
            target_residual_fraction=str(residual),root_error_fraction=str(root_error),
            target_residual_upper=directed_float(residual,True),
            root_error_upper=directed_float(root_error,True))
        return result
    except Exception as error:
        result.update(status="failed",error_type=type(error).__name__,error=str(error))
        raise
