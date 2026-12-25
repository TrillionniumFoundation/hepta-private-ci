"""Independent precision, convolution and distribution qualifications."""

import mpmath as mp
import numpy as np

from .operator import NAMES, evaluate
from .reference import cdf, density, sample_counts, statistics


def high_precision(protocol, emit):
    cases = []
    for a in protocol["drifts"]:
        for r in protocol["refractory_values"]:
            values = list(protocol["base"])
            values[2], values[4] = a, r
            cases.append(values)
    cases += protocol["edge_cases"]
    with mp.workdps(protocol["mpmath_decimal_precision"]):
        for index, values in enumerate(cases):
            result = evaluate(*values)
            parameters = list(map(lambda x: mp.mpf(str(x)), values))
            reference = statistics(parameters)
            gradient, decimal, passed = {}, {}, True
            for output in protocol["outputs"]:
                gradient[output], decimal[output] = {}, {}
                error = abs(result[output] - float(reference[output]))
                passed &= error <= protocol["value_atol"] + protocol["value_rtol"] * abs(float(reference[output]))
                for coordinate, name in enumerate(NAMES):
                    def function(value):
                        changed = list(parameters)
                        changed[coordinate] = value
                        return statistics(changed)[output]
                    exact = mp.diff(function, parameters[coordinate])
                    gradient[output][name] = float(exact)
                    decimal[output][name] = mp.nstr(exact, protocol["mpmath_decimal_precision"])
                    error = abs(result["gradients"][output][name] - float(exact))
                    passed &= error <= protocol["gradient_atol"] + protocol["gradient_rtol"] * abs(float(exact))
            passed &= result["gradients"]["mean_count"]["refractory"] <= 0
            emit(f"precision_{index:02d}", passed, parameters=values, actual=result,
                 reference_values={k: float(reference[k]) for k in protocol["outputs"]},
                 reference_gradients=gradient, reference_gradient_decimals=decimal)
        x0, xr, _, sigma, _, _ = map(lambda x: mp.mpf(str(x)), protocol["base"])
        horizon = mp.mpf(str(protocol["convolution_horizon"]))
        for index, a in enumerate(protocol["drifts"]):
            a = mp.mpf(str(a))
            integrand = lambda s: density(x0, a, sigma, s) * cdf(xr, a, sigma, horizon - s)
            integral = mp.quad(integrand, [0, horizon / 4, horizon / 2, 3 * horizon / 4, horizon])
            joined = cdf(x0 + xr, a, sigma, horizon)
            emit(f"convolution_{index}", abs(integral - joined) <= protocol["convolution_atol"],
                 integrated=mp.nstr(integral, 60), merged=mp.nstr(joined, 60),
                 absolute_error=float(abs(integral - joined)), drift=float(a))


def distributions(protocol, emit, out):
    for index, a in enumerate(protocol["monte_carlo_drifts"]):
        values = list(protocol["base"])
        values[2] = a
        exact = evaluate(*values)
        seed, samples = protocol["monte_carlo_seed"] + index, protocol["monte_carlo_samples"]
        counts = sample_counts(values, samples, seed)
        np.savez_compressed(out / f"counts_{index}.npz", counts=counts)
        probability = exact["probabilities"]
        histogram = np.bincount(counts, minlength=len(probability))
        empirical = histogram / samples
        allowance = protocol["monte_carlo_sigma_band"] * np.sqrt(probability * (1 - probability) / samples) + 1 / samples
        mean_error = abs(float(counts.mean()) - exact["mean_count"])
        mean_allowance = protocol["monte_carlo_sigma_band"] * np.sqrt(exact["variance"] / samples) + 1 / samples
        emit(f"renewal_sampling_{index}", np.all(abs(empirical - probability) <= allowance)
             and mean_error <= mean_allowance, parameters=values, seed=seed, samples=samples,
             counts_file=f"counts_{index}.npz", histogram=histogram, probabilities=probability,
             empirical_probabilities=empirical, allowances=allowance,
             empirical_mean=float(counts.mean()), exact_mean=exact["mean_count"],
             mean_error=mean_error, mean_allowance=mean_allowance)
    values = list(protocol["base"])
    exact = evaluate(*values)
    epsilon, step = protocol["rounded_delay_fd_step"], protocol["rounded_delay_step"]
    minus, plus = values.copy(), values.copy()
    minus[4] = round((values[4] - epsilon) / step) * step
    plus[4] = round((values[4] + epsilon) / step) * step
    rounded = (evaluate(*plus)["mean_count"] - evaluate(*minus)["mean_count"]) / (2 * epsilon)
    true = exact["gradients"]["mean_count"]["refractory"]
    emit("rounded_delay_control", abs(rounded - true) > protocol["minimum_delay_gradient_control_difference"],
         analytic=true, rounded_finite_difference=rounded, difference=abs(rounded - true))
    values[5] = 0.0
    zero = evaluate(*values)
    emit("zero_horizon", zero["mean_count"] == zero["intensity"] == zero["variance"] == 0,
         actual=zero)
