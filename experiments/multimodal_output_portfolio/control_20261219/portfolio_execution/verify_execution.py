"""Execute frozen calibrated lotteries and independently check integer rounding."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
from bisect import bisect_right
import gzip
import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parent
CALIB = ROOT.parent / "episode_calibration"
PRIOR = ROOT.parents[1] / "control_20261214"
sys.path[:0] = [str(CALIB), str(PRIOR)]
import calibration_core as core
import constrained_generation as original
import learned_control as base
from portfolio_executor import compile_lottery, sample_lottery


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def decoded(obj):
    if set(obj) == {"exact", "display"}:
        return F(*map(int, obj["exact"]))
    return obj


def encoded(obj):
    if isinstance(obj, F):
        return {"exact": [str(obj.numerator), str(obj.denominator)], "display": float(obj)}
    if isinstance(obj, np.generic):
        return obj.item()
    raise TypeError(type(obj).__name__)


def rounding_checks(p):
    rows = []
    for low in map(F, p["rounding_fixture"]["low_failure"]):
        for high in map(F, p["rounding_fixture"]["high_failure"]):
            if high <= low:
                continue
            weight = (F(1, 10) - low) / (high - low)
            bounds = [{"F": low, "L": F(-2, 5), "M": F(223, 100)},
                      {"F": high, "L": F(1), "M": F(13, 100)}]
            for bits in p["rounding_fixture"]["bits"]:
                for mode in ("expected", "entropic"):
                    out = compile_lottery((1 - weight, weight), bounds, mode, bits)
                    key, sign = ("L", -1) if mode == "expected" else ("M", 1)
                    record = {"low": low, "high": high, "mode": mode, "bits": bits, "compiled": out}
                    if bits <= 8:
                        denominator = 1 << bits
                        feasible = [k for k in range(denominator + 1)
                                    if F(denominator - k, denominator) * low + F(k, denominator) * high <= F(1, 10)]
                        objective = lambda k: sign * (F(denominator - k, denominator) * bounds[0][key] + F(k, denominator) * bounds[1][key])
                        best = min(feasible, key=objective)
                        assert out["counts"][1] == best
                        record["independent_integer_oracle"] = {"enumerated": denominator + 1, "feasible": len(feasible), "best_high_count": best}
                    rows.append(record)
    rounding_counterexample = {"weight": F(1, 3), "denominator": 8, "high_failure": F(3, 10),
                               "floor_failure": F(3, 40), "nearest_failure": F(9, 80)}
    assert rounding_counterexample["floor_failure"] <= F(1, 10) < rounding_counterexample["nearest_failure"]
    paths = []
    for root in range(2):
        for first in range(2):
            for second in range(2):
                paths.append({"root": root, "step_draws": [first, second], "frozen_output": [root, root],
                              "resampled_output": [first, second], "probability": F(1, 8), "frozen_quality": 1,
                              "resampled_quality": int(first == second)})
    assert sum(r["probability"] * r["frozen_quality"] for r in paths) == 1
    assert sum(r["probability"] * r["resampled_quality"] for r in paths) == F(1, 2)
    return {"rounding": rows, "round_nearest_violation": rounding_counterexample, "immutable_component_counterexample": paths}


def policy_catalogue(c, record, old, nominal, graph, horizon):
    policies = []
    for candidate in record["candidates"]:
        name = candidate["name"]
        if name == "nominal_quality":
            policy = np.zeros((len(graph["nodes"]), 5))
            for i, (calls, state) in enumerate(graph["nodes"]):
                remaining = horizon - sum(calls)
                action = nominal["actions"][c][remaining - 1][state] if remaining else 0
                policy[i, action] = 1
        else:
            policy = original.decode_policy(old["contexts"][c]["profiles"][name]["policy"], graph)
        cdf, counts = core.cdf_counts(policy, 40)
        assert digest(counts.astype("<i8").tobytes()) == candidate["policy_counts_sha256"]
        policies.append(cdf)
    return policies


def scalar_replay(graph, policies, kernel, root_counts, draws, horizon):
    """Independent path-by-path replay: binary search and explicit path state."""
    root_cdf, total = [], 0
    for count in root_counts:
        total += count
        root_cdf.append(total)
    result, components = [], []
    for words in draws.tolist():
        component = bisect_right(root_cdf, words[0])
        calls, state, node = [0, 0, 0, 0], 0, 0
        for step in range(horizon):
            action = bisect_right(policies[component][node].tolist(), words[1 + 2 * step])
            if action == 0:
                break
            state = bisect_right(kernel[action - 1, state].tolist(), words[2 + 2 * step])
            calls[action - 1] += 1
            node = graph["lookup"][(tuple(calls), state)]
        result.append(node)
        components.append(component)
    return np.array(result, dtype=np.int64), np.array(components, dtype=np.int64)


def execute(p, output):
    output["fixtures"] = rounding_checks(p)
    learning = json.loads((PRIOR / "LEARNING_PROTOCOL.json").read_bytes())
    env = base.environment(learning, 128, 202612142)
    assert digest(env["context"].tobytes()) == p["context_sha256"]
    quality = np.rint(100 * env["utility"]).astype(int)
    graph = original.graph(4)
    old = json.loads((PRIOR / "CONSTRAINED_RESULTS.json").read_bytes())["attempts"][0]
    robust = json.loads((PRIOR / "ROBUSTNESS_RESULTS.json").read_bytes())["attempts"][0]
    nominal = next(r for r in robust["reachability"] if r["delta"] == 0)
    calibrated = json.loads(gzip.decompress((CALIB / "RESULTS.json.gz").read_bytes()), object_hook=decoded)["attempts"][0]
    assert calibrated["status"] == "complete"
    output.update(contexts=[], selected_lotteries=0, sampled_episodes=0, scalar_replayed_episodes=0,
                  selected_quality_violations=0, refused_lotteries=0, positive_rounding_gaps=0)
    for c, record in enumerate(calibrated["contexts"]):
        assert record["context_index"] == c
        row = {"context_index": c, "selections": []}
        output["contexts"].append(row)
        policies = policy_catalogue(c, record, old, nominal, graph, 4)
        kernel_cdf, kernel_counts = core.cdf_counts(env["kernel"][c], 40)
        assert digest(kernel_counts.astype("<i8").tobytes()) == record["kernel_counts_sha256"]
        observable = core.terminal_observables(graph, env["context"][c], quality, env["emit"], 128, 48)
        candidate_bounds = [next(look["bounds"] for look in candidate["looks"] if look["n"] == p["calibration_look"])
                            for candidate in record["candidates"]]
        for mode_index, mode in enumerate(("expected", "entropic")):
            selection = next(s for s in record["selections"] if s["n"] == p["calibration_look"] and s["mode"] == mode)
            item = {"mode": mode, "source_status": selection["status"]}
            row["selections"].append(item)
            if selection["status"] != "optimal":
                output["refused_lotteries"] += 1
                continue
            compiled = compile_lottery(selection["weights"], candidate_bounds, mode)
            item["compiled"] = compiled
            denominator = compiled["denominator"]
            masses = [0] * len(graph["nodes"])
            for count, candidate in zip(compiled["counts"], record["candidates"]):
                assert int(candidate["population_denominator"]) == denominator**9
                for node, mass in candidate["population_histogram"]:
                    masses[node] += count * int(mass)
            truth = core.statistics(masses, denominator**10, observable, 128)
            item["population"] = truth
            item["population_histogram"] = [[i, str(x)] for i, x in enumerate(masses) if x]
            item["population_denominator"] = str(denominator**10)
            item["quality_violation"] = truth["F"] > F(1, 10)
            output["selected_quality_violations"] += int(item["quality_violation"])
            seed = [p["sample_seed"], c, mode_index]
            terminal, component, draws = sample_lottery(graph, policies, kernel_cdf, compiled["counts"], p["episodes_per_lottery"], seed)
            reference, reference_component = scalar_replay(graph, policies, kernel_cdf, compiled["counts"], draws, 4)
            assert np.array_equal(terminal, reference) and np.array_equal(component, reference_component)
            assert not component.flags.writeable
            histogram = np.bincount(terminal, minlength=len(graph["nodes"]))
            observed = core.statistics(histogram, len(terminal), observable, 128)
            item.update(seed_sequence=seed, sampled_episodes=len(terminal), scalar_replayed_episodes=len(reference),
                        root_component_counts=np.bincount(component, minlength=len(policies)).tolist(),
                        sampled_terminal_histogram=[[i, int(x)] for i, x in enumerate(histogram) if x],
                        sampled_statistics=observed, absolute_sampling_error={k: abs(observed[k] - truth[k]) for k in ("F", "L", "M_hi")},
                        draws_sha256=digest(draws.astype("<i8").tobytes()), terminal_ids_sha256=digest(terminal.astype("<i8").tobytes()),
                        component_ids_sha256=digest(component.astype("<i8").tobytes()), scalar_replay_equal=True)
            output["selected_lotteries"] += 1
            output["sampled_episodes"] += len(terminal)
            output["scalar_replayed_episodes"] += len(reference)
            output["positive_rounding_gaps"] += int(compiled["minimization_objective_gap"] > 0)
    assert len(output["contexts"]) == 128
    assert output["selected_lotteries"] + output["refused_lotteries"] == 256


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-commit", required=True)
    freeze = parser.parse_args().freeze_commit
    if len(freeze) != 40 or any(x not in "0123456789abcdef" for x in freeze):
        raise ValueError("Full published freeze commit required")
    p = json.loads((ROOT / "EXECUTION_PROTOCOL.json").read_bytes())
    repo = Path(subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"], text=True).strip())
    sources = {}
    for name in p["source_files"]:
        path = ROOT / name
        raw = path.read_bytes()
        if raw != subprocess.check_output(["git", "-C", str(repo), "show", freeze + ":" + path.relative_to(repo).as_posix()]):
            raise ValueError("Source differs from published freeze: " + name)
        sources[name] = digest(raw)
    inputs = {name: digest((ROOT / name).read_bytes()) for name in p["inputs"]}
    if inputs != p["inputs"]:
        raise ValueError("Calibration/model inputs changed")
    index_path = ROOT / "EXECUTION_ATTEMPTS.json"
    attempts = json.loads(index_path.read_text())["attempts"] if index_path.exists() else []
    if any(a["status"] == "running" for a in attempts):
        raise ValueError("Recover the original running attempt first")
    attempt = {"number": len(attempts) + 1, "status": "running", "freeze_commit": freeze,
               "started_utc": datetime.now(timezone.utc).isoformat(), "source_sha256": sources, "input_sha256": inputs,
               "runtime": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()},
               "model_training_updates": 0, "real_media_generation": False, "actual_hia_calls_in_python_sampler": 0}
    attempts.append(attempt)
    def save_index():
        raw = (json.dumps({"schema": "hepta.ndu.portfolio-execution.attempts.v1", "attempts": attempts}, indent=2) + "\n").encode()
        temporary = index_path.with_suffix(".tmp")
        temporary.write_bytes(raw)
        temporary.replace(index_path)
    save_index()
    output = {"schema": "hepta.ndu.portfolio-execution.result.v1"}
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        execute(p, output)
        assert inputs == {name: digest((ROOT / name).read_bytes()) for name in p["inputs"]}
        assert sources == {name: digest((ROOT / name).read_bytes()) for name in p["source_files"]}
        attempt["status"] = "complete"
    except Exception:
        attempt["status"], output["error"] = "failed", traceback.format_exc()
    attempt.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu,
                   peak_process_rss_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   peak_process_rss_unit="bytes" if sys.platform == "darwin" else "KiB")
    output["attempt"] = dict(attempt)
    raw = (json.dumps(output, ensure_ascii=False, separators=(",", ":"), default=encoded, allow_nan=False) + "\n").encode()
    compressed = gzip.compress(raw, mtime=0)
    filename = f"execution_attempt_{attempt['number']:03d}.json.gz"
    with (ROOT / filename).open("xb") as stream:
        stream.write(compressed)
    attempt.update(artifact=filename, raw_bytes=len(raw), raw_sha256=digest(raw),
                   artifact_bytes=len(compressed), artifact_sha256=digest(compressed),
                   selected_lotteries=output.get("selected_lotteries", 0), sampled_episodes=output.get("sampled_episodes", 0),
                   scalar_replayed_episodes=output.get("scalar_replayed_episodes", 0))
    save_index()
    print(json.dumps(attempt, ensure_ascii=False))
    if attempt["status"] != "complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
