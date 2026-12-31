"""Read the fixed historical feature panel through the qualified 2x28 loader.

Inputs are read only. Output is a new report, never a Stem action, Owner
payload, selected replacement, online state, or automatic adoption.
"""
import argparse
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import zipfile
import numpy as np

VERSION = "a053.readonly-history-field-consumer.v1"
ROOT = Path(__file__).resolve().parent
PIN = {
    "task_archive": (1369222, "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"),
    "field_archive": (1942, "715d0f2205d4563596202eb7e10667c95bdd277aba9616e67c0e40e00ea138e0"),
    "selection": (1270, "4c7b68549d470686cdc6c4c0a9210dd1bace41ddf3206f11a06a8870b3539126"),
    "binding": (1958, "ce5ba4ceb72839a8f5d4a23d56f3ed9c45bb6e076b3a0a81fbe723c91fda3216"),
    "loader": (11371, "ee52d3dd55e832c33a64249d609e0f2a1596efbcf435a9468551bf96d9bb48c1"),
    "reference_plain": (2417078, "9e4c908d02ff4025b078e23309c83935140e870419cf1771de09e52298e4f0b1"),
    "reference_gzip": (377260, "983a5fa91e179ef9244f9c80f70d697d27d84216f4558c4b4ee20d7c57a66561"),
    "heldout_member": (955493, "7ffee9fb8b6c34433463f349540976c58af7e8ed6c09539ea59fcdfd41ea0cf4"),
}
FEATURE_SHA256 = "10744d9064dc51590bc06e8a1f371dd3a5f6b077bd9379789fea2750e9c5eeff"
EXTRAS = ("unknown_bayes", "clock_gate", "majority", "last")
SCENARIOS = ("static_iid", "markov_iid", "forced_iid",
             "static_long_shift", "markov_high_hazard", "double_switch")


class ConsumptionError(ValueError):
    pass


def require(condition, message):
    if not bool(condition):
        raise ConsumptionError(message)


def digest(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def read_original(path, allowed):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "ordinary input file required")
    require(path.stat().st_size in {item[0] for item in allowed}, "unsupported input length")
    with path.open("rb") as handle:
        raw = handle.read(max(item[0] for item in allowed) + 1)
    require(digest(raw) in allowed, "unsupported original input identity")
    return raw


def decode_reference(raw):
    identity = digest(raw)
    require(identity in (PIN["reference_plain"], PIN["reference_gzip"]),
            "unsupported reference identity before decoding")
    if identity == PIN["reference_gzip"]:
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as handle:
            raw = handle.read(PIN["reference_plain"][0] + 1)
    require(digest(raw) == PIN["reference_plain"], "original reference bytes")
    reference = json.loads(raw)
    require(reference["schema"] == "a053.v36.heldout-row-readouts"
            and reference["representation"] == "hcsn"
            and reference["row_count"] == 1536
            and reference["independent_pairs"] == 768
            and len(reference["rows"]) == 1536, "fixed historical reference contract")
    return reference


def stored_features(raw, reference):
    require(digest(raw) == PIN["task_archive"], "task archive identity before decoding")
    member = "results/HELDOUT_EPISODES.jsonl.gz"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(archive.namelist().count(member) == 1, "one retained heldout member")
        compressed = archive.read(member)
    require(digest(compressed) == PIN["heldout_member"], "original heldout component")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as handle:
        decoded = handle.read(32 * 1024**2 + 1)
    require(len(decoded) <= 32 * 1024**2, "bounded retained record decoding")
    records = [json.loads(line) for line in decoded.splitlines()]
    require(len(records) == len({row["row_id"] for row in records}) == 1536,
            "1536 distinct original rows")
    metadata = ("row_id", "scenario", "seed", "pair", "mirror")
    for index, (row, old) in enumerate(zip(records, reference["rows"])):
        scenario_index, within = divmod(index, 256)
        pair, side = divmod(within, 2)
        seed = 14010000 + scenario_index * 100000 + pair
        require(row["split"] == "heldout" and row["scenario"] == SCENARIOS[scenario_index]
                and row["seed"] == seed and row["pair"] == pair
                and row["mirror"] == (1 if side == 0 else -1)
                and row["row_id"] == 2 * seed + side, "original ordered row identity")
        require(old["row_index"] == index
                and all(row[key] == old[key] for key in metadata), "reference correspondence")
    core = np.asarray([row["features"]["hcsn"] for row in records], dtype="<f8")
    extra = np.asarray([[row["scores"][name] for name in EXTRAS]
                        for row in records], dtype="<f8")
    require(core.shape == (1536, 24) and extra.shape == (1536, 4),
            "stored feature dimensions")
    values = np.column_stack((core, extra))
    require(values.shape == (1536, 28) and np.isfinite(values).all()
            and hashlib.sha256(values.tobytes()).hexdigest() == FEATURE_SHA256,
            "exact qualified stored feature bytes")
    return records, values


