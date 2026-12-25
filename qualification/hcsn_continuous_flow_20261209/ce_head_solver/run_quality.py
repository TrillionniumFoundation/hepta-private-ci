"""Native F32 quality selection and one frozen public-test regression.

This uses the pinned original evaluator/common.py and leaves all old files alone.
The select entry opens no public-test file. The evaluate entry requires the exact
selection-freeze SHA produced by select.
"""
import argparse
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import struct
import time

import numpy as np

FAMILIES = ("h48", "h48_q48")
METHODS = ("analytic", "autograd_newton", "lbfgs")
SOLVER_PINS = {
    "ce_newton.py": "cc870093ee6b015be4ec1f588de06f3897aad56e64638781d5972181efb71aa3",
    "run_ce_study.py": "35610fc2cacc281239abe05164021367ddd62e541b5e95447eff7749fdc73441",
    "qualify_ce_newton.py": "b92a25e0a518b40d4e3fefe6e6dd99dedff9c4499bc2aec8ab1ad78a73d477ae",
    "PROTOCOL.md": "a83ecedc2f82f0b3ee3d6ec23f13cb168e9a9f49bd68507807f27975a4b84b9a",
}
QUALITY_PROTOCOL_SHA = "1de8bee84b969a42034292bc41912acf32cae53cbd039e3fa4ff49cbf5908e16"
COMMON_SHA = "5ab6c835e8a4bf44bb86eab0f1a5776a1fd0e272b842a4164b93152d2e6ed9b3"
BINARY_SHA = "80db3140a234dfc211cfd1fc22cedd560efa215264d4b2a5e6adf9c8d4d2106c"
MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
FEATURE_SHA = "3b2432137f32100754a317027fed05c3ff2f839f3930dace448ec5277034d0e9"
TRAIN_LABEL_SHA = "05ba508605b9900deff899fc2589107537449f7f4c091cbdf868cf77725603b7"
TRAIN_INPUT_SHA = "d4866dc8681193e065c25e065059455cf07fa7c78d6165668d9b2602acb23bc8"
TEST_INPUT_SHA = "6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81"
TEST_LABEL_SHA = "d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1"
HISTORICAL = {
    "historical_h48_ce": {"family": "h48", "head": "h48_ce_bp_l0.head",
        "sha256": "86a46ef608b5f9a193091511f310003620a99260fe1c1dd2d0a5f032e3541add", "correct": 3307},
    "historical_h48_q48_ce": {"family": "h48_q48", "head": "h48_q48_ce_bp_l1.head",
        "sha256": "65af8fff048aff76b6d60dad73872a743aa7c2c9dde06165b5d71530bad03cfb", "correct": 3319},
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pinned(path, expected):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("pinned input cannot be a symbolic link")
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError("SHA mismatch: " + str(path))
    return raw


def verify_seal(directory, name="SEALED.json", expected=None):
    directory = Path(directory)
    raw = (directory / name).read_bytes()
    if expected is not None and digest(raw) != expected:
        raise ValueError("selection freeze SHA mismatch")
    seal = json.loads(raw)
    names = []
    for entry in seal["files"]:
        name = entry["path"]
        if Path(name).name != name or name in ("", ".", ".."):
            raise ValueError("nonlocal sealed path")
        payload = read_pinned(directory / name, entry["sha256"])
        if len(payload) != entry["bytes"]:
            raise ValueError("sealed size mismatch")
        names.append(name)
    if len(names) != len(set(names)):
        raise ValueError("duplicate sealed path")
    return seal


def load_tools(root):
    read_pinned(Path(__file__).parent / "QUALITY_PROTOCOL.md", QUALITY_PROTOCOL_SHA)
    common_path = root / "source/common.py"
    read_pinned(common_path, COMMON_SHA)
    spec = importlib.util.spec_from_file_location("frozen_hcsn_quality_common", common_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    binary = root / "target/release/hepta-hcsn-head-phase"
    read_pinned(binary, BINARY_SHA)
    read_pinned(root / "source/model.bin", MODEL_SHA)
    return module, binary


def load_grid(fits_dir):
    records = {}
    for family, li, method in itertools.product(FAMILIES, range(3), METHODS):
        identifier = f"{family}_{method}_l{li}"
        directory = fits_dir / identifier
        verify_seal(directory)
        start = json.loads((directory / "START.json").read_text())
        expected_schedule = {"families": [family], "methods": [method], "lambda_indices": [li]}
        if start["schedule"] != expected_schedule:
            raise ValueError("unexpected fit partition: " + identifier)
        actual_pins = {p["path"]: p["sha256"] for p in start["source_pins"]}
        if actual_pins != SOLVER_PINS:
            raise ValueError("solver sources differ from the fixed protocol")
        result = json.loads((directory / "RESULT.json").read_text())
        if result["status"] != "all_attempts_terminated" or result["terminal_fits"] != 1 or result["planned_fits"] != 1:
            raise ValueError("missing terminal fit: " + identifier)
        record = json.loads((directory / (identifier + ".result.json")).read_text())
        if result["fits"] != [record] or record["identifier"] != identifier:
            raise ValueError("inconsistent terminal fit records")
        if record["status"] not in ("converged", "not_converged", "failed"):
            raise ValueError("nonterminal solver status")
        if record["status"] == "converged" and not (record["gradient_gate"] and record["gradient_max"] <= 1e-8):
            raise ValueError("inconsistent convergence status")
        if record["actual_head"].get("materialized"):
            read_pinned(directory / (identifier + ".head"), record["actual_head"]["head_sha256"])
        records[identifier] = {"directory": str(directory), "record": record,
                               "seal_sha256": digest((directory / "SEALED.json").read_bytes())}
    if len(records) != 18:
        raise ValueError("incomplete fixed solver grid")
    return records


def pair_record(left, right, a, b, labels):
    pa, pb = np.argmax(a, axis=1), np.argmax(b, axis=1)
    ca, cb = pa == labels, pb == labels
    return {"left": left, "right": right, "rows": len(labels),
            "prediction_changes": int(np.count_nonzero(pa != pb)),
            "argmax_all_equal": bool(np.array_equal(pa, pb)),
            "logits_all_bit_equal": bool(np.array_equal(a.view("<u4"), b.view("<u4"))),
            "max_logit_absolute_difference": float(np.max(np.abs(a.astype(np.float64) - b.astype(np.float64)))),
            "right_rescues_left": int(np.count_nonzero(~ca & cb)),
            "right_regresses_left": int(np.count_nonzero(ca & ~cb)),
            "both_correct": int(np.count_nonzero(ca & cb)),
            "both_wrong": int(np.count_nonzero(~ca & ~cb))}


def seal_directory(common, directory, name):
    freeze = {"created_unix_ns": time.time_ns(), "files": [
        {"path": p.name, "bytes": p.stat().st_size, "sha256": digest(p.read_bytes())}
        for p in sorted(directory.iterdir()) if p.is_file()]}
    common.save(directory / name, freeze)
    return digest((directory / name).read_bytes())


def select(args):
    began = time.monotonic()
    root, fits_dir, out = args.data_dir.resolve(), args.fits_dir.resolve(), args.out.resolve()
    common, binary = load_tools(root)
    grid = load_grid(fits_dir)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    common.save(out / "START.json", {"created_unix_ns": time.time_ns(),
        "protocol_sha256": QUALITY_PROTOCOL_SHA, "runner_sha256": digest(Path(__file__).read_bytes()),
        "binary_sha256": BINARY_SHA, "data_dir": str(root), "fits_dir": str(fits_dir),
        "fixed_grid_terminal": True, "grid": grid, "test_bytes_read_in_this_select": 0})
    read_pinned(root / "training/features.bin", FEATURE_SHA)
    label_bytes = read_pinned(root / "training/labels.u8", TRAIN_LABEL_SHA)
    labels = np.frombuffer(label_bytes, dtype="u1").astype(np.int64)
    if len(labels) != 7494:
        raise ValueError("wrong train-side length")
    fit_mask = np.arange(7494) % 5 != 0
    val_mask = ~fit_mask
    parent_w, parent_b = common.parent_parameters(root / "source/model.bin")
    candidates, logits_by_id, native_runs = [], {}, []
    calibrations = 0

    def score(identifier, raw, metadata):
        head = out / (identifier + ".head")
        common.create(head, raw)
        logits, native = common.native(binary, "score", root / "training/features.bin", head,
                                        out / (identifier + ".logits"), 7494, BINARY_SHA)
        native_runs.append(native)
        w, b = common.head_parameters(raw)
        pw = parent_w if w.shape[1] == 48 else np.concatenate((parent_w, np.zeros_like(parent_w)), axis=1)
        delta = np.concatenate(((w.astype(np.float64) - pw.astype(np.float64)).ravel(),
                                b.astype(np.float64) - parent_b.astype(np.float64)))
        entry = {"candidate_id": identifier, "head_sha256": digest(raw), "head_bytes": len(raw),
                 "fit": common.metrics(logits[fit_mask], labels[fit_mask]),
                 "validation": common.metrics(logits[val_mask], labels[val_mask]),
                 "represented_f32_delta_l2": float(np.linalg.norm(delta)),
                 "changed_represented_f32_coordinates": int(np.count_nonzero(delta)),
                 "native": native, **metadata}
        logits_by_id[identifier] = logits
        candidates.append(entry)
        common.save(out / (identifier + ".metrics.json"), entry)
        return logits, entry

    def evaluate_raw(identifier, raw, metadata, calibrate=True):
        nonlocal calibrations
        logits, base = score(identifier, raw, {**metadata, "calibrated_flag": 0})
        if not calibrate:
            return
        alpha, calibration = common.calibrate(logits[fit_mask], labels[fit_mask])
        calibrations += 1
        if calibration["updates"] != 64 or calibration["evaluations"] != 68:
            raise ValueError("calibration protocol changed")
        calibrated_raw = common.calibrated_head(raw, alpha)
        cal_logits, cal_entry = score(identifier + "_cal", calibrated_raw,
            {**metadata, "calibrated_flag": 1, "alpha": alpha, "alpha_hex": alpha.hex(),
             "calibration": calibration})
        # This diagnostic is additional data; write separately after immutable metrics.
        common.save(out / (identifier + ".calibration_machine_error.json"), {
            "max_abs_actual_vs_scaled_logit": float(np.max(np.abs(cal_logits.astype(np.float64) - alpha * logits.astype(np.float64))))})

    evaluate_raw("parent_raw", common.head_bytes(parent_w, parent_b),
                 {"family": "parent", "method": "parent", "lambda_index": -1,
                  "solver_converged": False, "parent_baseline": True, "historical_comparator": False})
    for family, li, method in itertools.product(FAMILIES, range(3), METHODS):
        identifier = f"{family}_{method}_l{li}"
        item, record = grid[identifier], grid[identifier]["record"]
        if record["status"] == "failed" or not record["actual_head"].get("materialized"):
            continue
        raw = read_pinned(Path(item["directory"]) / (identifier + ".head"), record["actual_head"]["head_sha256"])
        evaluate_raw(identifier, raw, {"family": family, "method": method, "lambda_index": li,
            "lambda": record["lambda"], "solver_converged": record["status"] == "converged",
            "solver_gradient_max": record["gradient_max"], "parent_baseline": False,
            "historical_comparator": False})
    for identifier, item in HISTORICAL.items():
        raw = read_pinned(root / "fit_001" / item["head"], item["sha256"])
        evaluate_raw(identifier, raw, {"family": item["family"], "method": "historical_ce",
            "lambda_index": -1, "solver_converged": False, "parent_baseline": False,
            "historical_comparator": True}, calibrate=False)
    selection, converged_selection = {}, {}
    parent = next(c for c in candidates if c["candidate_id"] == "parent_raw")

    def order(c):
        return (c["validation"]["nll"], -c["validation"]["correct"], c["lambda_index"],
                c["calibrated_flag"], c["candidate_id"])

    def choose(pool):
        winner = min(pool, key=order)
        return {"winner": winner["candidate_id"], "head_sha256": winner["head_sha256"],
                "pool_size": len(pool), "solver_converged": winner["solver_converged"],
                "parent_baseline": winner["parent_baseline"], "validation": winner["validation"],
                "raw_parent_improvement_condition": bool(winner["validation"]["nll"] < parent["validation"]["nll"]
                    and winner["validation"]["correct"] >= parent["validation"]["correct"])}
    for family, method in itertools.product(FAMILIES, METHODS):
        pool = [c for c in candidates if c["parent_baseline"] or
                (not c["historical_comparator"] and c["family"] == family and c["method"] == method)]
        selection[family + "_" + method] = choose(pool)
        converged_selection[family + "_" + method] = choose([c for c in pool if c["parent_baseline"] or c["solver_converged"]])
    raw_ids = [c["candidate_id"] for c in candidates if not c["parent_baseline"]
               and not c["historical_comparator"] and c["calibrated_flag"] == 0]
    required = {"parent_raw", "parent_raw_cal", *HISTORICAL, *raw_ids}
    required.update(c["winner"] for c in selection.values())
    required.update(c["winner"] for c in converged_selection.values())
    if len(required) > 34:
        raise ValueError("predeclared final panel size exceeded")
    paired = []
    for family, li in itertools.product(FAMILIES, range(3)):
        for left_method, right_method in itertools.combinations(METHODS, 2):
            left, right = f"{family}_{left_method}_l{li}", f"{family}_{right_method}_l{li}"
            if left not in logits_by_id or right not in logits_by_id:
                paired.append({"left": left, "right": right, "available": False})
                continue
            a, b = grid[left]["record"], grid[right]["record"]
            left_values = np.frombuffer((out / (left + ".head")).read_bytes(), dtype="<f4", offset=12)
            right_values = np.frombuffer((out / (right + ".head")).read_bytes(), dtype="<f4", offset=12)
            left_theta = np.fromfile(Path(grid[left]["directory"]) / (left + ".theta.f64"), dtype="<f8")
            right_theta = np.fromfile(Path(grid[right]["directory"]) / (right + ".theta.f64"), dtype="<f8")
            record = {"left": left, "right": right, "available": True,
                "both_raw_solvers_converged": a["status"] == b["status"] == "converged",
                "objective_difference_right_minus_left": b["objective"] - a["objective"],
                "physical_f32_different_words": int(np.count_nonzero(left_values.view("<u4") != right_values.view("<u4"))),
                "physical_f32_max_absolute_difference": float(np.max(np.abs(left_values.astype(np.float64) - right_values.astype(np.float64)))),
                "theta_f64_max_absolute_difference": float(np.max(np.abs(left_theta - right_theta))),
                "fit": pair_record(left, right, logits_by_id[left][fit_mask], logits_by_id[right][fit_mask], labels[fit_mask]),
                "validation": pair_record(left, right, logits_by_id[left][val_mask], logits_by_id[right][val_mask], labels[val_mask])}
            paired.append(record)
    summary = {"status": "selection_frozen", "fixed_grid_terminal": True, "terminal_fits": 18,
        "primary_selection": selection, "converged_only_selection": converged_selection,
        "candidates": candidates, "evaluation_ids": sorted(required), "grid": grid,
        "same_lambda_raw_pairs": paired, "calibrations": calibrations,
        "native_cached_head_rows": 7494 * len(native_runs), "new_model_forward_calls": 0,
        "test_bytes_read_in_this_select": 0, "validation_rows": 1499, "fit_rows": 5995,
        "protocol_sha256": QUALITY_PROTOCOL_SHA, "runner_sha256": digest(Path(__file__).read_bytes()),
        "wall_seconds": time.monotonic() - began}
    common.save(out / "SELECTION.json", summary)
    freeze_sha = seal_directory(common, out, "FROZEN_SELECTION.json")
    print(json.dumps({"status": summary["status"], "freeze_sha256": freeze_sha,
        "selection_dir": str(out), "evaluation_id_count": len(required),
        "primary_selection": {k: v["winner"] for k, v in selection.items()},
        "converged_only_selection": {k: v["winner"] for k, v in converged_selection.items()}}), flush=True)


def evaluate(args):
    began = time.monotonic()
    root, selected, out = args.data_dir.resolve(), args.selection_dir.resolve(), args.out.resolve()
    common, binary = load_tools(root)
    verify_seal(selected, "FROZEN_SELECTION.json", args.expected_freeze_sha)
    selection = json.loads((selected / "SELECTION.json").read_text())
    if (selection["status"] != "selection_frozen" or selection["terminal_fits"] != 18
        or selection["protocol_sha256"] != QUALITY_PROTOCOL_SHA
        or selection["runner_sha256"] != digest(Path(__file__).read_bytes())):
        raise ValueError("invalid frozen selection or changed quality source")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    # This entry's first test-byte read is after the exact frozen panel checks.
    train_raw = read_pinned(root / "training/inputs.bin", TRAIN_INPUT_SHA)
    train_labels = np.frombuffer(read_pinned(root / "training/labels.u8", TRAIN_LABEL_SHA), dtype="u1").astype(np.int64)
    test_raw = read_pinned(root / "public_test/inputs.bin", TEST_INPUT_SHA)
    test_labels = np.frombuffer(read_pinned(root / "public_test/labels.u8", TEST_LABEL_SHA), dtype="u1").astype(np.int64)
    if len(train_labels) != 7494 or len(test_labels) != 3498 or len(test_raw) != 55980:
        raise ValueError("unexpected final panel inputs")
    fit_mask = np.arange(7494) % 5 != 0
    entries = {c["candidate_id"]: c for c in selection["candidates"]}
    results, by_hash, logits_by_id, native_runs = {}, {}, {}, []
    parent_model = read_pinned(root / "source/model.bin", MODEL_SHA)
    for identifier in selection["evaluation_ids"]:
        entry = entries[identifier]
        head = selected / (identifier + ".head")
        raw = read_pinned(head, entry["head_sha256"])
        if entry["head_sha256"] in by_hash:
            previous = by_hash[entry["head_sha256"]]
            results[identifier] = {**results[previous], "candidate_id": identifier,
                                   "solver_converged": entry["solver_converged"],
                                   "calibrated_flag": entry["calibrated_flag"],
                                   "identical_head_reused_from": previous}
            logits_by_id[identifier] = logits_by_id[previous]
            continue
        train_logits, train_native = common.native(binary, "full", root / "training/inputs.bin", head,
            out / (identifier + ".train.logits"), 7494, BINARY_SHA)
        cached = common.read_logits(selected / (identifier + ".logits"), 7494)
        if not np.array_equal(train_logits.view("<u4"), cached.view("<u4")):
            raise ValueError("native full/cache bit disagreement: " + identifier)
        test_logits, test_native = common.native(binary, "full", root / "public_test/inputs.bin", head,
            out / (identifier + ".test.logits"), 3498, BINARY_SHA)
        for native in (train_native, test_native):
            if not native["native"]["event_parity"] or not native["native"]["non_readout_unchanged"]:
                raise ValueError("native state/event parity failed")
        native_runs.extend((train_native, test_native))
        w, b = common.head_parameters(raw)
        model = parent_model[:8704] + np.asarray(w[:, :48], dtype="<f4", order="C").tobytes() + np.asarray(b, dtype="<f4").tobytes()
        if len(model) != 10664 or model[:8704] != parent_model[:8704] or digest(model) != test_native["native"]["physical_model_sha256"]:
            raise ValueError("materialized model identity failed")
        common.create(out / (identifier + ".hcsnpd01.bin"), model)
        if w.shape[1] == 96:
            common.create(out / (identifier + ".q_weights.f32"), np.asarray(w[:, 48:], dtype="<f4", order="C").tobytes())
        record = {"candidate_id": identifier, "head_sha256": entry["head_sha256"],
            "solver_converged": entry["solver_converged"], "calibrated_flag": entry["calibrated_flag"],
            "structural_extension": w.shape[1] == 96, "full_cached_bit_parity": True,
            "fit": common.metrics(train_logits[fit_mask], train_labels[fit_mask]),
            "validation": common.metrics(train_logits[~fit_mask], train_labels[~fit_mask]),
            "public_test": common.metrics(test_logits, test_labels),
            "train_native": train_native, "test_native": test_native}
        if identifier in HISTORICAL and record["public_test"]["correct"] != HISTORICAL[identifier]["correct"]:
            raise ValueError("unchanged historical CE does not reproduce original count")
        results[identifier] = record
        by_hash[entry["head_sha256"]] = identifier
        logits_by_id[identifier] = test_logits
        common.save(out / (identifier + ".result.json"), record)
        print(json.dumps({"identifier": identifier, "correct": record["public_test"]["correct"],
                          "nll": record["public_test"]["nll"]}), flush=True)
    for identifier, historical in HISTORICAL.items():
        if results[identifier]["public_test"]["correct"] != historical["correct"]:
            raise ValueError("historical CE count mismatch, including any identical-head alias")
    raw_pairs = []
    for family, li in itertools.product(FAMILIES, range(3)):
        for lm, rm in itertools.combinations(METHODS, 2):
            left, right = f"{family}_{lm}_l{li}", f"{family}_{rm}_l{li}"
            if left in logits_by_id and right in logits_by_id:
                pair = pair_record(left, right, logits_by_id[left], logits_by_id[right], test_labels)
                pair["both_raw_solvers_converged"] = entries[left]["solver_converged"] and entries[right]["solver_converged"]
                raw_pairs.append(pair)
    comparisons = []
    for identifier in selection["evaluation_ids"]:
        family = entries[identifier]["family"]
        reference_ids = ["parent_raw"]
        if family in FAMILIES:
            reference_ids.append("historical_" + family + "_ce")
        for reference in reference_ids:
            if identifier != reference:
                comparisons.append(pair_record(reference, identifier, logits_by_id[reference], logits_by_id[identifier], test_labels))
    summary = {"status": "completed_fixed_public_test_regression",
        "public_test_historically_observed": True,
        "pre_protocol_test_source_hash_read_disclosed": True,
        "selection_freeze_sha256": args.expected_freeze_sha,
        "primary_selection": selection["primary_selection"],
        "converged_only_selection": selection["converged_only_selection"],
        "results": results, "same_lambda_raw_pairs": raw_pairs,
        "parent_and_historical_comparisons": comparisons,
        "unique_evaluated_heads": len(by_hash), "identity_count": len(selection["evaluation_ids"]),
        "full_native_forwards": sum(r["native"]["full_forwards"] for r in native_runs),
        "additional_calibrations": 0, "backward_calls": 0, "production_modified": False,
        "wall_seconds": time.monotonic() - began, "protocol_sha256": QUALITY_PROTOCOL_SHA,
        "runner_sha256": digest(Path(__file__).read_bytes())}
    common.save(out / "RESULT.json", summary)
    freeze_sha = seal_directory(common, out, "SEALED.json")
    print(json.dumps({"status": summary["status"], "result_sha256": digest((out / "RESULT.json").read_bytes()),
                      "seal_sha256": freeze_sha, "unique_heads": len(by_hash)}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sel = sub.add_parser("select")
    sel.add_argument("--data-dir", required=True, type=Path)
    sel.add_argument("--fits-dir", required=True, type=Path)
    sel.add_argument("--out", required=True, type=Path)
    eva = sub.add_parser("evaluate")
    eva.add_argument("--data-dir", required=True, type=Path)
    eva.add_argument("--selection-dir", required=True, type=Path)
    eva.add_argument("--out", required=True, type=Path)
    eva.add_argument("--expected-freeze-sha", required=True)
    args = parser.parse_args()
    (select if args.action == "select" else evaluate)(args)
