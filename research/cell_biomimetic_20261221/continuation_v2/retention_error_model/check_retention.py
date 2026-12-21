"""Frozen exact finite checks, independent event and Markov implementations."""

import argparse
import gzip
import hashlib
import itertools
import json
import platform
import sys
import time
from fractions import Fraction as F
from pathlib import Path

from exact_retention import retention

RATES = [
    (F(0), F(0)), (F(1, 100), F(0)), (F(0), F(1, 100)),
    (F(1, 100), F(1, 100)), (F(1, 4), F(1, 8)),
    (F(1, 2), F(1, 2)), (F(1), F(0)), (F(0), F(1)),
]
SOURCE_NAMES = ["RETENTION_ERROR_ZH.md", "exact_retention.py", "check_retention.py"]


def encode(value):
    if isinstance(value, F):
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def event_enumeration(q, r, horizon):
    """Track cue identity AND numeric payload; no calls to the closed form."""
    probabilities = {"H": 1 - q - r, "W": q, "R": r}
    total = {name: F(0) for name in [
        "empty", "correct_first", "correct_latest", "mse_first_over_variance",
        "mse_latest_over_variance", "native_calls", "logical_work",
    ]}
    probability_mass = F(0)
    paths = 0
    for actions in itertools.product("HWR", repeat=horizon):
        action_probability = F(1)
        for action in actions:
            action_probability *= probabilities[action]
        for payloads in itertools.product((-1, 1), repeat=horizon + 1):
            paths += 1
            weight = action_probability / (2 ** (horizon + 1))
            first = latest = 0
            calls = 3
            for step, action in enumerate(actions, start=1):
                if action == "R":
                    first = latest = None
                    calls += 2
                elif action == "W":
                    if first is None:
                        first = step
                        calls += 1
                    latest = step
                    calls += 2
                assert (first is None) == (latest is None)
            calls += 2
            f_value = 0 if first is None else payloads[first]
            l_value = 0 if latest is None else payloads[latest]
            observations = {
                "empty": int(first is None),
                "correct_first": int(first == 0),
                "correct_latest": int(latest == 0),
                "mse_first_over_variance": (f_value - payloads[0]) ** 2,
                "mse_latest_over_variance": (l_value - payloads[0]) ** 2,
                "native_calls": calls,
                "logical_work": horizon + 2 + 2 * calls,
            }
            for key, value in observations.items():
                total[key] += weight * value
            probability_mass += weight
    assert probability_mass == 1
    return total, paths


def multiply(distribution, matrix):
    return [sum(distribution[i] * matrix[i][j] for i in range(3)) for j in range(3)]


def markov_rows(q, r, maximum):
    """Matrix calculation, with cost accumulation from the preceding state."""
    first = latest = [F(1), F(0), F(0)]
    f_matrix = [[1-r, r, F(0)], [F(0), 1-q, q], [F(0), r, 1-r]]
    l_matrix = [[1-q-r, r, q], [F(0), 1-q, q], [F(0), r, 1-r]]
    calls = F(5)
    for horizon in range(maximum + 1):
        assert sum(first) == sum(latest) == 1 and first[1] == latest[1]
        yield horizon, {
            "empty": first[1],
            "correct_first": first[0],
            "correct_latest": latest[0],
            "mse_first_over_variance": first[1] + 2 * first[2],
            "mse_latest_over_variance": latest[1] + 2 * latest[2],
            "native_calls": calls,
            "logical_work": horizon + 2 + 2 * calls,
        }
        calls += 2 * r + q * (2 + first[1])
        first = multiply(first, f_matrix)
        latest = multiply(latest, l_matrix)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    origin = Path(__file__).resolve().parent
    pins = {name: hashlib.sha256((origin / name).read_bytes()).hexdigest() for name in SOURCE_NAMES}
    wall_start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
    rows = []
    total_paths = 0
    for q, r in RATES:
        for horizon in range(5):
            actual, paths = event_enumeration(q, r, horizon)
            expected = retention(q, r, horizon)
            assert actual == expected, (q, r, horizon, actual, expected)
            total_paths += paths
            rows.append({"method": "full_event_payload_enumeration", "q": q, "r": r,
                         "T": horizon, "paths": paths, "values": actual})
        for horizon, actual in markov_rows(q, r, 256):
            expected = retention(q, r, horizon)
            assert actual == expected, (q, r, horizon)
            gap = actual["mse_latest_over_variance"] - actual["mse_first_over_variance"]
            assert gap == 2 * ((1-r)**horizon - (1-q-r)**horizon) >= 0
            rows.append({"method": "markov_matrix_and_step_cost", "q": q, "r": r,
                         "T": horizon, "values": actual})
    refusals = 0
    bad = [
        (0.1, F(0), 4), (F(0), 0.1, 4), (F(-1, 10), F(0), 4),
        (F(3, 4), F(1, 2), 4), (F(0), F(-1, 100), 4),
        (F(0), F(0), -1), (F(0), F(0), True),
        (F(0), F(0), 4097), (F(1, 2**65), F(0), 4),
    ]
    for case in bad:
        try:
            retention(*case)
        except (TypeError, ValueError):
            refusals += 1
        else:
            raise AssertionError(("missing invalid-input refusal", case))
    assert refusals == len(bad)
    # A concrete nonmonotonicity counterexample: lower MSE need not retain more.
    less_reset = retention(F(1, 4), F(1, 16), 64)
    more_reset = retention(F(1, 4), F(1, 2), 64)
    for reset_rate, closed in [(F(1, 16), less_reset), (F(1, 2), more_reset)]:
        terminal = None
        for horizon, independent in markov_rows(F(1, 4), reset_rate, 64):
            terminal = (horizon, independent)
        assert terminal == (64, closed)
    assert more_reset["mse_first_over_variance"] < less_reset["mse_first_over_variance"]
    assert more_reset["correct_first"] < less_reset["correct_first"]
    rows.append({"method": "nonmonotone_reset_counterexample", "q": F(1, 4), "T": 64,
                 "less_reset_rate": F(1, 16), "more_reset_rate": F(1, 2),
                 "less_reset": less_reset, "more_reset": more_reset})
    for name, sha in pins.items():
        assert hashlib.sha256((origin / name).read_bytes()).hexdigest() == sha
    trace = gzip.compress((json.dumps(encode(rows), separators=(",", ":"))+"\n").encode(), mtime=0)
    (out / "TRACE.json.gz").write_bytes(trace)
    result = {
        "schema": "hepta.retention-error.exact-checks.v1", "status": "PASS",
        "source_sha256": pins, "event_enumeration_cases": len(RATES)*5,
        "event_payload_paths": total_paths, "markov_cases": len(RATES)*257,
        "nonmonotone_counterexamples": 1, "malformed_refusals": refusals,
        "nonmonotone_independent_terminal_comparisons": 2,
        "trace_rows": len(rows), "trace_sha256": hashlib.sha256(trace).hexdigest(),
        "new_fits": 0, "new_rng_draws": 0, "native_calls": 0,
        "wall_ns": time.perf_counter_ns()-wall_start,
        "process_cpu_ns": time.process_time_ns()-cpu_start,
        "python": sys.version.split()[0], "platform": platform.platform(),
        "scope": "conditional iid hold model only; exact arithmetic, no measured native speed",
    }
    (out / "RESULT.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
