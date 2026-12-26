"""Execute a previously published frozen physical-target panel exactly once."""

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
    declared = (protocol_path.parent / protocol["source_manifest"]).resolve()
    if manifest_path is None:
        manifest_path = declared
    elif manifest_path.resolve() != declared:
        raise ValueError("manifest argument differs from the protocol declaration")
    manifest = json.loads(manifest_path.read_text())
    bound = [item for item in manifest["files"]
             if (protocol_path.parent / item["path"]).resolve() == protocol_path.resolve()]
    if len(bound) != 1:
        raise ValueError("actual protocol is not uniquely manifest-bound")
    for item in manifest["files"]:
        payload = (protocol_path.parent / item["path"]).read_bytes()
        if item["bytes"] != len(payload) or item["sha256"] != hashlib.sha256(payload).hexdigest():
            raise ValueError("frozen identity mismatch: " + item["path"])
    return protocol, {"protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
                      "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                      "source_files": manifest["files"]}


def run(protocol_path, output, manifest_path, source_commit):
    protocol, identity = read_frozen(protocol_path, manifest_path)
    if len(source_commit) != 40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("a published 40-character source commit must be supplied")
    output.mkdir(parents=True, exist_ok=False)
    import numpy as np
    import scipy
    from threadpoolctl import threadpool_info, threadpool_limits

    sys.path.insert(0, str(protocol_path.parent.parent.parent))
    from inverse_target_learning import data_factory, population
    from inverse_target_learning.physical_target_v3 import editor
    from inverse_target_learning.physical_target_v3.persistence import CaseStore
    from inverse_target_learning.support import Ledger, atomic_json, digest

    shared = Ledger()
    shared.add_time("import_and_source_setup", time.perf_counter() - ENTRY_STARTED)
    report = {"schema": "hcsn.physical-target-learning.results.v3", "status": "running",
              **identity, "published_source_commit": source_commit,
              "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
              "cases": [], "seed_errors": [], "scientific_execution_retries": 0,
              "analytic_derivatives_used": True, "loss_backpropagation_used": False,
              "physical_inverse_required": False, "development_panel_previously_observed_under_v2": True}

    def save_report():
        with shared.measure("root_summary_io"):
            shared.count("root_summary_saves")
            atomic_json(output / "summary.json", report)

    with threadpool_limits(limits=1):
        report["threadpools"] = threadpool_info()
        blas = [pool for pool in report["threadpools"] if pool["user_api"] == "blas"]
        if not blas or any(pool["num_threads"] != 1 for pool in blas):
            raise RuntimeError("recorded single-thread BLAS is required")
        save_report()
        for seed in protocol["seeds"]:
            try:
                cases = data_factory.make_seed(seed, protocol, shared)
            except Exception as error:
                report["seed_errors"].append({"seed": seed, "type": type(error).__name__, "message": str(error)})
                save_report()
                continue
            for data in cases:
                ledger = Ledger()
                name = f"seed_{seed}_{data['name']}"
                directory = output / name
                directory.mkdir()
                store = CaseStore(directory, ledger)
                record = {"seed": seed, "case": data["name"], "status": "running", "updates_completed": 0,
                          "execution_status": "running", "classes": data["B"].shape[0],
                          "protocol_sha256": identity["protocol_sha256"],
                          "manifest_sha256": identity["manifest_sha256"], "published_source_commit": source_commit}
                try:
                    store.write("data", {"seed": seed, "case": data["name"]}, {
                        "A_initial": data["A"], "B_initial": data["B"], "b_initial": data["b"],
                        "X": data["X"], "labels": data["y"], "Q": data["Q"],
                        "heldout_X": data["heldout_X"], "heldout_labels": data["heldout_y"]})
                    readout_before, bias_before = data["B"].copy(), data["b"].copy()
                    # Heldout arrays and the factory-local teacher are absent from this API.
                    final, fit_record = editor.fit(data["A"], data["X"], data["y"], data["Q"],
                        data["B"], data["b"], protocol, ledger, store)
                    record.update(fit_record)
                    heldout_arrays = {"B_final": data["B"], "b_final": data["b"]}
                    for state, encoder in (("initial", data["A"]), ("final", final)):
                        values = editor.measured_forward("heldout_" + state, encoder,
                            data["heldout_X"], data["B"], data["b"], protocol, ledger)
                        with ledger.measure("heldout_metrics"):
                            score, losses, prediction = population.metrics(values["logits"], data["heldout_y"])
                        record["heldout_" + state] = score
                        heldout_arrays.update({"heldout_" + state + "_logits": values["logits"],
                                               "heldout_" + state + "_losses": losses,
                                               "heldout_" + state + "_prediction": prediction})
                    store.write("heldout", {"heldout_initial": record["heldout_initial"],
                                            "heldout_final": record["heldout_final"]}, heldout_arrays)
                    negative = data["name"] in ("duplicate_conflict", "protected_collision")
                    incompatible = sum(candidate["status"] == "rowspace_incompatible"
                        for step in record["steps"] for candidate in step["candidates"])
                    changed = record["encoder_change_norm"]
                    protection = record["total_protected_latent_residual"] / changed if changed > 0 else 0.0
                    readout_unchanged = bool(np.array_equal(readout_before, data["B"])
                                            and np.array_equal(bias_before, data["b"]))
                    accepted = [candidate for step in record["steps"] for candidate in step["candidates"]
                                if candidate["status"] == "accepted"]
                    if negative:
                        passed = record["updates_completed"] == 0 and changed == 0 and record["status"] == "stalled" and incompatible > 0
                    else:
                        passed = (record["updates_completed"] == protocol["algorithm"]["maximum_updates"]
                            and changed > 0 and protection <= protocol["algorithm"]["relative_protection_residual_tolerance"]
                            and all(all(candidate["gates"].values()) for candidate in accepted))
                    record.update({"rowspace_rejections": incompatible, "total_protection_relative_residual": protection,
                        "readout_unchanged": readout_unchanged, "expected_negative_case": negative,
                        "scientific_gate_passed": bool(passed and readout_unchanged), "execution_status": "complete"})
                except Exception as error:
                    record.update({"execution_status": "failed", "scientific_gate_passed": False,
                                   "status": "failed_partial",
                                   "updates_completed": sum(item["record_status"] == "accepted" for item in store.entries),
                                   "error": {"type": type(error).__name__, "message": str(error)}})
                try:
                    store.finish(record)
                except Exception as error:
                    record["persistence_error"] = {"type": type(error).__name__, "message": str(error)}
                    record["scientific_gate_passed"] = False
                entry = {key: record[key] for key in ("seed", "case", "status", "execution_status", "updates_completed")}
                entry.update({"name": name, "scientific_gate_passed": record.get("scientific_gate_passed", False),
                    "closed_ledger": ledger.snapshot(), "case_manifest_sha256": digest(directory / "summary.json")
                        if (directory / "summary.json").exists() else None})
                for key in ("initial_train", "final_train", "heldout_initial", "heldout_final", "error", "persistence_error",
                            "minimum_initial_normalized_slack", "minimum_final_normalized_slack"):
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
        receipt = {"schema": "hcsn.physical-target-learning.cost.v3",
                   "elapsed_through_final_scientific_save_seconds": elapsed,
                   "shared_counts": shared.counts, "shared_phase_seconds": shared.seconds,
                   "case_elapsed_sum_seconds": case_elapsed,
                   "unclassified_global_seconds": elapsed - case_elapsed - sum(shared.seconds.values()),
                   "case_ledgers": {case["name"]: case["closed_ledger"] for case in report["cases"]},
                   "scope": "all LP/candidate failures and scientific saves included; this final receipt write and interpreter startup excluded"}
        atomic_json(output / "completion_receipt.json", receipt)
    print(json.dumps({"output": str(output), "cases": len(report["cases"]),
                      "scientific_gate_passed": report["scientific_gate_passed"], "elapsed_seconds": elapsed}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    arguments = parser.parse_args()
    run(arguments.protocol.resolve(), arguments.output.resolve(),
        arguments.manifest.resolve() if arguments.manifest else None, arguments.source_commit)
