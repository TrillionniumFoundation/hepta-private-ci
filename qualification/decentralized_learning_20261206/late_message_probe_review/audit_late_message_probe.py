"""Stored-only causal probe audit; no model import, forward, head fit or BP."""
import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path
import time

import numpy as np

SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
SOURCE_COMMIT = "c3d7b50e646930d73610a40d5e8fc64e7b0cd4c1"
SOURCE_HASHES = {"probe.py": "13e1a23a64e3842662052ef71da8229d1ff9e60b3167b6b621335df3243bc922",
                 "PROTOCOL.md": "7fcf2e05a357557e2dcd43dde156db7a4c79d23fe658dbd4cb39ced822be3f78"}
CHECKS = []


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def js(path):
    return json.loads(Path(path).read_text())


def arrays(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def check(label, condition, **detail):
    CHECKS.append({"check": label, "passed": bool(condition), **detail})


def bitwise(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def variation(a):
    return float(np.max(abs(a-a[:1])))


def main():
    parser = argparse.ArgumentParser()
    for name in ("attempt", "sources", "parent-fit", "outer", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    report, outer = js(args.attempt/"OBSERVATIONS.json"), js(args.outer)
    check("complete probe", report["complete"] is True)
    check("published source commit", report["source_commit"] == SOURCE_COMMIT and outer["published_source_commit"] == SOURCE_COMMIT)
    check("source identities", report["source_files"] == SOURCE_HASHES)
    for name, expected in SOURCE_HASHES.items():
        check("actual source "+name, sha(args.sources/name) == expected)
    check("parent fit commit", report["parent_fit_commit"] == "5b6aec2971b1a75e3132296e32867f23453e79c4")
    check("parent candidate seal", sha(args.parent_fit/"CANDIDATES.json") == "69a6526c0616442a11f01ecf8e311919a1c9fc56c58922b65c9a59b2c1a6c0ed")
    seal = js(args.parent_fit/"CANDIDATES.json")
    inputs = arrays(args.attempt/"INPUTS.npz")
    a = np.r_[-np.arange(1, 9)/8, np.arange(1, 9)/8]
    x = np.zeros((16, 40, 5))
    x[:, 35:39, 0], x[:, 35:39, 1] = a[:, None], 1.
    x[:, 16:20, 2], x[:, 16:20, 3] = .25, 1.
    x[:, 30:, 4] = -1.
    check("exact fixed A levels", bitwise(inputs["source_a"], a))
    check("exact fixed input schedule", bitwise(inputs["x"], x))
    mean, variance = float(a.mean()), float(np.mean((a-a.mean())**2))
    check("zero empirical A mean", mean == 0.)
    check("exact empirical variance 51/128", variance == 51/128)
    periodic_packets, event_packets, event_times = np.zeros(16, np.int64), np.zeros(16, np.int64), []
    for t in range(40):
        if t % 8 == 0:
            periodic_packets += 2
            event_packets += 2
        elif t > 0:
            for sender, marker in ((0, 1), (1, 3)):
                prior = x[:, t-1, marker] != 0
                older = np.zeros(16, bool) if t == 1 else x[:, t-2, marker] != 0
                event = prior & ~older
                if event.any():
                    event_times.append({"step": t, "sender": sender, "episodes": int(event.sum())})
                event_packets += event
    check("two declared event refreshes", event_times == [{"step": 17, "sender": 1, "episodes": 16}, {"step": 36, "sender": 0, "episodes": 16}])
    check("periodic payload120", np.all(periodic_packets*12 == 120))
    check("event payload144", np.all(event_packets*12 == 144))
    check("all12 predeclared cases", [(r["seed"], r["family"]) for r in report["rows"]] == list(itertools.product(SEEDS, ("frozen", "predeclared_program"))))
    input_mask = np.zeros((8, 5));input_mask[0, :2] = 1;input_mask[1, 2:4] = 1;input_mask[7, 4] = 1
    graph = np.eye(8);graph[7, :2] = 1;recurrent_mask = np.repeat(graph, 3, axis=1)
    records = []
    for row in report["rows"]:
        seed, family = row["seed"], row["family"]
        suffix = "frozen" if family == "frozen" else "program16_11"
        parent_name = f"{seed}_{suffix}.npz"
        check(parent_name+" original parameter identity", sha(args.parent_fit/parent_name) == seal[parent_name] == row["parent_sha256"])
        parent = arrays(args.parent_fit/parent_name)
        check(parent_name+" local input ownership", parent["param_input"].shape == (8, 5) and np.all(parent["param_input"]*(1-input_mask) == 0))
        check(parent_name+" only two cross edges", parent["param_recurrent"].shape == (8, 24) and np.all(parent["param_recurrent"]*(1-recurrent_mask) == 0))
        if family == "predeclared_program":
            check(parent_name+" fixed program index11 semantics", bitwise(parent["theta"], np.array([8., 4., 12.])))
        name = f"{seed}_{family}.npz"
        z = arrays(args.attempt/name)
        for field in ("periodic_state32", "duplicate_periodic_state32", "dense_state32", "event_state32"):
            state = z[field]
            check(name+" "+field+" shape/type/finite", state.shape == (16, 8, 28) and state.dtype == np.float32 and np.all(np.isfinite(state)))
            check(name+" "+field+" final probability gates", float(state.min()) >= -1e-7 and float(np.max(abs(state.sum(-1)-np.float32(1)))) <= 1e-4)
        for field in ("dense_features32", "event_features32"):
            check(name+" "+field+" shape/type/finite", z[field].shape == (16, 3) and z[field].dtype == np.float32 and np.all(np.isfinite(z[field])))
        match = bitwise(z["periodic_state32"], z["duplicate_periodic_state32"])
        invisible = bitwise(z["periodic_state32"][:, 7], np.repeat(z["periodic_state32"][:1, 7], 16, axis=0))
        check(name+" strict canonical/custom equality", match and row["canonical_periodic_bitwise_match"])
        check(name+" strict sink A invisibility", invisible and row["late_a_invisible_to_sink"])
        computed = {"source_a_state_variation": variation(z["periodic_state32"][:, 0]),
            "dense_sink_state_variation": variation(z["dense_state32"][:, 7]),
            "dense_sink_feature_variation": variation(z["dense_features32"]),
            "event_sink_state_variation": variation(z["event_state32"][:, 7]),
            "event_sink_feature_variation": variation(z["event_features32"])}
        for metric, value in computed.items():
            check(name+" exact "+metric, value == row[metric])
        check(name+" source itself responds", computed["source_a_state_variation"] > 0)
        check(name+" periodic packet account", np.array_equal(row["periodic_payload_bytes_each"], periodic_packets*12))
        check(name+" event packet account", np.array_equal(row["event_payload_bytes_each"], event_packets*12))
        for field, label, mass_key in (("periodic_state32", "canonical_periodic", "mass_error"),
                ("dense_state32", "canonical_dense", "mass_error"),
                ("duplicate_periodic_state32", "duplicate_periodic", "maximum_mass_error"),
                ("event_state32", "event_schedule", "maximum_mass_error")):
            state, invariant = z[field], row["state_invariants"][label]
            final_mass = float(np.max(abs(state.sum(-1)-np.float32(1))))
            check(name+" reported invariant "+label, np.isfinite(invariant[mass_key]) and final_mass <= invariant[mass_key] <= 1e-4 and -1e-7 <= invariant["minimum_state"] <= float(state.min()))
        records.append({"seed": seed, "family": family, "artifact": name, "sha256": sha(args.attempt/name),
            "canonical_duplicate_byte_equal": match, "periodic_sink_byte_identical": invisible, **computed,
            "periodic_payload_bytes": 120, "event_payload_bytes": 144})
    check("declared48 total forward batches", report["canonical_forward32_calls"] == 24 and report["custom_schedule_forward32_calls"] == 24 and report["episodes_each_forward"] == 16)
    check("zero fitting/BP", report["head_fits"] == report["backward"] == 0)
    check("outer successful and inclusive", outer["exit_code"] == 0 and outer["wall_seconds_including_imports"] >= report["wall_seconds"] >= 0)
    result = {"status": "pass" if all(r["passed"] for r in CHECKS) else "mismatch",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Stored-only numerical review; no model imports/forwards, head fitting, BP, parameter edits or case selection.",
        "source_commit": SOURCE_COMMIT, "source_files": SOURCE_HASHES,
        "audit_script_sha256": sha(__file__), "observations_sha256": sha(args.attempt/"OBSERVATIONS.json"),
        "inputs_sha256": sha(args.attempt/"INPUTS.npz"), "outer_sha256": sha(args.outer),
        "counts": {"checks": len(CHECKS), "failures": sum(not r["passed"] for r in CHECKS), "cases": len(records),
            "event_state_sensitive_cases": sum(r["event_sink_state_variation"] > 0 for r in records),
            "event_feature_sensitive_cases": sum(r["event_sink_feature_variation"] > 0 for r in records),
            "refits": 0, "model_forwards": 0},
        "min_event_state_max_abs_variation": min(r["event_sink_state_variation"] for r in records),
        "min_event_feature_max_abs_variation": min(r["event_sink_feature_variation"] for r in records),
        "max_event_state_max_abs_variation": max(r["event_sink_state_variation"] for r in records),
        "max_event_feature_max_abs_variation": max(r["event_sink_feature_variation"] for r in records),
        "empirical_a_mean": mean, "empirical_a_variance": variance,
        "fixed_sink_only_estimator_mse_lower_bound": {"numerator": 51, "denominator": 128, "value": variance,
            "conditions": "Fixed shared estimator; all sink observations identical and no sample-ID, side-channel, or per-example weight encoding of A."},
        "event_refreshes": event_times, "records": records, "outer_execution": outer,
        "limitations": ["Nonzero feature sensitivity is not an accuracy, trainability or noise-margin guarantee.",
            "Recorded per-step maxima are not physically re-executed; final states and their containment within those maxima are checked.",
            "Feature variation is recomputed from stored feature arrays; the physical state-to-feature projection is not re-executed.",
            "The uniform[-1,1] theoretical1/3 bound is distinct from this finite16-point51/128 bound."],
        "checks": CHECKS, "failures": [r for r in CHECKS if not r["passed"]],
        "audit_wall_seconds": time.perf_counter()-wall, "audit_cpu_seconds": time.process_time()-cpu}
    (args.output/"LATE_MESSAGE_AUDIT.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: result[k] for k in ("status", "counts", "min_event_state_max_abs_variation", "min_event_feature_max_abs_variation", "max_event_state_max_abs_variation", "max_event_feature_max_abs_variation", "empirical_a_variance")}))
    print(json.dumps(result["failures"][:10], indent=2))
    return int(result["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
