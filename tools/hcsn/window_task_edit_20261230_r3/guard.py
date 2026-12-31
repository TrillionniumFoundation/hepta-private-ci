"""Exact rational task guard over stored binary64 renewal observations.

No financial evaluation, renewal query, optimizer, or parameter update occurs here.
Neural enclosures are conditional on each forward's computed frozen context.
"""
from fractions import Fraction
import math
from numbers import Real
import numpy as np


def real_array(values, shape, name):
    try:
        source = np.asarray(values, dtype=object)
    except (TypeError, ValueError) as error:
        raise ValueError(name + " must be a real array") from error
    if source.shape != shape:
        raise ValueError(name + " must have shape " + str(shape))
    output = []
    for value in source.flat:
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
            raise ValueError(name + " requires real numbers, excluding bool")
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError(name + " requires finite binary64 values") from error
        if not math.isfinite(number):
            raise ValueError(name + " requires finite binary64 values")
        output.append(number)
    return np.asarray(output, dtype=np.float64).reshape(shape)


def scalar(value, name):
    return float(real_array(value, (), name))


def exact_interval(oracle, name="m"):
    if oracle.get("status") != "accepted":
        raise ValueError("An accepted point oracle result is required")
    value = Fraction.from_float(scalar(oracle["outputs"][name], name))
    error_float = scalar(oracle["absolute_error_upper"][name], name + "_error")
    if not 0 <= error_float <= 1e-12:
        raise ValueError("Point error must satisfy the frozen precision gate")
    error = Fraction.from_float(error_float)
    return value-error, value+error


def directed_float(value, upward):
    if value == 0:
        return 0.
    rounded = float(value)
    if not math.isfinite(rounded):
        raise ValueError("Rational display value is not finite")
    return math.nextafter(rounded, math.inf if upward else -math.inf)


def loss_interval(forward, target):
    if forward.get("status") != "completed" or len(forward.get("contexts", [])) != 2:
        raise ValueError("A completed two-window forward is required")
    target = real_array(target, (2,), "target")
    prediction = real_array(forward["prediction"], (2,), "prediction")
    oracle = forward["contexts"][1]["renewal"]
    oracle_values = np.asarray([scalar(oracle["outputs"][name], name)
                                for name in ("m", "j")], dtype=np.float64)
    if prediction.tobytes() != oracle_values.tobytes():
        raise ValueError("Prediction and upper renewal output differ")
    lower = upper = nominal = Fraction(0)
    for index, name in enumerate(("m", "j")):
        lo, hi = exact_interval(oracle, name)
        goal = Fraction.from_float(float(target[index]))
        lo, hi = lo-goal, hi-goal
        minimum = Fraction(0) if lo <= 0 <= hi else min(lo*lo, hi*hi)
        maximum = max(lo*lo, hi*hi)
        lower += minimum/2
        upper += maximum/2
        residual = Fraction.from_float(float(prediction[index]))-goal
        nominal += residual*residual/2
    return lower, upper, nominal


def admit_task(before, after, targets, original_parameters, candidate_parameters):
    """Require all four interval losses nonincreasing and mean strictly lower."""
    if not isinstance(before, (tuple, list)) or not isinstance(after, (tuple, list)):
        raise ValueError("before and after must contain four forwards")
    if len(before) != 4 or len(after) != 4:
        raise ValueError("Exactly the four declared controls are required")
    targets = real_array(targets, (4, 2), "targets")
    original = real_array(original_parameters, (2, 10), "original_parameters")
    candidate = real_array(candidate_parameters, (2, 10), "candidate_parameters")
    preserved = original.ravel()[:-1].tobytes() == candidate.ravel()[:-1].tobytes()
    rows = []
    before_lower_sum = after_upper_sum = Fraction(0)
    structural = preserved
    for index, (old, new, target) in enumerate(zip(before, after, targets)):
        old_parameters = real_array(old["parameters"], (2, 10), "before parameters")
        new_parameters = real_array(new["parameters"], (2, 10), "after parameters")
        same_parameters = (old_parameters.tobytes() == original.tobytes() and
                           new_parameters.tobytes() == candidate.tobytes())
        same_input = (real_array(old["input"], (), "before input").tobytes() ==
                      real_array(new["input"], (), "after input").tobytes())
        same_time = (real_array(old["final"], (), "before T").tobytes() ==
                     real_array(new["final"], (), "after T").tobytes())
        old_outputs = real_array(old["outputs"], (2, 3), "before outputs")
        new_outputs = real_array(new["outputs"], (2, 3), "after outputs")
        lower_preserved = old_outputs[0].tobytes() == new_outputs[0].tobytes()
        old_context = real_array(old["contexts"][1]["parameters"], (6,), "before context")
        new_context = real_array(new["contexts"][1]["parameters"], (6,), "after context")
        context_preserved = old_context[[0,1,2,3,5]].tobytes() == new_context[[0,1,2,3,5]].tobytes()
        structure = same_parameters and same_input and same_time and lower_preserved and context_preserved
        structural = structural and structure
        blo, bhi, bnom = loss_interval(old, target)
        alo, ahi, anom = loss_interval(new, target)
        difference_lower, difference_upper = alo-bhi, ahi-blo
        nonincrease = ahi <= blo
        before_lower_sum += blo
        after_upper_sum += ahi
        rows.append({"index": index, "input": float(old["input"]), "target": target.tolist(),
                     "before_loss_fraction": str(bnom), "after_loss_fraction": str(anom),
                     "before_loss_interval": [str(blo), str(bhi)],
                     "after_loss_interval": [str(alo), str(ahi)],
                     "loss_change_interval": [str(difference_lower), str(difference_upper)],
                     "loss_change_lower": directed_float(difference_lower, False),
                     "loss_change_upper": directed_float(difference_upper, True),
                     "interval_nonincrease": nonincrease,
                     "nominal_nonincrease": anom <= bnom,
                     "structure_preserved": structure,
                     "lower_output_bitwise_preserved": lower_preserved,
                     "upper_context_except_h_bitwise_preserved": context_preserved})
    mean_strict = after_upper_sum < before_lower_sum
    accepted = structural and all(row["interval_nonincrease"] for row in rows) and mean_strict
    return {"status": "accepted" if accepted else "rejected", "accepted": accepted,
            "other_nineteen_parameters_bitwise_preserved": preserved,
            "all_structural_checks": structural, "rows": rows,
            "mean_before_lower_fraction": str(before_lower_sum/4),
            "mean_after_upper_fraction": str(after_upper_sum/4),
            "mean_strictly_lower": mean_strict,
            "mean_loss_change_upper_fraction": str((after_upper_sum-before_lower_sum)/4),
            "adopted_parameters": (candidate if accepted else original).tolist(),
            "rejected_candidate_does_not_replace_original": not accepted,
            "new_oracle_calls": 0,
            "scope": "Known four controls; exact rational arithmetic on frozen-context neural point enclosures; no uniform financial error or held-out claim."}
