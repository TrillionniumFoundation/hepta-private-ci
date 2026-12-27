"""Complete observed trajectories, fixed-rate native candidates, then truth diagnostics."""
from fractions import Fraction
import json
from pathlib import Path
import resource
import sys
import time
import traceback

from native_journal import JournaledNativeUpdates
from observed_model import true_point_model
from pred_assessment import assess
from pred_fit import fit_observed, fit_oracle
from t6_contract import append, file_identity, native_protocol, save, sync, validate_protocol
from trajectory_archive import sample_all

ROOT = Path(__file__).resolve().parent


def verify_frozen_source():
    lock = json.loads((ROOT / "SOURCE_LOCK.json").read_text())
    if lock["schema"] != "hepta.cell.T6.source-lock.v1" or lock["training_or_native_run_before_freeze"]:
        raise ValueError("Expected the reviewed T6 source lock before execution")
    for name, identity in lock["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts or file_identity(ROOT / name) != identity:
            raise ValueError("Frozen source differs: " + name)
    return file_identity(ROOT / "SOURCE_LOCK.json")


def execute(output, protocol):
    total_cpu, total_wall = time.process_time(), time.perf_counter()
    specs, observations, sampling = sample_all(output, protocol)
    spec_index = {spec["seed"]: spec for spec in specs}
    fits = []
    fit_cpu, fit_wall = time.process_time(), time.perf_counter()
    native = JournaledNativeUpdates(native_protocol(protocol), output / "NATIVE_CALLS.jsonl")
    try:
        with (output / "PROPOSALS.jsonl").open("xb") as proposals, (output / "FITS.jsonl").open("xb") as fit_log:
            for observed in observations:
                seed, budget = observed["seed"], observed["budget"]
                gamma = Fraction(*observed["gamma"])
                for arm in protocol["arms"]:
                    if arm == "oracle":
                        # Oracle has true parameters during training by design.
                        fitted = fit_oracle(seed, budget, true_point_model(spec_index[seed]),
                                            gamma, protocol, native, proposals)
                    else:
                        fitted = fit_observed(seed, budget, arm, observed["point_model"],
                                              observed["confidence_box"], gamma, protocol, native, proposals)
                    fits.append(fitted)
                    append(fit_log, fitted, durable=True)
            sync(proposals)
            sync(fit_log)
        receipt = native.receipt()
        if (len(fits) != protocol["expected_fits"] or receipt["calls"] != protocol["expected_native_calls"]
                or receipt["journal"]["intent_sequences"] != protocol["expected_native_calls"]
                or not receipt["journal"]["all_intents_completed"]
                or sum(f["native_calls"] for f in fits) != protocol["expected_native_calls"]):
            raise AssertionError("Incomplete fits or actual native operations")
        identities = {(f["seed"], f["budget"], f["arm"]) for f in fits}
        if identities != {(s, b, a) for s in protocol["replicate_seeds"]
                          for b in protocol["observation_budgets"] for a in protocol["arms"]}:
            raise AssertionError("Missing or repeated fit identity")
        if any(f["native_calls"] != 32 or f["counts"]["accepted"] + f["counts"]["rejected"] != 16 for f in fits):
            raise AssertionError("Each fit must retain all sixteen actual proposals")
        if file_identity(output / "NATIVE_CALLS.jsonl") != {
                "bytes": receipt["journal"]["bytes"], "sha256": receipt["journal"]["sha256"]}:
            raise AssertionError("Actual native journal differs from receipt")
        save(output / "FIT_RESULTS.json", fits)
        save(output / "NATIVE_RECEIPT.json", receipt)
    finally:
        native.close()
    fitting = {"cpu_seconds": time.process_time() - fit_cpu,
               "wall_seconds": time.perf_counter() - fit_wall,
               "fits": len(fits), "proposals": protocol["expected_proposals"],
               "actual_native_calls": receipt["calls"],
               "guard_cpu_seconds": sum(f["costs"]["guard_cpu_seconds"] for f in fits),
               "guard_wall_seconds": sum(f["costs"]["guard_wall_seconds"] for f in fits),
               "rejected_proposal_cpu_seconds": sum(f["costs"]["rejected_proposal_cpu_seconds"] for f in fits),
               "rejected_proposal_wall_seconds": sum(f["costs"]["rejected_proposal_wall_seconds"] for f in fits)}
    save(output / "FIT_COSTS.json", fitting)
    names = ["FIT_RESULTS.json", "FITS.jsonl", "PROPOSALS.jsonl", "NATIVE_CALLS.jsonl", "NATIVE_RECEIPT.json",
             "OBSERVED_MODELS.json", "OBSERVATION_PREFIXES.jsonl", "ENVIRONMENT_SPECS.json", "TRAJECTORY_MANIFEST.json", "TRAJECTORIES.bin"]
    save(output / "FIT_COMMIT.json", {"schema": "hepta.cell.T6.persisted-fit-boundary.v1",
         "files": {name: file_identity(output / name) for name in names},
         "all_fits_and_native_receipts_persisted": True,
         "oracle_true_model_training_already_occurred": True,
         "truth_coverage_or_true_gain_diagnostics_started": False})
    assessment = assess(output, protocol)
    result = {"schema": "hepta.cell.PRED-T6.results.v1", "protocol": protocol["id"],
              "sampling": sampling, "fitting": fitting, "native": receipt,
              "assessment": assessment, "expected_budget_complete": True,
              "total_cpu_seconds": time.process_time() - total_cpu,
              "total_wall_seconds": time.perf_counter() - total_wall}
    save(output / "RESULT.json", result)
    print(json.dumps({"primary_endpoint": assessment["primary_endpoint"],
                      "coverage_by_budget": assessment["coverage_by_budget"],
                      "guard_diagnostics": assessment["guard_diagnostics"],
                      "episodes": sampling["episodes"], "fits": len(fits), "native_calls": receipt["calls"]},
                     sort_keys=True, allow_nan=False))


def main():
    output = Path.cwd() / "results"
    output.mkdir(exist_ok=False)
    cpu, wall = time.process_time(), time.perf_counter()
    try:
        source = verify_frozen_source()
        protocol = validate_protocol(json.loads((ROOT / "PROTOCOL.json").read_text()))
        limits = {key: list(resource.getrlimit(getattr(resource, key))) for key in
                  ("RLIMIT_CORE", "RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")}
        save(output / "CHILD_ENVIRONMENT.json", {"python": sys.version, "source_lock": source,
                                                  "limits": limits})
        required = {"RLIMIT_CORE": 0, "RLIMIT_CPU": protocol["limits"]["child_cpu_seconds"],
                    "RLIMIT_AS": protocol["limits"]["address_space_bytes"],
                    "RLIMIT_FSIZE": protocol["limits"]["file_bytes"]}
        if any(limits[key] != [value, value] for key, value in required.items()):
            raise ValueError("Use the bounded launcher; actual child resource limits differ")
        execute(output, protocol)
    except BaseException:
        save(output / "FAILURE.json", {"schema": "hepta.cell.T6.failure.v1", "traceback": traceback.format_exc(),
             "elapsed_cpu_seconds": time.process_time() - cpu, "elapsed_wall_seconds": time.perf_counter() - wall,
             "automatic_retry": False, "partial_artifacts_retained": True})
        raise


if __name__ == "__main__":
    main()
