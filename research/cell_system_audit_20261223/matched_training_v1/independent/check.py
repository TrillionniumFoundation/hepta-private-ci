#!/usr/bin/env python3
"""Verify one matched-training run without executing either observer or policy."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import time

import numpy as np

Q, H, COST, SCALE = 1 << 24, 512, 167772, 2048
SEEDS = (2026122303, 2026122304)
FAMILIES = ("hold_suffix_iid", "hold_suffix_shared", "mixed_iid", "mixed_shared",
            "noise_shift_iid", "noise_shift_shared")
CORES = ("uniform", "gaussian")
POLICIES = ("MAP", "HOLD-margin-0.100", "myopic-own-state-risk")
ARMS = tuple(c + "/" + p for c in CORES for p in POLICIES)
STREAMS = tuple((seed, family) for seed in SEEDS for family in FAMILIES)
T_SHA = "a58c068e66cf84090d76a5d93feeb98ce97db4aa3bb7fd690bf37f7ea4430efe"
PREFIX = "cell_system_audit_20261223/matched_training_v1/"
SOURCES = {PREFIX + n for n in ("estimate.py", "observer.py", "prepare.py", "qualify.py", "run_pair.py", "PROTOCOL.json")}
SOURCES.add("cell_system_audit_20261223/bounded_uniform_v1/bounded_filter.py")
SOURCES.update("cell_system_audit_20261222/state_risk_v1/" + n for n in (
    "belief_kernel.py", "original/observations.py", "v2/data.py",
    "uniform_filter_v1/quantized_filter.py", "uniform_mixture_v1/mixture_filter.py"))
TRACE_KEYS = {"observation_q24", "payload_code", "event", "actions", "values", "flags",
              "calls", "completed", "outlier", "arms", "stream_seeds", "stream_families"}


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key: " + key)
        out[key] = value
    return out


def read_json(path):
    def invalid(token):
        raise ValueError("nonfinite JSON: " + token)
    return json.loads(path.read_bytes(), object_pairs_hook=unique_object, parse_constant=invalid)


class Checker:
    def __init__(self):
        self.checks = 0
        self.maximum_metric_error = 0.

    def require(self, condition, label):
        self.checks += 1
        if not bool(condition):
            raise ValueError(label)

    def same(self, actual, expected, label):
        self.require(actual == expected, label + ": " + repr(actual) + " != " + repr(expected))

    def metric(self, actual, expected, label):
        self.require(type(actual) in (int, float) and math.isfinite(actual), label + " finite")
        delta = abs(float(actual) - float(expected))
        self.maximum_metric_error = max(self.maximum_metric_error, delta)
        self.require(delta <= 5e-13 + 5e-13 * abs(float(expected)), label + " arithmetic")


def check_fit(check, folder, train, source_root):
    fit, params = read_json(folder / "FIT.json"), read_json(folder / "PARAMETERS.json")
    for name, expected in {"status": "PASS", "shared_fit_attempts": 1, "completed_shared_fits": 1,
                           "scientific_E_runs": 0, "development_runs": 0}.items():
        check.same(fit[name], expected, "fit " + name)
    check.same(fit["training"], identity(train), "training identity")
    check.same(fit["training"], {"bytes": 23126, "sha256": T_SHA}, "original T")
    check.same(fit["parameters"], identity(folder / "PARAMETERS.json"), "parameter bytes")
    check.same(set(fit["sources"]), SOURCES, "source set")
    for name, expected in fit["sources"].items():
        path = PurePosixPath(name)
        check.require(not path.is_absolute() and ".." not in path.parts, "relative source path")
        check.same(identity(source_root / name), expected, "source " + name)
    with np.load(train, allow_pickle=False) as data:
        check.same(set(data.files), {"obs_q24", "label"}, "T fields")
        words, labels = data["obs_q24"], data["label"]
    check.require(words.shape == (1536, 4) and words.dtype.kind in "iu", "T shape")
    check.require(labels.shape == (1536,) and labels.dtype.kind in "iu", "T labels")
    check.require(np.all((labels >= 0) & (labels <= 2)), "T label domain")
    check.require(np.all((words >= -(1 << 31)) & (words < (1 << 31))), "T word domain")
    means, residuals, counts = [], [], []
    for event in range(3):
        rows = [[F(int(w), Q) for w in row] for row in words[labels == event]]
        counts.append(len(rows))
        mean = [sum((row[j] for row in rows), F(0)) / len(rows) for j in range(4)]
        means.append(mean)
        residuals.extend([[row[j] - mean[j] for j in range(4)] for row in rows])
    check.same(counts, [512, 512, 512], "balanced sample counts")
    covariance = [[sum((r[j] * r[k] for r in residuals), F(0)) / 1533 for k in range(4)] for j in range(4)]
    u = (F(1, 2), F(1, 2), F(-1, 2), F(-1, 2))
    along = sum((u[j] * covariance[j][k] * u[k] for j in range(4) for k in range(4)), F(0))
    sensor = (sum(covariance[i][i] for i in range(4)) - along) / 3
    nuisance = (along - sensor) / 4
    check.require(sensor > 0 and nuisance > 0, "positive fit widths")
    check.same(params["means_exact"], [[str(x) for x in row] for row in means], "exact means")
    check.same(params["covariance_exact"], [[str(x) for x in row] for row in covariance], "exact covariance")
    check.same(params["sensor_variance_exact"], str(sensor), "sensor variance")
    check.same(params["nuisance_variance_exact"], str(nuisance), "nuisance variance")
    for name, variance in (("sensor_half_width_hex", sensor), ("nuisance_half_width_hex", nuisance)):
        check.same(params[name], math.sqrt(float(3 * variance)).hex(), name)
    for name, expected in {
        "examples": 1536, "class_counts": counts, "pooled_degrees_of_freedom": 1533,
        "quantum": Q, "eta_declared": "1/1537", "direction_declared": [1, 1, -1, -1],
        "mixed_event_prior_declared": ["1/3"] * 3, "hypothesis_prior_declared": ["1/4"] * 4,
        "word_bits_declared": 32, "gaussian_nuisance_nodes_declared": 16,
        "time_hypotheses_declared": [[n, t] for n in ("iid", "shared") for t in ("mixed", "hold_suffix")],
    }.items():
        check.same(params[name], expected, "parameter " + name)
    return fit, params


def check_trace(check, trace_path):
    with np.load(trace_path, allow_pickle=False) as archive:
        check.same(set(archive.files), TRACE_KEYS, "trace fields")
        trace = {key: archive[key].copy() for key in TRACE_KEYS}
    fields = {
        "observation_q24": ((12, H, 4), -(1 << 31), (1 << 31) - 1),
        "payload_code": ((12, H), -SCALE, SCALE), "event": ((12, H), 0, 2),
        "actions": ((12, H, 6), 0, 2), "calls": ((12, H, 6), 2, 5),
        "values": ((12, H, 6, 2), -SCALE, SCALE),
    }
    for name, (shape, lower, upper) in fields.items():
        value = trace[name]
        check.require(value.shape == shape and value.dtype.kind in "iu", name + " shape/type")
        check.require(np.all((value >= lower) & (value <= upper)), name + " domain")
    for name, shape in (("flags", (12, H, 6, 2)), ("completed", (12, H, 6))):
        check.require(trace[name].shape == shape and trace[name].dtype == np.bool_, name + " shape/type")
    check.require(trace["completed"].all(), "all actions completed")
    check.same(trace["arms"].tolist(), list(ARMS), "arm order")
    check.same(trace["stream_seeds"].tolist(), [s for s, _ in STREAMS], "seed order")
    check.same(trace["stream_families"].tolist(), [f for _, f in STREAMS], "family order")
    outlier = trace["outlier"]
    check.require(outlier.shape == (12, H, 2) and outlier.dtype.kind == "f", "outlier shape/type")
    check.require(np.isfinite(outlier).all() and np.all((outlier >= 0) & (outlier <= 1 + 3e-12)), "outlier range")
    return trace


def replay(check, trace, report):
    check.same(len(report["per_stream_policy"]), 72, "score count")
    rows = []
    for stream, (seed, family) in enumerate(STREAMS):
        actual, flags = [[0, 0] for _ in ARMS], [[False, False] for _ in ARMS]
        ideal, valid = [0, 0], [False, False]
        squared, invalid, wrong, calls = [0] * 6, [0] * 6, [0] * 6, [0] * 6
        for t in range(H):
            event, payload = int(trace["event"][stream, t]), int(trace["payload_code"][stream, t])
            if event == 1:
                if not valid[0]:
                    ideal[0] = payload
                ideal[1], valid = payload, [True, True]
            elif event == 2:
                ideal, valid = [0, 0], [False, False]
            for arm in range(6):
                action = int(trace["actions"][stream, t, arm])
                count = 2
                if action == 1:
                    count = 4 + int(not flags[arm][0])
                    if not flags[arm][0]:
                        actual[arm][0] = payload
                    actual[arm][1], flags[arm] = payload, [True, True]
                elif action == 2:
                    count, actual[arm], flags[arm] = 4, [0, 0], [False, False]
                label = f"stream={stream}, step={t}, arm={arm}"
                check.same(trace["values"][stream, t, arm].tolist(), actual[arm], "values " + label)
                check.same(trace["flags"][stream, t, arm].tolist(), flags[arm], "flags " + label)
                check.same(int(trace["calls"][stream, t, arm]), count, "calls " + label)
                squared[arm] += sum((actual[arm][j] - ideal[j]) ** 2 for j in range(2))
                invalid[arm] += sum(flags[arm][j] != valid[j] for j in range(2))
                wrong[arm] += action != event
                calls[arm] += count
        for arm in range(6):
            memory = F(squared[arm], SCALE ** 2 * H * 10) + F(invalid[arm], H * 10)
            metrics = {"memory_error": memory, "objective": memory + F(COST * calls[arm], Q * 5 * H),
                       "event_error_rate_secondary": F(wrong[arm], H), "projected_mem_calls_total": F(calls[arm]),
                       "projected_mem_calls_per_step": F(calls[arm], H)}
            expected = dict(stream=stream, seed=seed, family=family, core=CORES[arm // 3], policy=POLICIES[arm % 3])
            observed = report["per_stream_policy"][stream * 6 + arm]
            for name, value in expected.items():
                check.same(observed[name], value, "score identity " + name)
            for name, value in metrics.items():
                check.metric(observed[name], value, "score " + name)
            rows.append(dict(**expected, arm=ARMS[arm], exact={k: str(v) for k, v in metrics.items()},
                             metrics={k: float(v) for k, v in metrics.items()}))
    return rows


def profiles_and_summary(check, report, trace, rows):
    check.same(len(report["observer_profiles"]), 24, "profile count")
    summaries = []
    for core_index, core in enumerate(CORES):
        profiles = report["observer_profiles"][core_index::2]
        for stream, profile in enumerate(profiles):
            for name, expected in {"stream": stream, "seed": STREAMS[stream][0], "family": STREAMS[stream][1],
                                   "core": core, "observer_updates": H, "completed_policy_steps": H,
                                   "state_array_bytes": 4 * (16 * 7 + 1) * 8,
                                   "three_policy_state_array_bytes": 54}.items():
                check.same(profile[name], expected, "profile " + name)
            for name in ("observer_cpu_seconds", "cpu_seconds", "wall_seconds", "maximum_invariant_violation"):
                check.require(type(profile[name]) in (int, float) and math.isfinite(profile[name]) and profile[name] >= 0,
                              "profile finite nonnegative " + name)
            check.require(profile["maximum_invariant_violation"] < 3e-12, "reported moment invariant")
        for policy in POLICIES:
            chosen = [r for r in rows if r["core"] == core and r["policy"] == policy]
            summaries.append({"core": core, "policy": policy,
                              "means": {key: float(sum((F(r["exact"][key]) for r in chosen), F(0)) / 12)
                                        for key in chosen[0]["exact"]},
                              "observer_cpu_seconds": sum(p["observer_cpu_seconds"] for p in profiles),
                              "state_array_bytes": profiles[0]["state_array_bytes"],
                              "outlier_mean": float(trace["outlier"][:, :, core_index].mean()),
                              "outlier_fraction_above_half": float(np.mean(trace["outlier"][:, :, core_index] > .5))})
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    check, started = Checker(), time.perf_counter()
    record = {"status": "RUNNING", "schema": "hepta.matched-independent-check.v1", "observer_executions": 0,
              "new_development_runs": 0, "scientific_E_runs": 0, "native_calls": 0,
              "scope": "original-T arithmetic, artifact identity, literal state/cost replay; no posterior or real-world superiority proof"}
    try:
        fit, params = check_fit(check, args.fit, args.train, args.source_root)
        report = read_json(args.development / "RESULT.json")
        for name, expected in {"status": "PASS", "schema": "hepta.matched-training.development.v1", "scientific_E_runs": 0,
                               "native_calls": 0, "new_training_runs": 0, "completed_streams": 12, "horizon": H,
                               "Q": Q, "COST_Q24": COST, "hypothesis_count": 4, "bins": 16, "arms": list(ARMS)}.items():
            check.same(report[name], expected, "result " + name)
        check.same(report["sources"], fit["sources"], "fit and run same sources")
        check.same(report["parameter_identity"], fit["parameters"], "fit and run same parameters")
        check.same(report["trace"], identity(args.development / "TRACE.npz"), "trace identity")
        for source, copy in ((args.fit / "PARAMETERS.json", "PARAMETERS_AT_START.json"),
                             (args.fit / "FIT.json", "FIT_AT_START.json"),
                             (args.source_root / (PREFIX + "PROTOCOL.json"), "PROTOCOL_AT_START.json")):
            check.same(identity(source), identity(args.development / copy), "sidecar " + copy)
        protocol = read_json(args.development / "PROTOCOL_AT_START.json")
        for name, expected in {"development_seeds": list(SEEDS), "families": list(FAMILIES), "horizon": H,
                               "bins": 16, "gaussian_nuisance_nodes": 16, "policies": list(POLICIES),
                               "episodes_per_seed_family": 1, "scientific_E_runs": 0, "native_calls": 0}.items():
            check.same(protocol[name], expected, "protocol " + name)
        trace = check_trace(check, args.development / "TRACE.npz")
        rows = replay(check, trace, report)
        summaries = profiles_and_summary(check, report, trace, rows)
        (args.output / "RECOMPUTED.json").write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")
        (args.output / "SUMMARY.json").write_text(json.dumps(summaries, indent=2, allow_nan=False) + "\n")
        record.update(status="PASS", state_transitions_replayed=12 * H * 6, truth_transitions_replayed=12 * H,
                      values_compared=12 * H * 6 * 2, flags_compared=12 * H * 6 * 2, calls_compared=12 * H * 6,
                      score_rows_recomputed=72, shared_fit_exact_statistics_verified=True,
                      maximum_metric_absolute_error=check.maximum_metric_error,
                      inputs={"fit": identity(args.fit / "FIT.json"), "development": identity(args.development / "RESULT.json"),
                              "trace": identity(args.development / "TRACE.npz"), "checker": identity(Path(__file__))})
    except BaseException as error:
        record.update(status="FAIL", error=repr(error))
        raise
    finally:
        record.update(checks=check.checks, elapsed_seconds=time.perf_counter() - started)
        (args.output / "CHECK.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
        print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
