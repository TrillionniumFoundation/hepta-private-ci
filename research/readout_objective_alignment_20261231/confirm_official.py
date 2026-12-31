"""Confirm sealed candidates once on the complete official PenDigits test."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import traceback
import urllib.request
import zipfile

import numpy as np

from align_methods import metrics
from run_alignment import now, owned_child, save, sha
from source_refs.restore_training_inputs import normalize, SPLIT_SEED, FIT_SHA, DEV_SHA


SEAL_SHA256 = "5186c666d0b65881f8337f36deda49b333bf54c9fab948fd8e87e3742aebe0ae"
ROOT = Path(__file__).resolve().parent


def fixture(rows):
    values = normalize(rows)
    assert values.shape == (len(rows), 8, 5) and values.dtype == np.float32 and np.isfinite(values).all()
    return b"HCSNI01\0" + struct.pack(">3I", len(rows), 8, 10) + values.astype("<f4").tobytes() + rows[:, -1].tobytes()


def fetch_rows(name, count, directory):
    url = "https://archive.ics.uci.edu/ml/machine-learning-databases/pendigits/" + name
    started = now()
    with urllib.request.urlopen(url, timeout=60) as response:
        raw = response.read(2_000_001)
        headers = dict(response.headers.items())
        final_url = response.url
    assert len(raw) <= 2_000_000
    (directory / name).write_bytes(raw)
    values = np.loadtxt(io.BytesIO(raw), delimiter=",", dtype=np.int64)
    assert values.shape == (count, 17) and np.all((values[:, :16] >= 0) & (values[:, :16] <= 100))
    assert np.all((values[:, -1] >= 0) & (values[:, -1] < 10))
    receipt = {"requested_url": url, "final_url": final_url, "acquisition_started_utc": started,
               "acquisition_finished_utc": now(), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
               "headers": headers, "rows": count}
    save(directory / (name + ".receipt.json"), receipt)
    return values.astype(np.uint8), receipt


def read_export(path):
    with Path(path).open() as stream:
        rows = list(csv.DictReader(stream))
    indices = np.array([int(row["sample"]) for row in rows])
    labels = np.array([int(row["label"]) for row in rows])
    features = np.array([[float(row[f"f{i}"]) for i in range(8)] for row in rows])
    logits = np.array([[float(row[f"l{i}"]) for i in range(10)] for row in rows])
    assert np.isfinite(features).all() and np.isfinite(logits).all()
    return indices, labels, np.column_stack([features, np.ones(len(rows))]), logits


def main(args):
    run, out = args.run, args.out
    assert sha(run / "CANDIDATE_SEAL.json") == SEAL_SHA256
    seal = json.loads((run / "CANDIDATE_SEAL.json").read_text())
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    assert sha(ROOT / "PROTOCOL.json") == seal["protocol_sha256"]
    for name, expected in seal["source_sha256"].items():
        assert sha(ROOT / name) == expected
    if out.exists():
        raise FileExistsError("Use a fresh confirmation directory; no overwritten outcomes")
    out.mkdir()
    weights, eligibility = {}, {}
    for arm in seal["arms"]:
        name = arm["arm"]
        assert sha(run / name / "CANDIDATE.f64le") == arm["candidate_sha256"]
        assert sha(run / name / "WEIGHTS.npz") == arm["weights_npz_sha256"]
        with np.load(run / name / "WEIGHTS.npz", allow_pickle=False) as saved:
            weights[name] = saved["weights"].copy()
        assert weights[name].shape == (9, 10) and np.isfinite(weights[name]).all()
        eligibility[name] = bool(arm["eligible"])
    native = json.loads((ROOT / "native_original/MANIFEST.json").read_text())
    for item in native.values():
        assert sha(ROOT / item["path"]) == item["sha256"]
    save(out / "CONFIRMATION_START.json", {"started_utc": now(), "candidate_seal_sha256": SEAL_SHA256,
         "protocol_sha256": sha(ROOT / "PROTOCOL.json"), "confirmation_script_sha256": sha(__file__),
         "feature_export_source_sha256": sha(ROOT / "feature_export.rs"),
         "native_sources": native, "official_test_accessed_before_this_stage": False,
         "primary_candidate": seal["primary_candidate"], "eligibility_frozen": eligibility})
    train, train_receipt = fetch_rows("pendigits.tra", 7494, out)
    rng = np.random.default_rng(SPLIT_SEED)
    fit_ids, dev_ids = [], []
    for label in range(10):
        indices = rng.permutation(np.flatnonzero(train[:, -1] == label))
        size = len(indices) // 5
        dev_ids.extend(indices[:size])
        fit_ids.extend(indices[size:])
    encoded_fit = fixture(train[np.sort(fit_ids)])
    encoded_dev = fixture(train[np.sort(dev_ids)])
    assert hashlib.sha256(encoded_fit).hexdigest() == FIT_SHA
    assert hashlib.sha256(encoded_dev).hexdigest() == DEV_SHA
    with zipfile.ZipFile(args.archive) as archive:
        assert archive.read("inputs/fit_inputs.bin") == encoded_fit
        assert archive.read("inputs/development_inputs.bin") == encoded_dev
        initializer = archive.read("initial/INITIAL.f64le")
        old_csv = {"fit": archive.read("initial/INITIAL_FIT.csv"),
                   "development": archive.read("initial/INITIAL_DEVELOPMENT.csv")}
    (out / "initializer.f64le").write_bytes(initializer)
    compiler = "/home/qian-qi/.cargo/bin/rustc"
    version = subprocess.check_output([compiler, "+1.95.0", "--version", "--verbose"], text=True)
    save(out / "COMPILER.json", {"version": version})
    argv = [compiler, "+1.95.0", "--edition=2021", "-O", "-C", "debuginfo=0",
            str(ROOT / "feature_export.rs"), "-o", str(out / "feature_export")]
    receipt = owned_child(argv, out / "compile.log", protocol["budget"]["compile_wall_seconds"])
    save(out / "COMPILE_RECEIPT.json", receipt)
    assert receipt["exit_code"] == 0 and not receipt["timed_out"]
    validation, exported = {}, {}
    for role, raw, count, ids in [("fit", encoded_fit, 5999, [(37*i+17)%1000 for i in range(256)]),
                                  ("development", encoded_dev, 1495, list(range(1495)))]:
        (out / (role + ".bin")).write_bytes(raw)
        (out / (role + ".ids")).write_text("".join(str(i) + "\n" for i in ids))
        argv = [str(out / "feature_export"), str(out / "initializer.f64le"), str(out / (role + ".bin")),
                str(count), str(out / (role + ".ids")), str(out / (role + ".csv"))]
        receipt = owned_child(argv, out / (role + ".log"), protocol["budget"]["feature_export_process_wall_seconds"])
        save(out / (role + ".PROCESS_RECEIPT.json"), receipt)
        assert receipt["exit_code"] == 0 and not receipt["timed_out"]
        (out / (role + ".original.csv")).write_bytes(old_csv[role])
        measured, original = read_export(out / (role + ".csv")), read_export(out / (role + ".original.csv"))
        assert np.array_equal(measured[0], original[0]) and np.array_equal(measured[0], ids)
        assert np.array_equal(measured[1], original[1])
        errors = {"feature_max_abs_error": float(np.max(np.abs(measured[2] - original[2]))),
                  "prior_logit_max_abs_error": float(np.max(np.abs(measured[3] - original[3])))}
        assert max(errors.values()) <= protocol["fixed_constants"]["baseline_feature_reproduction_tolerance"]
        validation[role] = {"rows": len(ids), "fixture_sha256": hashlib.sha256(raw).hexdigest(), **errors}
        exported[role] = measured
    save(out / "PRE_TEST_INPUT_VALIDATION.json", {"completed_utc": now(), "validation": validation,
         "original_training_source": train_receipt, "test_accessed": False,
         "feature_export_binary_sha256": sha(out / "feature_export")})
    test, test_receipt = fetch_rows("pendigits.tes", 3498, out)
    (out / "official_test.bin").write_bytes(fixture(test))
    (out / "official_test.ids").write_text("".join(str(i) + "\n" for i in range(3498)))
    argv = [str(out / "feature_export"), str(out / "initializer.f64le"), str(out / "official_test.bin"),
            "3498", str(out / "official_test.ids"), str(out / "official_test.csv")]
    receipt = owned_child(argv, out / "official_test.log", protocol["budget"]["feature_export_process_wall_seconds"])
    save(out / "official_test.PROCESS_RECEIPT.json", receipt)
    assert receipt["exit_code"] == 0 and not receipt["timed_out"]
    exported["official_test"] = read_export(out / "official_test.csv")
    assert np.array_equal(exported["official_test"][0], np.arange(3498))
    assert np.array_equal(exported["official_test"][1], test[:, -1])
    results, predictions = {}, {}
    for role in ["development", "official_test"]:
        ids, labels, x, original_logits = exported[role]
        assert np.max(np.abs(x @ weights["prior"] - original_logits)) <= 5e-12
        results[role], predictions[role] = {}, {}
        for name, weight in weights.items():
            result, prediction, ce, margins = metrics(x, labels, weight, weights["prior"])
            result["numerically_eligible"] = eligibility[name]
            result["ineligible_arm_scope"] = None if eligibility[name] else "Frozen last iterate diagnostic; failed its preregistered numerical gate, not a qualified optimum."
            results[role][name] = result
            predictions[role][name] = prediction
        with (out / (role + "_predictions.csv")).open("w") as stream:
            writer = csv.writer(stream)
            writer.writerow(["sample", "label", *weights])
            for i in range(len(ids)):
                writer.writerow([int(ids[i]), int(labels[i]), *(int(predictions[role][name][i]) for name in weights)])
    controls = {role: {"centered_predictions_identical": bool(np.array_equal(p["centered_onehot_control"], p["cached_onehot_ridge"])),
                       "temperature_predictions_identical": bool(np.array_equal(p["temperature_cached_ridge"], p["cached_onehot_ridge"]))}
                for role, p in predictions.items()}
    primary = seal["primary_candidate"]
    difference = results["official_test"][primary]["correct"] - results["official_test"]["prior"]["correct"]
    passed = eligibility[primary] and difference > 0 and all(all(c.values()) for c in controls.values())
    result = {"schema": "hepta.research.fixed-primary-official-confirmation.v1", "completed_utc": now(),
              "candidate_seal_sha256": SEAL_SHA256, "protocol_sha256": sha(ROOT / "PROTOCOL.json"),
              "fixed_primary": primary, "primary_correct_delta": difference,
              "fixed_primary_confirmation_passed": bool(passed),
              "research_gate_outcome": "fixed_primary_passed" if passed else "NoUpdate",
              "production_adoption_or_reward_authorized": False, "results": results, "controls": controls,
              "official_test_source": test_receipt, "independence_scope": protocol["confirmation"]["independence"],
              "row_iid_significance_claim": False, "all_nine_arms_retained": True}
    save(out / "RESULT.json", result)
    for item in native.values():
        assert sha(ROOT / item["path"]) == item["sha256"]
    assert sha(run / "CANDIDATE_SEAL.json") == SEAL_SHA256
    assert sha(args.archive) == protocol["original_archive_sha256"]
    print(json.dumps({"primary_correct_delta": difference, "fixed_primary_confirmation_passed": bool(passed),
                      "results": {role: {name: {k: value[k] for k in ["correct", "accuracy", "mean_ce", "numerically_eligible"]}
                                            for name, value in arms.items()} for role, arms in results.items()}}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    try:
        main(args)
    except Exception as error:
        if args.out.exists():
            save(args.out / "FAILURE.json", {"error": str(error), "type": type(error).__name__,
                 "traceback": traceback.format_exc(), "created_utc": now(), "status": "confirmation_incomplete_NoUpdate"})
        raise
