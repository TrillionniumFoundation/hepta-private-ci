"""Frozen independent finite checks; no RNG, fitted model or native calls."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import platform
import sys
import time

from shared_exact import encode, mixture, nonstationary, stationary

HERE = Path(__file__).resolve().parent
PROFILES = ((F(0), F(0)), (F(1, 4), F(0)), (F(0), F(1, 4)),
            (F(1, 4), F(1, 8)), (F(1), F(0)), (F(0), F(1)))
INITIAL = (F(0), F(1, 3), F(1))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def matrices(p, hazards):
    # State order C,E,W: independent stepwise distribution updates.
    first, latest = (p, 1 - p, F(0)), (p, 1 - p, F(0))
    for q, r in hazards:
        h = 1 - q - r
        mf = ((1 - r, r, F(0)), (F(0), 1 - q, q), (F(0), r, 1 - r))
        ml = ((h, r, q), (F(0), 1 - q, q), (F(0), r, 1 - r))
        first = tuple(sum(first[i] * mf[i][j] for i in range(3)) for j in range(3))
        latest = tuple(sum(latest[i] * ml[i][j] for i in range(3)) for j in range(3))
    require(sum(first) == sum(latest) == 1 and first[1] == latest[1], "same empty event")
    return dict(correct_first=first[0], correct_latest=latest[0], empty=first[1],
                mse_first=first[1] + 2 * first[2], mse_latest=latest[1] + 2 * latest[2])


def enumerate_payloads(p, q, r, horizon, mean):
    result = {k: F(0) for k in ("correct_first", "correct_latest", "empty", "mse_first", "mse_latest")}
    paths = 0
    for initialized, probability in ((False, 1 - p), (True, p)):
        for actions in itertools.product((0, 1, 2), repeat=horizon):
            event_probability = probability
            for action in actions:
                event_probability *= (1 - q - r, q, r)[action]
            for signs in itertools.product((-1, 1), repeat=horizon + 1):
                paths += 1
                if event_probability == 0:
                    continue
                payloads = tuple(F(x) + mean for x in signs)
                first = latest = 0 if initialized else None
                for index, action in enumerate(actions, 1):
                    if action == 2:
                        first = latest = None
                    elif action == 1:
                        if first is None:
                            first = index
                        latest = index
                weight = event_probability / (1 << (horizon + 1))
                result["correct_first"] += weight * (first == 0)
                result["correct_latest"] += weight * (latest == 0)
                require((first is None) == (latest is None), "pathwise same empty event")
                result["empty"] += weight * (first is None)
                for name, stored in (("mse_first", first), ("mse_latest", latest)):
                    value = F(0) if stored is None else payloads[stored]
                    result[name] += weight * (value - payloads[0]) ** 2
    return result, paths


def shared_examples(trace):
    examples = (
        ("common_error_environment", ((F(99, 100), F(1), F(0), F(0)), (F(1, 100), F(1), F(1), F(0))), 511),
        ("initial_success_selects_high_risk", ((F(1, 2), F(1), F(0), F(1)), (F(1, 2), F(0), F(0), F(0))), 8),
        ("no_initial_success", ((F(1), F(0), F(1, 4), F(1, 8)),), 8),
    )
    for name, regimes, horizon in examples:
        values = mixture(regimes, horizon)
        independent = {k: sum(w * matrices(p, ((q, r),) * horizon)[k] for w, p, q, r in regimes)
                       for k in ("correct_first", "correct_latest", "empty", "mse_first", "mse_latest")}
        require(all(values[k] == v for k, v in independent.items()), "integrated exact distributions")
        pooled_p, pooled_q, pooled_r = (sum(row[0] * row[j] for row in regimes) for j in (1, 2, 3))
        pooled = stationary(pooled_p, pooled_q, pooled_r, horizon)
        if name == "common_error_environment":
            require(values["correct_latest"] == F(99, 100) and pooled["correct_latest"] == F(99, 100) ** 511,
                    "same marginal rate, different long-term retention")
        elif name == "initial_success_selects_high_risk":
            require(values["correct_first"] == values["conditional_correct_first"] == 0
                    and pooled["correct_first"] > 0, "posterior selection cannot be ignored")
        else:
            require(values["initial_success"] == 0 and values["conditional_correct_latest"] is None,
                    "empty conditional subgroup is undefined")
        trace.append(dict(kind="shared_environment", name=name, regimes=regimes, T=horizon, actual=values, pooled=pooled))
    return len(examples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    names = ("SHARED_RETENTION_ZH.md", "shared_exact.py", "check_shared.py")
    pins = {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in names}
    trace, enumerated, matrix_cases, path_count = [], 0, 0, 0
    for p, (q, r), horizon, mean in itertools.product(INITIAL, PROFILES, range(5), (F(0), F(2))):
        expected = stationary(p, q, r, horizon)
        for key in ("mse_first", "mse_latest"):
            expected[key] += mean * mean * expected["empty"]
        actual, paths = enumerate_payloads(p, q, r, horizon, mean)
        require(actual == expected, "complete exact payload/event enumeration")
        path_count += paths
        enumerated += 1
        trace.append(dict(kind="payload_enumeration", p=p, q=q, r=r, T=horizon,
                          mean=mean, variance=F(1), paths=paths, values=actual))
    for p, (q, r) in itertools.product(INITIAL, PROFILES):
        for horizon in range(129):
            expected = stationary(p, q, r, horizon)
            actual = matrices(p, ((q, r),) * horizon)
            require(expected == actual, "stationary distribution versus formula")
            require(actual["mse_first"] <= actual["mse_latest"], "fixed original cue ordering")
            trace.append(dict(kind="stationary_matrix", p=p, q=q, r=r, T=horizon, values=actual))
            matrix_cases += 1
    varying = 0
    for p, horizon in itertools.product(INITIAL, range(6)):
        for hazards in itertools.product((PROFILES[1], PROFILES[3]), repeat=horizon):
            actual = matrices(p, hazards)
            require(actual == nonstationary(p, hazards), "independent nonstationary matrix")
            trace.append(dict(kind="varying_matrix", p=p, hazards=hazards, values=actual))
            varying += 1
    examples = shared_examples(trace)
    require((enumerated, path_count, matrix_cases, varying, examples, len(trace))
            == (180, 223920, 2322, 189, 3, 2694), "complete frozen grid")
    malformed = 0
    bad_calls = (lambda: stationary(True, F(0), F(0), 1), lambda: stationary(F(1), .1, F(0), 1),
                 lambda: stationary(F(1), F(3, 4), F(3, 4), 1), lambda: stationary(F(1), F(0), F(0), True),
                 lambda: stationary(F(1), F(0), F(0), -1), lambda: nonstationary(F(1), [(F(0), F(0))]),
                 lambda: mixture((), 1), lambda: mixture(((F(1, 2), F(1), F(0), F(0)),), 1),
                 lambda: mixture(((F(0), F(1), F(0), F(0)), (F(1), F(1), F(0), F(0))), 1))
    for call in bad_calls:
        try:
            call()
        except ValueError:
            malformed += 1
        else:
            raise AssertionError("malformed input accepted")
    require(malformed == 9, "all malformed profiles refused")
    require(pins == {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in names}, "source unchanged")
    raw = (json.dumps(encode(trace), sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (args.output / "TRACE.json.gz").open("xb") as target:
        with gzip.GzipFile(fileobj=target, filename="", mode="wb", mtime=0) as compressed:
            compressed.write(raw)
    result = dict(schema="hepta.shared-retention.exact-checks.v1", status="PASS", source_sha256=pins,
                  payload_cases=enumerated, enumerated_payload_event_paths=path_count, stationary_matrix_cases=matrix_cases,
                  nonstationary_matrix_cases=varying, shared_environment_examples=examples, malformed_refusals=malformed,
                  trace_rows=len(trace), trace_sha256=hashlib.sha256((args.output / "TRACE.json.gz").read_bytes()).hexdigest(),
                  fits=0, rng_draws=0, native_calls=0, model_calls=0, wall_ns=time.perf_counter_ns() - wall,
                  process_cpu_ns=time.process_time_ns() - cpu, python=sys.version.split()[0], platform=platform.platform(),
                  scope="conditional theory and constructed checks; no learned gate result or production adoption")
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
