"""Finite exact arithmetic for the prospective adapter; invokes no model API."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from fractions import Fraction as F

Q = 1 << 24
Q12 = 4096
ALPHA, KAPPA, EPSILON = F(27, 32), F(3, 64), F(5, 4 * Q)
EXPECTED_PROTOCOL = "23aee71253e8008f97aa2b9ee6b7cf10f6ecd07b438de32cf7bb5844edb07ef8"
DIRECTORY = Path(__file__).resolve().parent


def fraction_json(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    raise TypeError(type(value).__name__)


def encode(value):
    return (json.dumps(value, default=fraction_json, sort_keys=True, indent=2) + "\n").encode()


def publish(path, value):
    raw = encode(value)
    if len(raw) > 65536:
        raise ValueError("arithmetic_report_too_large")
    descriptor, temporary = tempfile.mkstemp(prefix=".arithmetic-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        os.unlink(temporary)
    return hashlib.sha256(raw).hexdigest()


def budget(horizon):
    return ((1 - ALPHA) ** 2 / 16 - (1 - ALPHA) * EPSILON) / (
        horizon + 2 * ALPHA + 2 * (1 - ALPHA)
    )


def floor(value):
    return value.numerator // value.denominator


def head_drift(words):
    return KAPPA * F(Q12 * words, Q)


def a01(protocol):
    family = protocol["family"]
    serial, batch = budget(4), budget(2)
    assert serial == F(family["serial_nu"]) == F(3276775, 12884901888)
    assert batch == F(family["batch_nu"]) == F(3276775, 8589934592)
    raw_limits = [floor(serial * Q / KAPPA), floor(batch * Q / KAPPA)]
    word_limits = [limit // Q12 for limit in raw_limits]
    assert raw_limits == [91021, 136532] and word_limits == [22, 33]
    for bound, words in ((serial, 22), (batch, 33)):
        assert head_drift(words) <= bound < head_drift(words + 1)
    return {"nu": [serial, batch], "raw_limits": raw_limits, "head_word_limits": word_limits}


def aggregate(horizon, first):
    cap = budget(horizon)
    first_drift = head_drift(first)
    endpoint_drift = head_drift(2 * first)
    assert 0 < first_drift <= cap < endpoint_drift
    return {"H": horizon, "words": [0, first, 2 * first],
            "first_and_pending_relative_drift": first_drift,
            "active_to_endpoint_drift": endpoint_drift, "budget": cap}


def a04(protocol):
    case = protocol["arithmetic_cases"][3]
    assert case["dimensions"] == [1, 1, 4]
    assert case["first_layer"] == [Q12, 0]
    assert case["head_hidden_row"] == [Q12] * 4
    assert case["head_bias_row"] == [0] * 4
    logits, drives = [], []
    for word in case["input_pair"]:
        hidden = max(-Q12, min(Q12, (word * Q12 + Q12 // 2) // Q12))
        raw = [hidden * Q12] * 4
        logits.append(raw)
        drives.append([F(max(-Q, min(Q, value)), Q) for value in raw])
    assert logits == [[-Q] * 4, [Q] * 4]
    assert drives == [[F(-1)] * 4, [F(1)] * 4]
    delta = max(abs(left - right) for left, right in zip(*drives))
    lower = F(11930877, 9 * Q)
    assert case["same_artifact_B"] == 0 and delta == 2
    assert lower > max(budget(4), budget(2))
    return {"hand_arithmetic_logits": logits, "frozen_drive_distance": delta,
            "same_artifact_head_bound": 0, "ideal_witness_lower_bound": lower,
            "fixed_drive_upper_bound": KAPPA * delta,
            "lower_bound_argument": "exp(1/4)>=5/4; tanh(1/8)>=1/9",
            "actual_Rust_evaluations": 0}


def a05(protocol):
    case = protocol["arithmetic_cases"][4]
    words = case["head_bias_pair"]
    raw = [Q12 * word for word in words]
    clipped = [max(-Q, min(Q, value)) for value in raw]
    assert raw == [2 * Q, 3 * Q] and clipped == [Q, Q]
    bound = Q12 * abs(words[1] - words[0])
    assert bound == Q
    return {"constant_four_head_raw_values": raw, "clipped_words": clipped,
            "raw_head_bound": bound, "actual_fixed_drive_distance": F(0),
            "function_changed": False}


def gap(features, biases, temperature):
    assert temperature > 0
    return ((biases[0] - biases[1]) / temperature,
            tuple((left - right) / temperature
                  for left, right in zip(*features)))


def a06():
    first = tuple(F(1, 4) if index == 1 else F(0) for index in range(8))
    second = tuple(-value for value in first)
    features, biases = (first, second), (F(0), F(0))
    base = gap(features, biases, F(1))
    shifted = gap(features, (F(1, 8), F(1, 8)), F(1))
    scaled = gap(tuple(tuple(2 * value for value in row) for row in features),
                 tuple(2 * value for value in biases), F(2))
    assert base == gap(features, biases, F(1)) == shifted == scaled
    gap_range = abs(base[0]) + F(1, 2) * sum(map(abs, base[1]))
    assert gap_range <= 8
    assert F(3, 4) * (1 + F(1, 4) * sum(map(abs, base[1]))) == ALPHA
    return {"canonical_gap": base, "representations": 3,
            "common_gap_range": gap_range, "functionally_equal": True}


def a07():
    probabilities = [0, 1, Q // 2, Q - 1, Q]
    pair = (Q // 3, Q - 17)
    results = []
    for probability in probabilities:
        mixed = tuple((probability * word + (Q - probability) * word + Q // 2) // Q
                      for word in pair)
        assert mixed == pair
        results.append(mixed)
    return {"probability_words": probabilities, "peer_pair": pair,
            "finite_hand_mixture_results": results, "hand_coordinate_evaluations": 10,
            "universal_identity_proved_in": "THEORY.md Section 5"}


def a08(protocol):
    coefficients = protocol["arithmetic_cases"][7]["da"]
    assert coefficients == [11930877, 11733238, 11502410, 11235433]
    assert all(0 < value <= 3 * Q // 4 for value in coefficients)
    return {"registered_prepared_da": coefficients, "nondegenerate": True,
            "profiles_regenerated_in_this_check": False}


def a09(protocol):
    case = protocol["arithmetic_cases"][8]
    raw = Q12 * (case["max_hidden"] + 1) * case["max_abs_i16_difference"]
    assert raw == case["expected_max_raw_bound"] == 275142144000
    assert 0 < raw < 2**63
    return {"max_raw_bound_q24": raw, "integer_type_limit": 2**63 - 1}


def main():
    if not __debug__:
        raise RuntimeError("unoptimized_python_required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source_names = ("verify_arithmetic.py", "PROTOCOL.json", "PROTOCOL_V2.json", "THEORY.md",
                    "INTERFACE.md", "SOURCE_BINDINGS.json", "README.md")
    before = {name: hashlib.sha256((DIRECTORY / name).read_bytes()).hexdigest()
              for name in source_names}
    assert before["PROTOCOL_V2.json"] == EXPECTED_PROTOCOL
    protocol = json.loads((DIRECTORY / "PROTOCOL_V2.json").read_bytes())
    assert [row["id"] for row in protocol["arithmetic_cases"]] == [
        "A01", "A02", "A03", "A04", "A05", "A06", "A07", "A08", "A09"]
    cases = (lambda: a01(protocol), lambda: aggregate(4, 22),
             lambda: aggregate(2, 33), lambda: a04(protocol),
             lambda: a05(protocol), a06, a07, lambda: a08(protocol), lambda: a09(protocol))
    started, cpu_started = time.monotonic_ns(), time.process_time_ns()
    report = {"schema": "hepta.memory-router-arithmetic.v1", "source_before": before,
              "attempted": [], "completed": [],
              "actual_calls": {"memory": 0, "Cell": 0, "HIA": 0, "native": 0},
              "scope": "integer/rational verification; no imported model/owner implementation"}
    try:
        for index, case in enumerate(cases, 1):
            identifier = f"A{index:02}"
            report["attempted"].append(identifier)
            phase = time.monotonic_ns()
            result = case()
            report["completed"].append({"id": identifier, "result": result,
                                        "wall_ns": time.monotonic_ns() - phase})
        after = {name: hashlib.sha256((DIRECTORY / name).read_bytes()).hexdigest()
                 for name in source_names}
        report["source_after"] = after
        assert after == before
        report["passed"] = True
    except BaseException as error:
        report["passed"] = False
        report["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        report["wall_ns"] = time.monotonic_ns() - started
        report["cpu_ns"] = time.process_time_ns() - cpu_started
        digest = publish(args.output, report)
        print(json.dumps({"output": str(args.output), "sha256": digest,
                          "passed": report.get("passed", False),
                          "attempted": len(report["attempted"]),
                          "completed": len(report["completed"])}, sort_keys=True))


if __name__ == "__main__":
    main()
