"""Exact finite-path checks for a trainable absorbing generation clock."""
import argparse
import datetime
from fractions import Fraction as Q
import hashlib
import itertools
import json
from pathlib import Path
import platform
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCES = ("THEORY_ZH.md", "PROTOCOL.md", "check_jump_clock.py")
PLAN = dict(theta=["1/2", "1", "2"], horizon=["1/2", "1", "2"],
            cost_intercept=["0", "1/4"], cost_slope=["0", "1/8"],
            steps=[8, 16, 32, 64], baselines=["1/3", "-2/5"],
            cases=144, finite_paths=4464, exact_assertions=1188,
            random_draws=0, optimizer_updates=0, inner_wait_seconds=60)


def require(value, message):
    if not value:
        raise AssertionError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Expected regular file")
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def dump(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def capture(expected):
    freeze_path = HERE / "SOURCE_FREEZE.json"
    require(identity(freeze_path)["sha256"] == expected, "Freeze identity changed")
    freeze = json.loads(freeze_path.read_bytes())
    require(freeze["schema"] == "hepta.jump-clock-gradient.freeze.v1"
            and freeze["plan"] == PLAN and set(freeze["sources"]) == set(SOURCES),
            "Wrong source contract")
    observed = {name: identity(HERE / name) for name in SOURCES}
    require(observed == freeze["sources"], "Scientific source changed")
    return dict(freeze=identity(freeze_path), sources=observed,
                interpreter=identity(Path(sys.executable).resolve()))


def one_case(theta, horizon, intercept, slope, steps):
    h = horizon / steps
    q, p = theta * h, 1 - theta * h
    require(0 < q < 1, "Declared transition probability is not interior")
    cost = intercept + slope * theta
    # Enumerate every possible completion step and the no-event path.
    paths = []
    for k in range(1, steps + 1):
        weight, paid = p ** (k - 1) * q, k * h
        full_score = 1 / theta - (k - 1) * h / p
        paths.append((weight, 1 - cost * paid, -slope * paid,
                      full_score, 1 / theta, paid))
    paths.append((p ** steps, -cost * horizon, -slope * horizon,
                  -steps * h / p, Q(0), horizon))
    mass = sum(w for w, *_ in paths)
    mean_score = sum(w * score for w, f, direct, score, event, paid in paths)
    expected_paid = sum(w * paid for w, f, direct, score, event, paid in paths)
    objective = sum(w * f for w, f, direct, score, event, paid in paths)
    direct_term = sum(w * direct for w, f, direct, score, event, paid in paths)
    full = sum(w * (direct + f * score) for w, f, direct, score, event, paid in paths)
    event_only = sum(w * (direct + f * event) for w, f, direct, score, event, paid in paths)
    # Independently differentiate the closed geometric-sum objective.
    completed = 1 - p ** steps
    completed_derivative = steps * h * p ** (steps - 1)
    closed_objective = completed * (1 - cost / theta)
    closed_derivative = (completed_derivative * (1 - cost / theta)
                         + completed * (cost / theta ** 2 - slope / theta))
    checks = [
        ("mass", mass, Q(1)), ("mean_full_score", mean_score, Q(0)),
        ("paid_time", expected_paid, completed / theta),
        ("objective", objective, closed_objective),
        ("full_derivative", full, closed_derivative),
        ("direct_term", direct_term, -slope * completed / theta),
    ]
    baseline_values = {}
    for baseline in map(Q, PLAN["baselines"]):
        estimate = sum(w * (direct + (f - baseline) * score)
                       for w, f, direct, score, event, paid in paths)
        checks.append(("baseline_" + str(baseline), estimate, closed_derivative))
        baseline_values[str(baseline)] = str(estimate)
    for name, actual, wanted in checks:
        require(actual == wanted, "Exact mismatch: " + name)
    pure_reward = intercept == 0 and slope == 0
    if pure_reward:
        require(event_only > closed_derivative, "Missing-survival negative control did not fail")
    return dict(theta=str(theta), horizon=str(horizon), cost_intercept=str(intercept),
                cost_slope=str(slope), steps=steps, h=str(h), q=str(q), paths=len(paths),
                assertions=len(checks) + int(pure_reward), mass=str(mass),
                mean_full_score=str(mean_score), expected_paid_time=str(expected_paid),
                objective=str(objective), closed_objective=str(closed_objective),
                full_derivative=str(full), closed_derivative=str(closed_derivative),
                direct_term=str(direct_term), event_only_estimate=str(event_only),
                event_only_bias=str(event_only - closed_derivative),
                pure_reward_negative_control=pure_reward, baselines=baseline_values)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    require(args.output.is_absolute(), "Absolute output path required")
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication),
            "Exact publication commit required")
    require(not args.output.resolve().is_relative_to(HERE)
            and not HERE.is_relative_to(args.output.resolve()), "Isolated output required")
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    result = dict(schema="hepta.jump-clock-gradient.result.v1", publication=args.publication,
                  plan=PLAN, cases=0, finite_paths=0, exact_assertions=0,
                  pure_reward_negative_controls=0, shards={}, random_draws=0,
                  optimizer_updates=0, passed=False, actual_os_exit_must_be_recorded_by_external_waiter=True,
                  started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  runtime=dict(python=sys.version, implementation=platform.python_implementation()))
    current, code = None, 1
    try:
        result["identity_before"] = capture(args.freeze_sha256)
        require(not any(name in sys.modules for name in ("torch", "numpy")),
                "This exact check requires no scientific runtime")
        for steps in PLAN["steps"]:
            rows = []
            for parameters in itertools.product(PLAN["theta"], PLAN["horizon"],
                                                  PLAN["cost_intercept"], PLAN["cost_slope"]):
                require(time.monotonic() - started < PLAN["inner_wait_seconds"], "Inner deadline")
                current = dict(parameters=parameters, steps=steps)
                row = one_case(*map(Q, parameters), steps)
                rows.append(row)
                result["cases"] += 1
                result["finite_paths"] += row["paths"]
                result["exact_assertions"] += row["assertions"]
                result["pure_reward_negative_controls"] += int(row["pure_reward_negative_control"])
            path = args.output / ("cases_N" + str(steps) + ".json")
            dump(path, rows)
            result["shards"][path.name] = identity(path)
        require(all(result[key] == PLAN[key] for key in ("cases", "finite_paths", "exact_assertions")),
                "Incomplete fixed-case inventory")
        require(result["pure_reward_negative_controls"] == 36, "Incomplete negative controls")
        code = 0
    except BaseException:
        result["failure"] = traceback.format_exc()
        result["current_case"] = current
        result["partial_current_shard"] = locals().get("rows", [])
    try:
        result["identity_after"] = capture(args.freeze_sha256)
        require(result["identity_before"] == result["identity_after"], "Source or interpreter changed")
    except BaseException:
        result["identity_failure"] = traceback.format_exc()
        code = 1
    result.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - started,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(args.output / "RESULT.json", result)
    members = {p.name: identity(p) for p in sorted(args.output.iterdir()) if p.is_file()}
    dump(args.output / "MANIFEST.json", members)
    print(json.dumps({k: result[k] for k in ("passed", "exit_code", "cases", "finite_paths",
                                          "exact_assertions", "pure_reward_negative_controls")}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
