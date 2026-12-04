"""Prepare disjoint fit/validation and test descriptor manifests; no array reads."""
import sys
from pathlib import Path
import time
from readout_common import checked_json, descriptor_from_metadata, load_plan, sha, write_json

START = time.perf_counter()
ROOT = Path(sys.argv[1])
PLAN_SHA = sys.argv[2]
plan = load_plan(ROOT, PLAN_SHA)
collection = checked_json(plan["inputs"]["collection"])
collected = {r["original"]["path"]: r["original"]["sha256"] for r in collection["rows"]}
for name, pin in plan["inputs"].items():
    if name != "collection":
        assert collected[pin["path"]] == pin["sha256"]
for pin in plan["original_source_contracts"]:
    assert sha(Path(pin["path"]).read_bytes()) == pin["sha256"]
primary = checked_json(plan["inputs"]["primary_result"])
assert primary["scientific_passed"] and len(primary["rows"]) == 144
primary_rows = {(r["seed"], r["arm"], r["mode"], r["split"]): r for r in primary["rows"]}
assert len(primary_rows) == 144

fit = {"schema": "frozen_readout_fit_inputs_v1", "plan_sha256": PLAN_SHA,
       "validation_labels": primary["shared_split_descriptors"]["validation"]["labels"],
       "validation_ids": primary["shared_split_descriptors"]["validation"]["ids"],
       "rows": [], "aliases": []}
test = {"schema": "frozen_readout_test_inputs_v1", "plan_sha256": PLAN_SHA,
        "test_labels": primary["shared_split_descriptors"]["test"]["labels"],
        "test_ids": primary["shared_split_descriptors"]["test"]["ids"], "rows": [], "aliases": []}
logical = []
for seed in plan["seeds"]:
    result_pin = plan["inputs"][f"training_{seed}_result"]
    result = checked_json(result_pin)
    metadata = checked_json(plan["inputs"][f"training_{seed}_metadata"])
    assert result["passed"] and len(result["rows"]) == 24
    worker = Path(result_pin["path"]).parent
    labels = descriptor_from_metadata(metadata, worker, result["shared_fit_keys"]["labels"])
    ids = descriptor_from_metadata(metadata, worker, result["shared_fit_keys"]["ids"])
    assert labels["payload"] == result["shared_fit_identity"]["labels"]
    assert ids["payload"] == result["shared_fit_identity"]["ids"]
    for row in result["rows"]:
        arm, mode = row["arm"], row["mode"]
        assert arm in plan["arms"] and mode in plan["modes"] and row["source_step"] == 0
        key = f"{seed}/{arm}/{mode}"
        assert key == row["key"] and row["passed"]
        val = primary_rows[seed, arm, mode, "validation"]
        held = primary_rows[seed, arm, mode, "test"]
        assert val["passed"] and held["passed"]
        d = row["dimension"]
        assert row["feature_descriptor"]["payload"]["shape"] == [1845, d]
        assert val["feature_descriptor"]["payload"]["shape"] == [275, d]
        assert held["feature_descriptor"]["payload"]["shape"] == [550, d]
        identity = {"key": key, "seed": seed, "arm": arm, "mode": mode, "dimension": d}
        logical.append(identity)
        if arm == "transformer" and mode == "projected32":
            canonical = f"{seed}/{arm}/native"
            native = next(r for r in result["rows"] if r["key"] == canonical)
            assert row["alias_of"] == canonical and row["feature_descriptor"] == native["feature_descriptor"]
            for split, endpoint in (("validation", val), ("test", held)):
                assert endpoint["alias_of"] == canonical + "/" + split
                assert endpoint["feature_descriptor"] == primary_rows[seed, arm, "native", split]["feature_descriptor"]
            alias = {**identity, "alias_of": canonical}
            fit["aliases"].append(alias)
            test["aliases"].append(alias)
        else:
            assert row["alias_of"] is None and val["alias_of"] is None and held["alias_of"] is None
            fit["rows"].append({**identity, "fit_features": row["feature_descriptor"],
                "fit_labels": labels, "fit_ids": ids, "validation_features": val["feature_descriptor"],
                "original_lambda": row["lambda"], "original_head": row["head"],
                "original_validation_scores": val["descriptors"]["scores"]})
            test["rows"].append({**identity, "test_features": held["feature_descriptor"]})

assert len(logical) == 72 and len({r["key"] for r in logical}) == 72
assert len(fit["rows"]) == len(test["rows"]) == 69 and len(fit["aliases"]) == len(test["aliases"]) == 3
assert sorted((r["seed"], r["arm"], r["mode"]) for r in logical) == sorted(
    (seed, arm, mode) for seed in plan["seeds"] for arm in plan["arms"] for mode in plan["modes"])
fit_pin = write_json(ROOT / "fit_inputs.json", fit)
test_pin = write_json(ROOT / "test_inputs.json", test)
receipt = {"schema": "frozen_readout_preparation_v1", "passed": True, "plan_sha256": PLAN_SHA,
           "fit_inputs": fit_pin, "test_inputs": test_pin, "logical_count": 72, "distinct_count": 69,
           "feature_arrays_opened": 0, "encoder_calls": 0, "fit_calls": 0,
           "wall_seconds": time.perf_counter() - START, "input_pins": plan["inputs"]}
pin = write_json(ROOT / "PREPARATION.json", receipt)
print(__import__("json").dumps({"stage": "prepare", "status": "succeeded", "receipt": pin,
                              "wall_seconds": receipt["wall_seconds"]}), flush=True)
