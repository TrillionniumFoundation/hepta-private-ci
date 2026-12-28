"""Accept R2/R3 evaluation bundles only when their shared F32 RN laws agree."""

import argparse
import hashlib
import json
from pathlib import Path
import re

import numpy as np


TOLERANCE = 2e-12
SEEDS = (1103, 2207, 3301)
FIELDS = ("moment", "conditional_ce", "quality", "utility", "macs", "route_mass")
ROWS = {"mnist_test": 10000, "historical_validation": 359,
        "historical_test": 360, "historical_confirmation": 3823}
LAYOUT = {
    "r2": ("EVALUATION_LAW.npz", "EVALUATION_SUMMARY.json", "original_RN_dynamic"),
    "r3": ("JOINT_LAW.npz", "JOINT_SUMMARY.json", "original_RN_dynamic_F32"),
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verified_file(directory, name, manifest):
    path = directory / name
    expected = manifest["files"][name]
    if path.stat().st_size != expected["bytes"] or digest(path) != expected["sha256"]:
        raise ValueError("Artifact manifest mismatch: " + str(path))
    return path


def read_study(directories, study, dataset, publication_path):
    publication = json.loads(publication_path.read_text())
    publication_hash = digest(publication_path)
    if (publication.get("git_objects_confirmed") is not True
            or publication.get("additional_studies_ready") is not True
            or publication.get("frozen_checkpoint_seeds") != list(SEEDS)
            or publication.get("conditional_iid_family", {}).get("comparison_count") != 21
            or publication.get("conditional_iid_family", {}).get("alpha") != 0.05):
        raise ValueError("Incomplete or different registered publication family")
    for field in ("protocol_commit", "candidate_commit"):
        if not re.fullmatch(r"[0-9a-f]{40}", publication.get(field, "")):
            raise ValueError("Unpublished source or candidate identity")
    law_name, summary_name, baseline = LAYOUT[study]
    groups, input_identity, identities = {seed: [] for seed in SEEDS}, None, []
    for directory in directories:
        manifest = json.loads((directory / "FILE_MANIFEST.json").read_text())
        paths = {name: verified_file(directory, name, manifest)
                 for name in (law_name, summary_name, "DATA_IDENTITY.json")}
        summary = json.loads(paths[summary_name].read_text())
        if (summary["dataset"] != dataset
                or summary["publication_record_sha256"] != publication_hash
                or summary["seed"] not in groups):
            raise ValueError("Mixed dataset, publication or checkpoint")
        if study == "r2":
            if summary["source_bindings"] != publication["source_bindings"]:
                raise ValueError("R2 source binding changed")
        elif (summary["source_sha256"] != publication["joint_evaluation_source_sha256"]
                or summary["joint_source_sha256"] != publication["joint_training_publication"]["source_sha256"]
                or summary["candidate_files"] != publication["joint_training_publication"]["candidate_files"][str(summary["seed"])]):
            raise ValueError("R3 source or candidate binding changed")
        identity = json.loads(paths["DATA_IDENTITY.json"].read_text())["arrays"]
        if dataset == "mnist_test" and set(identity) != {"x", "target", "label", "id", "noise_sigma"}:
            raise ValueError("Missing shared five-array identities")
        if input_identity is not None and identity != input_identity:
            raise ValueError("Input identity differs between registered shards/checkpoints")
        input_identity = identity
        with np.load(paths[law_name], allow_pickle=False) as archive:
            names = archive["names"].tolist()
            if names.count(baseline) != 1 or names != summary["strategies"]:
                raise ValueError("Shared baseline identity/order changed")
            index = names.index(baseline)
            ids = archive["id"].copy()
            if ids.ndim != 1 or ids.dtype.kind not in "iu" or summary["rows"] != len(ids):
                raise ValueError("Malformed row identities/count")
            chunk = {"id": ids}
            for field in FIELDS:
                value = archive[field]
                expected_shape = (len(names), len(ids), 5) if field == "route_mass" else (len(names), len(ids))
                if value.shape != expected_shape or not np.isfinite(value).all():
                    raise ValueError("Malformed/nonfinite law array: " + field)
                chunk[field] = value[index].copy()
        if dataset == "mnist_test" and len(ids) != 10000:
            if (len(ids) != 1000 or int(ids[0]) % 1000
                    or not np.array_equal(ids, np.arange(int(ids[0]), int(ids[0]) + 1000))):
                raise ValueError("Unregistered MNIST shard boundaries")
        groups[summary["seed"]].append(chunk)
        identities.append({"directory": str(directory), "seed": summary["seed"],
                           "files": {name: {"bytes": paths[name].stat().st_size,
                                            "sha256": digest(paths[name])} for name in paths}})
    combined = {}
    for seed, pieces in groups.items():
        if not pieces:
            raise ValueError("Missing registered checkpoint: " + str(seed))
        ids = np.concatenate([piece["id"] for piece in pieces])
        order = np.argsort(ids)
        ids = ids[order]
        if len(ids) != ROWS[dataset] or len(np.unique(ids)) != ROWS[dataset]:
            raise ValueError("Incomplete or duplicate population")
        if dataset == "mnist_test" and not np.array_equal(ids, np.arange(10000)):
            raise ValueError("MNIST population identity changed")
        combined[seed] = {"id": ids, **{field: np.concatenate([piece[field] for piece in pieces], axis=0)[order]
                                       for field in FIELDS}}
    if not all(np.array_equal(combined[SEEDS[0]]["id"], combined[seed]["id"]) for seed in SEEDS):
        raise ValueError("Checkpoint populations differ")
    return combined, input_identity, identities


def compare_field(left, right, ids):
    if left.shape != right.shape or left.shape[0] != len(ids):
        raise ValueError("Law comparison shape mismatch")
    if not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError("Nonfinite law comparison")
    error = np.abs(left - right)
    per_row = error.reshape(len(ids), -1).max(axis=1)
    failures = per_row > TOLERANCE
    return {"maximum_absolute_difference": float(error.max(initial=0.0)),
            "failed_rows": int(failures.sum()),
            "first_failed_row_ids": ids[failures][:16].tolist(),
            "bitwise_array_equal": bool(np.array_equal(left, right)),
            "passed": not bool(failures.any())}


def verify(args):
    left, left_identity, left_artifacts = read_study(args.r2, "r2", args.dataset, args.publication_record)
    right, right_identity, right_artifacts = read_study(args.r3, "r3", args.dataset, args.publication_record)
    if left_identity != right_identity:
        raise ValueError("R2/R3 input arrays differ")
    results = {}
    for seed in SEEDS:
        if not np.array_equal(left[seed]["id"], right[seed]["id"]):
            raise ValueError("R2/R3 population identity mismatch")
        results[str(seed)] = {field: compare_field(left[seed][field], right[seed][field], left[seed]["id"])
                              for field in FIELDS}
    return {"schema": "hepta.ndu.shared-f32-rn-law-parity.v1", "dataset": args.dataset,
            "rows_per_checkpoint": ROWS[args.dataset], "checkpoint_seeds": list(SEEDS),
            "absolute_tolerance": TOLERANCE, "checks": results,
            "passed": all(record["passed"] for fields in results.values() for record in fields.values()),
            "shared_input_array_identities": left_identity,
            "publication_record_sha256": digest(args.publication_record),
            "validator_source_sha256": digest(__file__),
            "source_artifacts": {"r2": left_artifacts, "r3": right_artifacts},
            "actual_rollouts_compared": False,
            "interpretation": "Numerical acceptance of the same F32 generator and hard RN law under shared inputs. Actual streams differ by registration. No new comparison family, candidate selection, significance or generalization claim."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r2", type=Path, action="append", required=True)
    parser.add_argument("--r3", type=Path, action="append", required=True)
    parser.add_argument("--publication-record", type=Path, required=True)
    parser.add_argument("--dataset", choices=tuple(ROWS), default="mnist_test")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "output": str(args.output)}), flush=True)
    if not result["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
