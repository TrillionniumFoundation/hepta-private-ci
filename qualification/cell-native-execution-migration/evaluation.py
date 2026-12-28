"""Pure host oracles and end-to-end CTRL margin checks for actual native output."""

from decimal import Decimal, localcontext
from fractions import Fraction
import math

import numpy as np

from hepta_pred1.models import softmax
from native_provider import Q, THETA, require

EPS = Fraction(1, 10**12)


def rational(value):
    return Fraction.from_float(float(value))


def sigmoid(value):
    with localcontext() as ctx:
        ctx.prec = 80
        z = Decimal(value.numerator) / Decimal(value.denominator)
        p = 1 / (1 + (-z).exp())
        return Fraction(p)


def compare_head(cue, source, native_logits, native_record):
    """Never calls a native provider. Exact rational dot plus host-only oracle."""
    features = [rational(value) for value in cue] + [Fraction(1)]
    represented = [round(value * Q) for value in features]
    accumulator = sum(weight * value for weight, value in zip(THETA, represented))
    require(native_record["features_q24"] == represented and native_record["accumulator_q48"] == accumulator
            and native_record["rounded_logit_q24"] == round(Fraction(accumulator, Q))
            and native_record["raw_choice"] == int(accumulator > 0), "actual native output differs from exact host oracle")
    native_z = Fraction(accumulator, Q * Q)
    require([rational(value) for value in native_logits] == [-native_z / 2, native_z / 2], "raw Q48 output was not used for probability logits")
    original_z = sum((Fraction(weight, Q) * value for weight, value in zip(THETA, features)), Fraction())
    feature_error = sum((abs(Fraction(weight, Q)) * abs(Fraction(value_q, Q) - value)
                         for weight, value_q, value in zip(THETA, represented, features)), Fraction())
    require(abs(native_z - original_z) <= feature_error, "exact input quantization bound failed")
    host_logits = source._cell.head.predict(np.asarray([cue], dtype=np.float64))[0]
    host_goal, native_goal = softmax(host_logits[None])[0], softmax(np.asarray(native_logits)[None])[0]
    source_p, native_p = sigmoid(original_z), sigmoid(native_z)
    for values, p in ((host_goal, source_p), (native_goal, native_p)):
        require(all(abs(rational(value) - ideal) <= EPS for value, ideal in zip(values, (1 - p, p))), "host softmax exceeds its declared numerical allowance")
    require(abs(native_p - source_p) <= feature_error / 4, "high-precision sigmoid Lipschitz check failed")
    # For exact probabilities, each outcome-value changes by at most delta_p.
    # Four softmax allowances and two dot allowances also cover finite arithmetic.
    effective = feature_error / 4 + 6 * EPS
    record = {"original_logit_fraction": str(original_z), "native_logit_fraction": str(native_z),
        "feature_logit_bound_fraction": str(feature_error), "sigmoid_bound_fraction": str(feature_error / 4),
        "effective_probability_bound_fraction": str(effective), "host_numeric_allowance": str(EPS),
        "host_goal": host_goal.tolist(), "native_goal": native_goal.tolist(),
        "raw_choice": native_record["raw_choice"], "rounded_choice": int(native_record["rounded_logit_q24"] > 0),
        "maximum_probability_difference": float(np.max(np.abs(native_goal - host_goal))),
        "oracle_scope": "pure host Fraction, Decimal and original hosted LocalHead; no native reference calls"}
    return host_goal, native_goal, record


def compare_control(host_goal, native_goal, outcomes, actual_values, head_record):
    require(np.asarray(outcomes).shape == (2, 2) and np.isfinite(outcomes).all()
            and np.all(np.asarray(outcomes) >= 0) and np.all(np.asarray(outcomes) <= 1), "original PRED probability domain differs")
    reference_values = [math.fsum(float(a) * float(b) for a, b in zip(host_goal, row)) for row in outcomes]
    for goal, observed in ((host_goal, reference_values), (native_goal, actual_values)):
        for row, value in zip(outcomes, observed):
            exact = sum((rational(a) * rational(b) for a, b in zip(goal, row)), Fraction())
            require(abs(rational(value) - exact) <= EPS, "CTRL dot exceeds its declared numerical allowance")
    source_margin = rational(reference_values[1]) - rational(reference_values[0])
    native_margin = rational(actual_values[1]) - rational(actual_values[0])
    bound = 2 * Fraction(head_record["effective_probability_bound_fraction"])
    require(abs(native_margin - source_margin) <= bound, "end-to-end action-value margin bound failed")
    host_action, native_action = (-1, 1)[source_margin > 0], (-1, 1)[native_margin > 0]
    sufficient = abs(source_margin) > bound
    require(not sufficient or native_action == host_action, "sufficient CTRL margin did not preserve physical action")
    return {"host_values": reference_values, "native_values": list(actual_values),
        "source_margin_fraction": str(source_margin), "native_margin_fraction": str(native_margin),
        "margin_error_fraction": str(abs(native_margin - source_margin)), "margin_error_bound_fraction": str(bound),
        "margin_sufficient": sufficient, "host_action": host_action, "native_action": native_action,
        "physical_action_changed": native_action != host_action}


def candidate_check(source, target, pred, data, rows):
    results = []
    for index in range(rows):
        cue = data["cue"][index]
        outputs, measurements = target._pool.predict_batch([(target._invocation_cell(), [cue])])
        before = target._pool.kernel.calls
        host_goal, native_goal, head = compare_head(cue, source, outputs[0][0], measurements[0]["native_rows"][0])
        outcomes = softmax(np.asarray([pred.kernel._model.forward(data["history"][index:index + 1],
            np.asarray([[float(action)]]))[0] for action in (-1, 1)]))
        values = [math.fsum(float(a) * float(b) for a, b in zip(native_goal, row)) for row in outcomes]
        control = compare_control(host_goal, native_goal, outcomes, values, head)
        require(target._pool.kernel.calls == before, "reference evaluation performed native work")
        require(not control["physical_action_changed"], "predeclared old-panel physical compatibility failed")
        results.append({"row": index, "native": measurements[0]["native_rows"][0], "head": head, "control": control})
    tiny = []
    a, b = THETA[:2]
    for desired in (-1, 0, 1):
        rhs = -THETA[4] * Q + desired
        x0 = (rhs * pow(a, -1, b)) % b
        if x0 > b // 2:
            x0 -= b
        x1 = (rhs - a * x0) // b
        cue = np.asarray([x0 / Q, x1 / Q, 0.0, 0.0])
        outputs, measurements = target._pool.predict_batch([(target._invocation_cell(), [cue])])
        native = measurements[0]["native_rows"][0]
        before = target._pool.kernel.calls
        _, _, report = compare_head(cue, source, outputs[0][0], native)
        require(native["accumulator_q48"] == desired and native["rounded_logit_q24"] == 0
                and target._pool.kernel.calls == before, "tiny-margin contract or pure oracle failed")
        tiny.append({"cue": cue.tolist(), "native": native, "comparison": report})
    return {"scope": "old phase-1701 engineering compatibility; no new efficacy or confidence claim",
            "rows": results, "tiny_margin_cases": tiny, "physical_action_changes": 0,
            "native_calls": rows + 3, "pure_host_oracle_native_calls": 0}
