"""Exact affine imitation on an explicitly task-sufficient observable port.

This is a numerical research backend. Its input contract is fixed; it does not
infer arbitrary natural-language tasks, grant permissions, or settle credit.
"""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import sys

sys.path.insert(0, str(Path(__file__).parent / "reference"))
import environment as env
import trace_inputs

Q = 1 << 24
WIDTH = 11
ACTIONS = "ABCDEF"


def encode(observation, remove_stage=False):
    trace_inputs.semantic_prompt(observation)
    if observation["action_contract"] != env.ACTION_CONTRACT:
        raise ValueError("unknown action contract")
    if observation["task"] != env.TASKS[observation["source"]]:
        raise ValueError("unknown task contract")
    permission = observation["permission"]
    stage = observation["stage"]
    validity = observation.get("validation", {}).get("valid", None)
    # All fields are public before the action. No numeric validation is computed
    # here: validation is the result of the environment's already executed tool.
    return [1] + [int(permission == p) for p in ("pending", "granted", "denied")] + [
        int(stage == s and not remove_stage)
        for s in ("start", "snapshot_ready", "validated", "committed")
    ] + [int(validity is v) for v in (None, False, True)]


def moments(rows, remove_stage=False, labels=None):
    gram = [[Fraction(0) for _ in range(WIDTH)] for _ in range(WIDTH)]
    cross = [[Fraction(0) for _ in ACTIONS] for _ in range(WIDTH)]
    if labels is None:
        labels = [r["action"] for r in rows]
    if len(labels) != len(rows) or len({r["event_id"] for r in rows}) != len(rows):
        raise ValueError("mismatched labels or repeated event identity")
    for row, label in zip(rows, labels):
        x = encode(row["observation"], remove_stage)
        for i in range(WIDTH):
            for j in range(WIDTH):
                gram[i][j] += x[i] * x[j]
            cross[i][label] += x[i]
    return gram, cross


def solve(gram, cross):
    # Exactly one unit ridge prior at zero, including bias. No model selection.
    augmented = [[gram[i][j] + int(i == j) for j in range(WIDTH)] + cross[i][:]
                 for i in range(WIDTH)]
    for j in range(WIDTH):
        pivot = augmented[j][j]
        if pivot <= 0:
            raise ValueError("nonpositive ridge pivot")
        augmented[j] = [v / pivot for v in augmented[j]]
        for i in range(WIDTH):
            if i != j:
                factor = augmented[i][j]
                augmented[i] = [a - factor * b for a, b in zip(augmented[i], augmented[j])]
    coefficients = [row[WIDTH:] for row in augmented]
    for i in range(WIDTH):
        for k in range(len(ACTIONS)):
            assert sum((gram[i][j] + int(i == j)) * coefficients[j][k]
                       for j in range(WIDTH)) == cross[i][k]
    return coefficients


def quantize(value):
    value *= Q
    sign = -1 if value < 0 else 1
    numerator, denominator = abs(value.numerator), value.denominator
    whole, remainder = divmod(numerator, denominator)
    return sign * (whole + int(2 * remainder >= denominator))


def fit(rows, remove_stage=False, labels=None):
    coefficients = solve(*moments(rows, remove_stage, labels))
    weights = [[quantize(v) for v in row] for row in coefficients]
    if max(abs(v) for row in weights for v in row) > 8 * Q:
        raise ValueError("native Q24 parameter limit")
    return {"weights_q24": weights, "remove_stage": remove_stage,
            "ridge": "1", "prior": "zero", "feature_width_with_bias": WIDTH,
            "training_events": len(rows), "backward_calls": 0,
            "continuous_normal_equations_exact": True}


def choose(model, observation):
    x = encode(observation, model["remove_stage"])
    # Features are exact zero/one, so this equals truncation of the full Q48
    # accumulator under CellHeadV1's Q24 semantics, without rounding ambiguity.
    scores = [sum(x[i] * model["weights_q24"][i][j] for i in range(WIDTH))
              for j in range(len(ACTIONS))]
    if max(abs(v) for v in scores) > 8 * Q:
        raise ValueError("native Q24 output limit")
    action = max(range(len(ACTIONS)), key=lambda j: scores[j])
    ordered = sorted(scores, reverse=True)
    return ACTIONS[action], scores, ordered[0] - ordered[1]


def exact_objective(model, rows):
    weights = [[Fraction(v, Q) for v in row] for row in model["weights_q24"]]
    total = sum(v * v for row in weights for v in row)
    for row in rows:
        x = encode(row["observation"], model["remove_stage"])
        for k in range(len(ACTIONS)):
            error = sum(x[i] * weights[i][k] for i in range(WIDTH)) - int(k == row["action"])
            total += error * error
    return str(total)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_new(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
