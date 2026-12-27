"""Independent trace/score replay; imports no compared observer or generator."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time
import traceback

import numpy as np

FAMILIES = ("hold_suffix_iid", "hold_suffix_shared", "mixed_iid", "mixed_shared", "noise_shift_iid", "noise_shift_shared")
MODELS = (("uniform", "nominal"), ("gaussian", "nominal"), ("uniform", "scale-mixture"), ("gaussian", "scale-mixture"))
POLICIES = ("MAP", "HOLD-margin-0.100", "myopic-own-state-risk")


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def check(args, report):
    def require(condition, label):
        report["checks"] += 1
        if not condition:
            raise ValueError(label)
    result = json.loads((args.development / "RESULT.json").read_text())
    protocol = json.loads((args.development / "PROTOCOL_AT_START.json").read_text())
    require(result["status"] == "PASS" and result["schema"] == "hepta.scale-mixture.development.v1", "terminal science result")
    require(identity(args.development / "TRACE.npz") == result["trace"], "trace byte identity")
    require(identity(args.development / "FIT_AT_START.json")["sha256"] == "8b26706121c100be756d53e45078b12334e5c543653ca551326cd90d18a366d9", "original fit identity")
    require(identity(args.development / "PARAMETERS_AT_START.json")["sha256"] == "4cc5be460b92bc2be63ca7c36c01ac3c0a83ff77e9b6e6ff8cee68bbb9ffc533", "original parameters identity")
    for name, expected in result["sources"].items():
        require(identity(args.source_root / name) == expected, "source identity: " + name)
    require(protocol["development_seeds"] == [2026122305, 2026122306] and protocol["scales"] == ["1", "2", "4"]
            and protocol["prior"] == ["1/3"] * 3, "new frozen development protocol")
    require(result["new_training_runs"] == result["scientific_E_runs"] == result["native_calls"] == 0, "scope accounting")
    with np.load(args.development / "TRACE.npz", allow_pickle=False) as loaded:
        trace = {name: loaded[name] for name in loaded.files}
    arms = [c + "/" + m + "/" + p for c, m in MODELS for p in POLICIES]
    require(trace["arms"].tolist() == arms == result["arms"], "arm identities")
    require(trace["stream_seeds"].tolist() == [s for s in (2026122305, 2026122306) for _ in FAMILIES], "stream seeds")
    require(trace["stream_families"].tolist() == list(FAMILIES) * 2, "stream families")
    for name in ("actions", "calls", "completed"):
        require(trace[name].shape == (12, 512, 12), "shape " + name)
    for name in ("values", "flags"):
        require(trace[name].shape == (12, 512, 12, 2), "shape " + name)
    require(trace["event"].shape == trace["payload_code"].shape == (12, 512), "truth and payload shapes")
    require(trace["observation_q24"].shape == (12, 512, 4), "observation shape")
    require(trace["completed"].dtype == trace["flags"].dtype == np.bool_ and trace["completed"].all(), "complete boolean trace")
    require(np.isin(trace["event"], (0, 1, 2)).all() and np.isin(trace["actions"], (0, 1, 2)).all(), "event and action domains")
    require(np.abs(trace["payload_code"]).max() <= 2048, "visible payload bound")
    require(trace["outlier"].shape == trace["log_evidence"].shape == (12, 512, 4)
            and np.isfinite(trace["outlier"]).all() and np.isfinite(trace["log_evidence"]).all()
            and (trace["outlier"] >= 0).all() and (trace["outlier"] <= 1 + 3e-12).all(), "predictive diagnostics")
    scales = trace["scale_probability"]
    require(scales.shape == (12, 512, 4, 3) and np.isfinite(scales).all() and (scales >= 0).all()
            and np.max(np.abs(scales.sum(axis=-1) - 1)) < 3e-12, "scale posterior simplex")
    require((scales[:, :, :2] == np.asarray([1., 0., 0.])).all(), "nominal scale diagnostic")
    rows, maximum_error = [], 0.
    require(len(result["per_stream_policy"]) == 144, "all score rows")
    for stream in range(12):
        actual, active = [[0, 0] for _ in arms], [[False, False] for _ in arms]
        ideal, valid, numeric, flags_bad, calls_sum, events_bad = [0, 0], [False, False], [0]*12, [0]*12, [0]*12, [0]*12
        for t in range(512):
            event, code = int(trace["event"][stream, t]), int(trace["payload_code"][stream, t])
            if event == 1:
                if not valid[0]: ideal[0] = code
                ideal[1], valid = code, [True, True]
            elif event == 2:
                ideal, valid = [0, 0], [False, False]
            for arm in range(12):
                action = int(trace["actions"][stream, t, arm])
                cost = 2 if action == 0 else 4
                if action == 1:
                    if not active[arm][0]: actual[arm][0], cost = code, 5
                    actual[arm][1], active[arm] = code, [True, True]
                elif action == 2:
                    actual[arm], active[arm] = [0, 0], [False, False]
                require(trace["values"][stream, t, arm].tolist() == actual[arm], "literal memory values")
                require(trace["flags"][stream, t, arm].tolist() == active[arm], "literal memory validity")
                require(int(trace["calls"][stream, t, arm]) == cost, "literal memory cost")
                calls_sum[arm] += cost
                events_bad[arm] += action != event
                numeric[arm] += sum((actual[arm][j] - ideal[j])**2 for j in range(2))
                flags_bad[arm] += sum(active[arm][j] != valid[j] for j in range(2))
        for arm, (n, f, calls) in enumerate(zip(numeric, flags_bad, calls_sum)):
            memory = F(n, 2048**2 * 512 * 10) + F(f, 512 * 10)
            objective = memory + F(167772 * calls, 2**24 * 5 * 512)
            expected = dict(memory_error=float(memory), objective=float(objective),
                            projected_mem_calls_total=calls, projected_mem_calls_per_step=calls/512,
                            event_error_rate_secondary=events_bad[arm]/512)
            row = result["per_stream_policy"][12*stream+arm]
            require((row["stream"], row["seed"], row["family"], row["core"], row["model"], row["policy"])
                    == (stream, int(trace["stream_seeds"][stream]), str(trace["stream_families"][stream]),
                        *MODELS[arm//3], POLICIES[arm%3]), "score row identity")
            for key, value in expected.items():
                maximum_error = max(maximum_error, abs(value-row[key]))
                require(value == row[key], "exact recomputed score " + key)
            rows.append(dict(stream=stream, arm=arms[arm], memory_exact=str(memory), objective_exact=str(objective), **expected))
    require(len(result["observer_profiles"]) == 48, "all observer profiles")
    for i, profile in enumerate(result["observer_profiles"]):
        expected_bytes = 3616 if i % 4 < 2 else 10872
        require(profile["state_array_bytes"] == expected_bytes and profile["observer_updates"] == profile["completed_policy_steps"] == 512
                and math.isfinite(profile["observer_cpu_seconds"]) and profile["observer_cpu_seconds"] >= 0
                and profile["maximum_invariant_violation"] < 3e-12, "observer resource/invariant profile")
    prefix_bound = []
    for core, nominal, mixture in (("uniform", 0, 2), ("gaussian", 1, 3)):
        excess = np.cumsum(trace["log_evidence"][:, :, nominal] - trace["log_evidence"][:, :, mixture], axis=1)
        require(float(excess.max()) <= math.log(3) + 1e-9, "nominal component predictive mixture bound")
        prefix_bound.append(dict(core=core, maximum_prefix_log_loss_excess=float(excess.max()), bound=math.log(3)))
    summary = []
    for arm, name in enumerate(arms):
        selected = [rows[12*s+arm] for s in range(12)]
        profiles = [result["observer_profiles"][4*s+arm//3] for s in range(12)]
        summary.append({"arm": name, "memory_error": sum(x["memory_error"] for x in selected)/12,
                        "objective": sum(x["objective"] for x in selected)/12,
                        "projected_mem_calls_per_step": sum(x["projected_mem_calls_per_step"] for x in selected)/12,
                        "observer_cpu_seconds": sum(x["observer_cpu_seconds"] for x in profiles),
                        "state_array_bytes": profiles[0]["state_array_bytes"],
                        "outlier_fraction_above_half": float(np.mean(trace["outlier"][:, :, arm//3] > .5))})
    (args.output/"RECOMPUTED.json").write_text(json.dumps(rows, indent=2)+"\n")
    (args.output/"SUMMARY.json").write_text(json.dumps(summary, indent=2)+"\n")
    report.update(status="PASS", state_transitions_replayed=73728, truth_transitions_replayed=6144,
                  values_compared=147456, flags_compared=147456, calls_compared=73728,
                  score_rows_recomputed=144, maximum_metric_absolute_error=maximum_error,
                  predictive_prefix_bound=prefix_bound, trace=identity(args.development/"TRACE.npz"),
                  checker=identity(Path(__file__)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    report = dict(status="RUNNING", schema="hepta.scale-mixture.independent.v1", checks=0,
                  observer_executions=0, new_development_runs=0, scientific_E_runs=0, native_calls=0)
    try:
        check(args, report)
    except BaseException:
        report.update(status="FAIL", error=traceback.format_exc())
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-start
        (args.output/"CHECK.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    main()
