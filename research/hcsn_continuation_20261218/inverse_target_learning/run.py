"""One frozen run; no source preparation command invokes this entry point."""

import time

ENTRY_STARTED = time.perf_counter()

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys


def read_frozen(protocol_path, manifest_path=None):
    protocol = json.loads(protocol_path.read_text())
    if protocol["status"] != "frozen":
        raise ValueError("a published frozen protocol is required")
    declared_manifest = (protocol_path.parent / protocol["source_manifest"]).resolve()
    if manifest_path is None:
        manifest_path = declared_manifest
    elif manifest_path.resolve() != declared_manifest:
        raise ValueError("the explicit manifest must match the protocol source_manifest")
    manifest = json.loads(manifest_path.read_text())
    protocol_entries = [item for item in manifest["files"]
                        if (protocol_path.parent / item["path"]).resolve() == protocol_path.resolve()]
    payload = protocol_path.read_bytes()
    if (len(protocol_entries) != 1 or protocol_entries[0]["bytes"] != len(payload)
            or protocol_entries[0]["sha256"] != hashlib.sha256(payload).hexdigest()):
        raise ValueError("the actual protocol argument must be the manifest-bound protocol")
    for item in manifest["files"]:
        payload = (protocol_path.parent / item["path"]).read_bytes()
        if len(payload) != item["bytes"] or hashlib.sha256(payload).hexdigest() != item["sha256"]:
            raise ValueError("frozen source identity mismatch: " + item["path"])
    parent = protocol_path.parent.parent / "affine_identification/inverse.py"
    if hashlib.sha256(parent.read_bytes()).hexdigest() != protocol["algorithm"]["inverse_parent_sha256"]:
        raise ValueError("physical inverse identity mismatch")
    return protocol, {"protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
                      "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                      "source_files": manifest["files"]}


def run(protocol_path, output, manifest_path=None):
    protocol, identity = read_frozen(protocol_path, manifest_path)
    output.mkdir(parents=True, exist_ok=False)
    import numpy as np
    import scipy
    from threadpoolctl import threadpool_info, threadpool_limits

    sys.path.insert(0, str(protocol_path.parent.parent))
    from inverse_target_learning import data_factory, editor, population
    from inverse_target_learning.support import Ledger, atomic_json, digest, save_case

    shared = Ledger()
    shared.add_time("import_and_source_setup", time.perf_counter() - ENTRY_STARTED)
    report = {"schema": "hcsn.inverse-target-learning.results.v1", "status": "running",
              **identity, "versions": {"python": platform.python_version(),
                                        "numpy": np.__version__, "scipy": scipy.__version__},
              "cases": [], "seed_errors": [], "scientific_execution_retries": 0,
              "no_bp_or_autograd": True}

    def save_report():
        with shared.measure("root_summary_io"):
            shared.count("root_summary_saves")
            atomic_json(output / "summary.json", report)

    with threadpool_limits(limits=1):
        report["threadpools"] = threadpool_info()
        blas = [pool for pool in report["threadpools"] if pool["user_api"] == "blas"]
        if not blas or any(pool["num_threads"] != 1 for pool in blas):
            raise RuntimeError("the frozen run requires recorded single-thread BLAS")
        save_report()
        for seed in protocol["seeds"]:
            try:
                cases = data_factory.make_seed(seed, protocol, shared)
            except Exception as error:
                report["seed_errors"].append({"seed": seed, "type": type(error).__name__,
                                               "message": str(error)})
                save_report()
                continue
            for data in cases:
                ledger = Ledger()
                name = f"seed_{seed}_{data['name']}"
                directory = output / name
                directory.mkdir()
                record = {"seed": seed, "case": data["name"], "target_mode": data["target_mode"],
                          "classes": data["B"].shape[0], "status": "running",
                          "execution_status": "running", "updates_completed": 0,
                          "protocol_sha256": identity["protocol_sha256"],
                          "manifest_sha256": identity["manifest_sha256"]}
                arrays = {"A_initial": data["A"].copy(), "B_initial": data["B"].copy(),
                          "b_initial": data["b"].copy(), "X": data["X"].copy(),
                          "labels": data["y"].copy(), "Q": data["Q"].copy()}

                def persist():
                    saved = {**arrays, "heldout_X": data["heldout_X"], "heldout_labels": data["heldout_y"]}
                    save_case(directory, record, saved, ledger)

                try:
                    persist()
                    final = editor.fit(data["A"], data["X"], data["y"], data["Q"],
                                       data["B"], data["b"], data["target_mode"], protocol,
                                       ledger, record, arrays, persist)
                    # Heldout data first enter an evaluation API after editing has terminated.
                    for state, encoder in (("initial", data["A"]), ("final", final)):
                        values = editor.measured_forward("heldout_" + state, encoder,
                            data["heldout_X"], data["B"], data["b"], protocol, ledger)
                        with ledger.measure("heldout_metrics"):
                            score, losses, prediction = population.metrics(values["logits"], data["heldout_y"])
                        record["heldout_" + state] = score
                        arrays["heldout_" + state + "_logits"] = values["logits"]
                        arrays["heldout_" + state + "_losses"] = losses
                        arrays["heldout_" + state + "_prediction"] = prediction
                    arrays.update({"B_final": data["B"].copy(), "b_final": data["b"].copy()})
                    negative = data["name"] in ("duplicate_conflict", "protected_collision")
                    incompatibilities = sum(candidate["status"] == "rowspace_incompatible"
                        for step in record["steps"] for candidate in step["candidates"])
                    record["rowspace_rejections"] = incompatibilities
                    changed = record["encoder_change_norm"]
                    protection_relative = record["total_protected_latent_residual"] / changed if changed > 0 else 0.0
                    record["total_protection_relative_residual"] = protection_relative
                    if negative:
                        passed = (record["updates_completed"] == 0 and changed == 0
                                  and record["status"] == "stalled" and incompatibilities > 0)
                    else:
                        passed = (record["updates_completed"] == protocol["algorithm"]["maximum_updates"]
                                  and changed > 0 and protection_relative <= protocol["algorithm"]["relative_protection_residual_tolerance"])
                    readout_unchanged = bool(np.array_equal(arrays["B_initial"], arrays["B_final"])
                                            and np.array_equal(arrays["b_initial"], arrays["b_final"]))
                    record.update({"expected_negative_case": negative,
                                   "scientific_gate_passed": bool(passed and readout_unchanged),
                                   "execution_status": "complete", "readout_unchanged": readout_unchanged})
                except Exception as error:
                    record.update({"execution_status": "failed", "scientific_gate_passed": False,
                                   "error": {"type": type(error).__name__, "message": str(error)}})
                try:
                    persist()
                except Exception as error:
                    record["persistence_error"] = {"type": type(error).__name__, "message": str(error)}
                    record["scientific_gate_passed"] = False
                closed = ledger.snapshot()
                entry = {"name": name, "execution_status": record["execution_status"],
                         "status": record["status"], "updates_completed": record["updates_completed"],
                         "scientific_gate_passed": record.get("scientific_gate_passed", False),
                         "closed_ledger": closed,
                         "summary_sha256": digest(directory / "summary.json") if (directory / "summary.json").exists() else None,
                         "arrays_sha256": digest(directory / "arrays.npz") if (directory / "arrays.npz").exists() else None}
                for key in ("initial_train", "final_train", "heldout_initial", "heldout_final", "error", "persistence_error"):
                    if key in record:
                        entry[key] = record[key]
                report["cases"].append(entry)
                save_report()
        _, after = read_frozen(protocol_path, manifest_path)
        report["sources_unchanged"] = after == identity
        report["torch_imported"] = any(name == "torch" or name.startswith("torch.") for name in sys.modules)
        expected = len(protocol["seeds"]) * len(protocol["cases"])
        report.update({"status": "complete", "expected_cases": expected,
                       "scientific_gate_passed": bool(len(report["cases"]) == expected
                           and all(case["scientific_gate_passed"] for case in report["cases"])
                           and report["sources_unchanged"] and not report["torch_imported"])})
        save_report()
        elapsed = time.perf_counter() - ENTRY_STARTED
        case_elapsed = sum(case["closed_ledger"]["elapsed_seconds"] for case in report["cases"])
        receipt = {"schema": "hcsn.inverse-target-learning.cost-receipt.v1",
                   "elapsed_through_final_scientific_save_seconds": elapsed,
                   "shared_counts": shared.counts, "shared_phase_seconds": shared.seconds,
                   "case_elapsed_sum_seconds": case_elapsed,
                   "unclassified_global_seconds": elapsed - case_elapsed - sum(shared.seconds.values()),
                   "case_ledgers": {case["name"]: case["closed_ledger"] for case in report["cases"]},
                   "scope": "includes scientific artifacts and all failures; this final receipt serialization and interpreter startup are outside the measurement interval"}
        atomic_json(output / "completion_receipt.json", receipt)
    print(json.dumps({"output": str(output), "cases": len(report["cases"]),
                      "scientific_gate_passed": report["scientific_gate_passed"],
                      "elapsed_seconds": receipt["elapsed_through_final_scientific_save_seconds"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--manifest", type=Path,
                        help="optional explicit manifest; must match the protocol declaration")
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    run(arguments.protocol.resolve(), arguments.output.resolve(),
        arguments.manifest.resolve() if arguments.manifest is not None else None)