def load_fixed_module(path, source_raw):
    require(digest(source_raw) == PIN["loader"], "qualified loader source identity")
    name = "_a053_readonly_history_consumer_loader_v1"
    require(name not in sys.modules, "one consumption per process")
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "loader module specification")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        # Execute only the verified buffer, not a second file read.
        exec(compile(source_raw, str(path), "exec"), module.__dict__)
        require(read_original(path, (PIN["loader"],)) == source_raw,
                "loader source remained unchanged through import")
        require(module.runtime_fingerprint()["implementation_sha256"] == PIN["loader"][1],
                "loaded source binding remains the qualified implementation")
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-archive", type=Path, required=True)
    parser.add_argument("--field-archive", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--reference-rows", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(args.output.parent.is_dir(), "output parent must already exist")
    require(not args.output.exists() and not args.output.is_symlink(),
            "output must be new; no implicit retry or overwrite")
    paths = {"task_archive": args.task_archive, "field_archive": args.field_archive,
             "selection": args.selection, "reference": args.reference_rows,
             "binding": ROOT / "BINDING_V1.json", "loader": ROOT / "history_readout.py"}
    allowed = {name: (PIN[name],) for name in paths if name != "reference"}
    allowed["reference"] = (PIN["reference_plain"], PIN["reference_gzip"])
    originals = {name: read_original(path, allowed[name]) for name, path in paths.items()}
    before = {name: digest(raw) for name, raw in originals.items()}
    own_source = Path(__file__).read_bytes()
    require(len(own_source) <= 131072, "bounded consumer source")
    reference = decode_reference(originals["reference"])
    records, features = stored_features(originals["task_archive"], reference)
    module = load_fixed_module(paths["loader"], originals["loader"])
    field = module.load_readout(originals["field_archive"], originals["selection"],
                                originals["binding"])
    batch = module.bind_features(features, originals["binding"])
    result = field.readout(batch)
    expected_scores = np.asarray([row["observed_score"] for row in reference["rows"]],
                                 dtype="<f8")
    expected_predictions = np.asarray([row["prediction"] for row in reference["rows"]],
                                      dtype="i1")
    require(result["scores"].dtype.str == "<f8"
            and result["scores"].shape == (1536,)
            and result["scores"].tobytes() == expected_scores.tobytes(),
            "all original F64 score bytes must match")
    require(result["predictions"].shape == (1536,)
            and result["predictions"].tobytes() == expected_predictions.tobytes(),
            "all original predictions must match")
    require(result["online_history_generated"] is False
            and result["automatic_adoption"] is False
            and result["schema"] == "a053.binary-margin-minus-plus.v1",
            "standalone historical binary result only")
    for name, path in paths.items():
        require(read_original(path, (before[name],)) == originals[name],
                "input changed during consumption: " + name)
    require(Path(__file__).read_bytes() == own_source, "consumer source changed")
    rows = [
        {"row_id": row["row_id"], "scenario": row["scenario"], "seed": row["seed"],
         "pair": row["pair"], "mirror": row["mirror"],
         "score": float(result["scores"][index]),
         "prediction_minus_plus": int(result["predictions"][index])}
        for index, row in enumerate(records)
    ]
    output = {
        "schema": "a053.readonly-history-field-consumption.v1",
        "consumer_version": VERSION,
        "consumer_source_sha256": hashlib.sha256(own_source).hexdigest(),
        "source_binding_is_execution_attestation": False,
        "field_identity": field.identity, "runtime_binding": field.runtime_binding,
        "feature_identity": batch.identity,
        "feature_bytes_sha256": FEATURE_SHA256,
        "reference_schema": reference["schema"],
        "reference_score_bits_match": True, "reference_predictions_match": True,
        "reference_scope": "known historical records only",
        "row_count": 1536, "independent_historical_pairs": 768,
        "numerical_readout_calls": 1, "new_trajectories": 0, "new_seeds": 0,
        "observer_calls": 0, "Stem_steps": 0, "Owner_calls": 0,
        "training_calls": 0, "solver_calls": 0, "selection_changed": False,
        "online_state_generated": False, "automatic_adoption": False,
        "population_risk_guarantee": False, "new_unseen_evidence": False,
        "class_labels_are_Stem_actions": False, "accuracy_computed": False,
        "score_semantics": "binary margin; not an asserted true posterior",
        "inputs": {name: {"path": str(paths[name]), "bytes": item[0],
                          "sha256": item[1]} for name, item in before.items()},
        "original_inputs_unchanged": True,
        "scores_f64le_hex": result["scores"].tobytes().hex(),
        "predictions_i8_hex": result["predictions"].tobytes().hex(),
        "rows": rows,
    }
    encoded = (json.dumps(output, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":")) + "\n").encode()
    require(len(encoded) <= 8 * 1024**2, "bounded output artifact")
    with args.output.open("xb") as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({"output": str(args.output), "bytes": len(encoded),
                      "sha256": hashlib.sha256(encoded).hexdigest(),
                      "rows": 1536, "reference_match": True,
                      "automatic_adoption": False}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(json.dumps({"schema": "a053.readonly-history-field-consumption.failure.v1",
                          "type": type(error).__name__, "error": str(error),
                          "automatic_retry": False, "automatic_adoption": False}),
              file=sys.stderr, flush=True)
        raise SystemExit(1)
