"""Read saved metrics once; no scorer, model, leaf law, targets, or RNG imports."""
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import sys
import traceback

HERE = Path(__file__).resolve().parent
OUT = HERE / "result_v1"
COLS = ("ce5", "quality", "macs", "return", "text_correct", "pixel_error")
SEEDS = ("7103", "8207", "9301")
CHECKS = []


def require(ok, name):
    CHECKS.append({"name": name, "passed": bool(ok)})
    if not ok:
        raise ValueError(name)


def dump(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def identity(path):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode), "regular:" + path.name)
    b = path.read_bytes()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}, b


def same(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return a.hex() == b.hex()
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def moments(values):
    n = len(values)
    return {"mean": math.fsum(values) / n, "minimum": min(values), "maximum": max(values),
            "positive": sum(x > 0 for x in values), "negative": sum(x < 0 for x in values),
            "zero": sum(x == 0 for x in values)}


def rows_csv(name, rows):
    keys = list(rows[0]) if rows else ["empty"]
    with (OUT / name).open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        f.flush()
        os.fsync(f.fileno())


def main():
    require(sys.flags.isolated == 1 and sys.flags.dont_write_bytecode == 1 and
            sys.flags.optimize == 0 and __debug__, "python_launch_flags")
    pins_before, pins_bytes = identity(HERE / "INPUT_PINS.json")
    spec = json.loads(pins_bytes)
    require(not OUT.exists(), "fresh_output")
    OUT.mkdir()
    before, raw = {}, {}
    for key, pin in spec["files"].items():
        got, data = identity(Path(pin["path"]))
        require(got == {"bytes": pin["bytes"], "sha256": pin["sha256"]}, "input_pin:" + key)
        before[key], raw[key] = got, data
    self_before, _ = identity(Path(__file__).resolve())
    executable = Path(sys.executable).resolve()
    exe_before, _ = identity(executable)
    require(exe_before == spec["python_binary"], "python_binary_identity")
    import numpy as np
    require(np.__version__ == "2.3.5", "numpy_version")
    numpy_before, _ = identity(Path(np.__file__).resolve())
    require("torch" not in sys.modules, "no_torch_import")
    manifest = json.loads(raw["score/MANIFEST.json"])
    require(manifest["complete"] is True, "saved_manifest_complete")
    require(set(manifest["members"]) == {k[6:] for k in raw if k.startswith("score/")}
            - {"MANIFEST.json"}, "saved_manifest_members")
    for name, pin in manifest["members"].items():
        require(pin == before["score/" + name], "saved_member:" + name)
    require(raw["score/BEFORE.json"] == raw["score/AFTER.json"], "original_before_after_bytes_equal")
    result = json.loads(raw["score/SCORE_RESULT.json"])
    require(result["complete"] is True and result["model_forward_calls"] == 0 and
            result["optimizer_updates"] == 0 and result["columns"] == list(COLS),
            "saved_score_scope")
    # The only NPZ decoding in this program. All further arithmetic uses saved metrics.
    with np.load(io.BytesIO(raw["score/PER_INPUT.npz"]), allow_pickle=False) as archive:
        require(set(archive.files) == {"values", "valid", "id", "label"}, "npz_exact_keys")
        values, valid, ids, labels = [archive[k] for k in ("values", "valid", "id", "label")]
    require(values.shape == (3, 2, 2, 10000, 6) and values.dtype == np.dtype("<f8"),
            "values_shape_dtype")
    require(valid.shape == (3, 2, 2, 10000) and valid.dtype == np.dtype("bool"), "valid_shape_dtype")
    require(ids.dtype == np.dtype("<i8") and np.array_equal(ids, np.arange(2000000, 2010000)),
            "input_id_order")
    require(labels.shape == (10000,) and labels.dtype == np.dtype("<i8") and
            bool(((labels >= 0) & (labels <= 9)).all()), "labels")
    dataset = json.loads(raw["public/DATA_RESULT.json"])
    target_ids = dataset["files"]["targets.npz"]["arrays"]
    require(hashlib.sha256(ids.tobytes()).hexdigest() == target_ids["id"]["payload_sha256"] and
            hashlib.sha256(labels.tobytes()).hexdigest() == target_ids["label"]["payload_sha256"],
            "ids_labels_match_saved_target_identity")
    require(bool(np.isfinite(values[valid]).all()) and bool(np.isnan(values[~valid]).all()),
            "valid_finite_invalid_nan")
    require(bool(valid[:, :, 0].all()), "all_P_rows_available")
    require(valid[:, :, 1].sum(axis=2).tolist() == result["q_available_rows"], "q_available_counts")
    pooled_ok = valid.all(axis=0)
    pooled = np.full((2, 2, 10000, 6), np.nan)
    for arm in range(2):
        for law in range(2):
            for row in np.flatnonzero(pooled_ok[arm, law]):
                for col in range(6):
                    pooled[arm, law, row, col] = math.fsum(float(values[s, arm, law, row, col])
                                                          for s in range(3)) / 3
    sources = {s: (values[k], valid[k]) for k, s in enumerate(SEEDS)}
    sources["pooled"] = (pooled, pooled_ok)
    tables = {n: json.loads(raw["score/" + n + ".json"])
              for n in ("GROUPS", "PAIRS", "CLASSES", "PAIRED_CLASSES")}
    require({n.lower(): len(v) for n, v in tables.items()} == result["counts"], "table_counts")
    for name, table in tables.items():
        seen = set()
        for record in table:
            seed, law, label = record["seed"], ("P", "q52").index(record["law"]), record["label"]
            data, ok = sources[seed]
            selected = list(range(10000)) if label is None else [int(i) for i in np.flatnonzero(labels == label)]
            paired = "arm" not in record
            arm = None if paired else ("baseline", "edited").index(record["arm"])
            key = (seed, law, label, arm)
            require(key not in seen, "unique_key:" + name + ":" + repr(key))
            seen.add(key)
            available = [i for i in selected if ok[0, law, i] and ok[1, law, i]] if paired else [
                i for i in selected if ok[arm, law, i]]
            full = bool(selected) and len(available) == len(selected)
            made = {"seed": seed, "law": record["law"], "label": label,
                    "count": len(selected), "available": len(available), "complete": full}
            if paired:
                metric = None
                if full:
                    metric = {col: moments([float(data[1, law, i, k]) - float(data[0, law, i, k])
                                            for i in selected]) for k, col in enumerate(COLS)}
                made.update(edited_minus_baseline=metric, sign_rule="strict stored F64, no epsilon")
            else:
                means = {col: math.fsum(float(data[arm, law, i, k]) for i in selected) / len(selected)
                         for k, col in enumerate(COLS)} if full else None
                made.update(arm=record["arm"], means=means)
            require(same(made, record), "exact_saved_table:" + name + ":" + repr(key))
    negative, overview, class_rows, missing = [], [], [], []
    for seed, (data, ok) in sources.items():
        for law, law_name in enumerate(("P", "q52")):
            complete = bool((ok[0, law] & ok[1, law]).all())
            if complete:
                for i in range(10000):
                    d = float(data[1, law, i, 0]) - float(data[0, law, i, 0])
                    if d < 0:
                        record = {"seed": seed, "law": law_name, "row_zero_based": i,
                                  "input_id": int(ids[i]), "label": int(labels[i])}
                        for k, col in enumerate(COLS):
                            a, b = float(data[0, law, i, k]), float(data[1, law, i, k])
                            record[col] = {"baseline": a, "edited": b, "delta": b-a,
                                           "baseline_hex": a.hex(), "edited_hex": b.hex(), "delta_hex": (b-a).hex()}
                        negative.append(record)
            pair = next(r for r in tables["PAIRS"] if r["seed"] == seed and r["law"] == law_name)
            item = {"seed": seed, "law": law_name, "count": 10000, "complete": complete,
                    "available": pair["available"], "metrics": pair["edited_minus_baseline"]}
            if complete:
                group = [next(r["means"] for r in tables["GROUPS"] if r["seed"] == seed and
                              r["law"] == law_name and r["arm"] == arm) for arm in ("baseline", "edited")]
                delta = pair["edited_minus_baseline"]
                item.update(baseline=group[0], edited=group[1],
                    logical_macs_saving_percent=-100 * delta["macs"]["mean"] / group[0]["macs"],
                    risk_premium_baseline_from_means=group[0]["return"] - group[0]["ce5"],
                    risk_premium_edited_from_means=group[1]["return"] - group[1]["ce5"],
                    risk_premium_change_from_paired_means=delta["return"]["mean"] - delta["ce5"]["mean"],
                    quality_term=delta["quality"]["mean"],
                    logical_fee_saving=-5e-6 * delta["macs"]["mean"],
                    return_decomposition_residual=delta["return"]["mean"] - (
                        delta["quality"]["mean"] - 5e-6 * delta["macs"]["mean"]))
            overview.append(item)
            for arm, arm_name in enumerate(("baseline", "edited")):
                for i in np.flatnonzero(~ok[arm, law]):
                    missing.append({"seed": seed, "arm": arm_name, "law": law_name,
                                    "row_zero_based": int(i), "input_id": int(ids[i]), "label": int(labels[i])})
    for r in tables["PAIRED_CLASSES"]:
        row = {k: r[k] for k in ("seed", "law", "label", "count", "available", "complete")}
        for col in COLS:
            for stat_name in ("mean", "minimum", "maximum", "positive", "negative", "zero"):
                row[col + "_" + stat_name] = (r["edited_minus_baseline"][col][stat_name]
                                             if r["complete"] else None)
        class_rows.append(row)
    evidence = json.loads(raw["export/7103/BATCH_EVIDENCE.json"])
    require(len(evidence) == 313, "batch_evidence_count")
    expected_q = np.ones(10000, dtype=bool)
    failed_batches = []
    cursor = 0
    for index, batch in enumerate(evidence):
        require(batch["start"] == cursor and batch["stop"] == min(cursor+32, 10000), "batch_cover:" + str(index))
        require(len(batch["evidence"]) == 2, "batch_two_arms:" + str(index))
        for arm, e in enumerate(batch["evidence"]):
            require(e["arm"] == ("baseline", "edited")[arm] and e["c"] == (0, -10)[arm],
                    "batch_fixed_arm:" + str(index) + ":" + str(arm))
            if not e["q_valid"]:
                require(arm == 1, "failed_batch_edited_only")
                expected_q[cursor:batch["stop"]] = False
                failed_batches.append({"batch_index": index, "start": cursor, "stop": batch["stop"],
                    "input_ids": [int(x) for x in ids[cursor:batch["stop"]]],
                    "q_failures": e["q_failures"]})
        cursor = batch["stop"]
    require(cursor == 10000 and np.array_equal(expected_q, valid[0, 1, 1]), "failed_batch_mask_exact")
    summary = {"schema": "hepta.mnist.saved-score-independent-review.v1",
        "scope": "one NPZ decode; saved metric arithmetic only; no scoring/model/RNG/selection",
        "source_publication": spec["source_publication"], "negative_ce_inputs": negative,
        "overview": overview, "q_failed_batches_7103": failed_batches,
        "table_exact_matches": {k: len(v) for k, v in tables.items()},
        "complete_paired_classes": sum(r["complete"] for r in tables["PAIRED_CLASSES"]),
        "class_mean_ce_negative": [r for r in class_rows if r["complete"] and r["ce5_mean"] < 0],
        "class_mean_quality_negative": [dict(seed=r["seed"], law=r["law"], label=r["label"],
                                           mean=r["quality_mean"]) for r in class_rows
                                         if r["complete"] and r["quality_mean"] < 0],
        "original_score_result": result,
        "runtime": {"python": sys.version, "numpy": np.__version__, "executable": exe_before,
                    "numpy_entry": numpy_before, "no_torch_import": "torch" not in sys.modules},
        "numpy_npz_decode_calls": 1, "model_forward_calls": 0, "optimizer_updates": 0}
    dump(OUT / "ANALYSIS.json", summary)
    dump(OUT / "NEGATIVE_CE_INPUTS.json", negative)
    dump(OUT / "Q_FAILURE_BATCHES.json", failed_batches)
    rows_csv("PAIRED_CLASSES.csv", class_rows)
    rows_csv("MISSING_Q_ROWS.csv", missing)
    after = {}
    for key, pin in spec["files"].items():
        got, _ = identity(Path(pin["path"]))
        require(got == before[key], "input_after_equal:" + key)
        after[key] = got
    got_self, _ = identity(Path(__file__).resolve())
    got_exe, _ = identity(executable)
    got_np, _ = identity(Path(np.__file__).resolve())
    got_pins, _ = identity(HERE / "INPUT_PINS.json")
    require((got_self, got_exe, got_np, got_pins) == (self_before, exe_before, numpy_before, pins_before),
            "reader_and_runtime_after_equal")
    require("torch" not in sys.modules, "no_torch_after")
    dump(OUT / "INPUT_IDENTITIES.json", {"before": before, "after": after, "equal": before == after,
                                        "script": self_before, "input_pins": pins_before})
    dump(OUT / "CHECKS.json", CHECKS)
    dump(OUT / "RESULT.json", {"passed": True, "checks": len(CHECKS), "input_files": len(before),
         "table_rows_exact": sum(len(v) for v in tables.values()), "negative_ce_rows": len(negative),
         "q_failed_batches": len(failed_batches), "complete_paired_classes": summary["complete_paired_classes"],
         "model_forward_calls": 0, "score_calls": 0, "npz_decode_calls": 1})
    members = {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
               for p in sorted(OUT.iterdir()) if p.is_file()}
    dump(OUT / "MANIFEST.json", {"complete": True, "members": members})
    print(json.dumps({"passed": True, "checks": len(CHECKS), "saved_table_rows": 264,
                      "negative_ce_rows": len(negative), "q_failed_batches": len(failed_batches)}))


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if OUT.is_dir():
            try:
                dump(OUT / "FIRST_FAILURE.json", {"type": type(error).__name__, "message": str(error),
                                                "checks": CHECKS, "traceback": traceback.format_exc()})
            except Exception:
                pass
        raise
