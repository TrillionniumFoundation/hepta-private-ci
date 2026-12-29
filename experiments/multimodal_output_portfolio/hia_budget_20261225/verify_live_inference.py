"""Actual HIA calls inside unchanged target-free QVI lazy inference."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

from live_budget import HiaGatedMomentCritic, RetainedHiaBudget


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify(args, protocol, inference, native):
    from visible_state import Decision
    rows = []
    for run, identities in protocol["runs"].items():
        training = args.cloud_results/run/"extracted/results/training"
        if (sha(training/"checkpoint.npz") != identities["checkpoint_sha256"]
                or sha(training/"validation.npz") != identities["validation_sha256"]):
            raise ValueError("unfrozen model/observation archive")
        parameters, mean = inference.load_model(training/"checkpoint.npz", identities["arm"])
        with np.load(training/"validation.npz", allow_pickle=False) as archive:
            observed = archive["observed"].copy()
        if len(observed) != 256:
            raise ValueError("wrong declared visible batch")
        for name, digest in identities["policies"].items():
            policy = args.policies/run/name
            if sha(policy) != digest:
                raise ValueError("unfrozen policy")
            critics, _ = inference.load_policy(policy, training/"checkpoint.npz")
            gates = [HiaGatedMomentCritic(c, stage, native, Decision)
                     for stage, c in enumerate(critics)]
            reference = inference.infer_dynamic(parameters, mean, observed, critics)
            calls_start = len(native.records)
            actual = inference.infer_dynamic(parameters, mean, observed, gates)
            keys = ("outputs", "exit_depth", "charged_work", "controller_calls")
            equal = {k: bool(np.array_equal(reference[k], actual[k])) for k in keys}
            equal["qvi_tick_examples"] = reference["qvi_tick_examples"] == actual["qvi_tick_examples"]
            if not all(equal.values()) or sum(g.decisions for g in gates) != int(actual["controller_calls"].sum()):
                raise AssertionError("HIA-gated execution differs from qualified lazy inference")
            identifier = run+"__"+Path(name).stem
            np.savez_compressed(args.output/(identifier+".npz"), **{k: actual[k] for k in keys})
            rows.append({"run": run, "policy": name, "policy_sha256": digest,
                         "rows": 256, "exact": equal, "calls_start": calls_start,
                         "calls_end": len(native.records), "controller_calls": int(actual["controller_calls"].sum()),
                         "actual_qvi_tick_examples": actual["qvi_tick_examples"],
                         "reference_qvi_tick_examples": reference["qvi_tick_examples"],
                         "reference_wall_seconds": reference["wall_seconds"],
                         "live_wall_seconds": actual["wall_seconds"],
                         "maximum_mass_error": actual["maximum_mass_error"],
                         "exit_counts": [int(np.sum(actual["exit_depth"]==d)) for d in inference.model.DEPTHS]})
        # One valid full physical state with an inconsistent resource ledger.
        encoded = inference.input_features(parameters, observed[:1], mean)
        state = inference.q.initial_state(parameters["body"], encoded, parameters.get("adapter"))
        visible = inference.VisibleState(state.boundary[0], state.active[0], state.age[0], state.escape[0],
                                         np.zeros(4), encoded[0], 0, 70)
        invalid = replace(visible, remaining_budget=69)
        try:
            gates[0].choose(invalid, [inference.ActionCost("Emit", 2, 0), inference.ActionCost("Continue", 16, 3)], 1)
        except ValueError as error:
            if "HIA rejected" not in str(error):
                raise
        else:
            raise AssertionError("inconsistent owner ledger was admitted")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--cloud-results", type=Path, required=True)
    parser.add_argument("--policies", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol = json.loads((root/"LIVE_PROTOCOL.json").read_text())
    source = root.parent/"hepta_initial_state_20261225"
    for name, digest in protocol["source_sha256"].items():
        if sha(source/name) != digest:
            raise ValueError("changed lazy inference dependency")
    sys.path.insert(0, str(source))
    import infer_qvi_policy as inference
    if args.output.exists():
        raise ValueError("retain original result: output must be new")
    args.output.mkdir(parents=True)
    start = time.perf_counter()
    native = None
    try:
        native = RetainedHiaBudget(args.artifact)
        rows = verify(args, protocol, inference, native)
        report = {"schema": "hepta.hia-budget.live-inference-result.v1", "status": "passed",
                  "policy_runs": len(rows), "observed_examples": sum(r["rows"] for r in rows),
                  "live_hia_calls": len(native.records), "inconsistent_ledgers_rejected": 4,
                  "all_outputs_and_paths_exact": True, "runs": rows,
                  "elf_sha256": protocol["elf_sha256"], "load_from_sealed_memfd": True,
                  "wall_seconds": time.perf_counter()-start, "platform": platform.platform(),
                  "python": sys.version, "numpy": np.__version__,
                  "source_sha256": {p.name: sha(p) for p in (root/"live_budget.py", root/"verify_live_inference.py", root/"LIVE_PROTOCOL.json")},
                  "dependency_sha256": protocol["source_sha256"],
                  "labels_or_targets_parsed": False, "confirmation_read": False,
                  "model_or_policy_training": False, "speedup_claim": False, "production_adopt": False}
    except Exception as error:
        report = {"schema": "hepta.hia-budget.live-inference-result.v1", "status": "failed",
                  "error": repr(error), "traceback": traceback.format_exc(),
                  "wall_seconds": time.perf_counter()-start, "production_adopt": False}
        (args.output/"result.json").write_text(json.dumps(report, indent=2)+"\n")
        if native is not None:
            (args.output/"actual_native_calls.json").write_text(json.dumps(native.records)+"\n")
        raise
    (args.output/"actual_native_calls.json").write_text(json.dumps(native.records)+"\n")
    report["artifacts"] = {p.name: sha(p) for p in args.output.iterdir() if p.is_file()}
    (args.output/"result.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({k: v for k, v in report.items() if k not in ("runs", "artifacts")}, indent=2))


if __name__ == "__main__":
    main()
