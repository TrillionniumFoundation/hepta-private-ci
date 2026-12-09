"""Compare frozen head arithmetic without opening any evaluation target law."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import tarfile

import numpy as np


PARENT_SHA = "fea5d7d7bfff367fa574e3b19d835428c1cebbd8a0bdc75fb60e50a03f71ba4c"
NEW_SOURCE_SHA = "99ff7d71a5cf0f1f28777bc14f254f9a41e31209e01f364f09935ce4810ee5a3"
MEMBERS = {
    "fit/CONTEXTS.json": "e9a527d5227518fe5702dd7f571430af67bff05d34d47d18092a6da68b05be74",
    "fit/FOLDS.json": "6197cdf82aade7396bd1c4d756f9ca1164175b4ed8b7861132a8c97130bb9351",
    "fit/MODELS.json": "f8ea6f4eb42a32223fee57d56d42fdf1c8490bff6e8a50a5cab798a5be4038d7",
    "fit/PREDICTIONS.json": "2db74c03218e61df6f8178b1af200ddbf592397a93916e681472450f603cd0d8",
    "source/d410_head.py": "9a59ee2b669906f92ef6430a92e63b5451bb8792b8dc4e361029bc2b22c02952",
}


def sha(value):
    return hashlib.sha256(value).hexdigest()


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    imported = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(imported)
    return imported


def sparse_counts(active, counts):
    return {str(k): int(v) for k, v in zip(active, counts, strict=True) if v}


def distance(left, right):
    keys = set(left) | set(right)
    changes = {k: left.get(k, 0) - right.get(k, 0) for k in keys}
    return {
        "different_atoms": sum(v != 0 for v in changes.values()),
        "maximum_count_difference": max(map(abs, changes.values()), default=0),
        "total_variation": sum(map(abs, changes.values())) / (2 * (1 << 48)),
        "count_differences": {k: v for k, v in changes.items() if v},
    }


def run(archive, new_source, output):
    output.mkdir(exist_ok=False)
    require_sha = sha(archive.read_bytes())
    assert require_sha == PARENT_SHA
    assert sha(new_source.read_bytes()) == NEW_SOURCE_SHA
    source = output / "allowed-inputs"
    source.mkdir()
    payloads = {}
    with tarfile.open(archive) as bundle:
        for name, expected in MEMBERS.items():
            item = bundle.getmember(name)
            assert item.isfile()
            value = bundle.extractfile(item).read()
            assert sha(value) == expected
            target = source / name
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(value)
            if name.endswith(".json"):
                payloads[name] = json.loads(value)
    # Only the five public head/context/reference members above are extracted.
    # No POSTERIOR, targets, DEV coefficients, or media targets are opened.
    old = module(source / "source/d410_head.py", "original_head")
    new = module(new_source, "new_head")
    contexts = payloads["fit/CONTEXTS.json"]
    models = {r["fold"]: r["model"] for r in payloads["fit/MODELS.json"] if r["codebook"] == "train"}
    recorded = {(r["index"], r["arm"]): r for r in payloads["fit/PREDICTIONS.json"] if r["codebook"] == "train"}
    comparisons, differences, margins = 0, [], []
    for fold in payloads["fit/FOLDS.json"]:
        model = models[fold["fold"]]
        active = model["active"]
        for index in fold["test"]:
            row = contexts[index]
            reference = old.predict(model, row["context"], row["mask"])
            # p0 and p1 do not depend on gram. Identity makes the diagnostic
            # independent of target media without changing those endpoints.
            current = new.predict(model, row["context"], row["mask"], np.eye(len(active)))
            z = (old.features(row["context"], row["mask"]) - model["center"]) / model["scale"]
            y = z @ np.asarray(model["weights"]) + model["intercept"]
            order = np.argsort(y[:len(active)], kind="stable")
            margins.append({"index": index, "fold": fold["fold"], "winner": active[int(order[0])],
                            "runner_up": active[int(order[1])],
                            "winner_margin": float(y[order[1]] - y[order[0]]),
                            "smallest_scores_hex": [float(y[j]).hex() for j in order[:4]],
                            "smallest_score_atoms": [active[int(j)] for j in order[:4]]})
            for name, parameter in (("learned_distribution", "p0"), ("learned_atom", "p1")):
                original_counts = sparse_counts(active, reference[name])
                current_counts = sparse_counts(active, new.table48(current[parameter]))
                retained_counts = recorded[index, name]["counts"]
                comparisons += 1
                if current_counts != retained_counts or current_counts != original_counts:
                    differences.append({"index": index, "fold": fold["fold"], "arm": name,
                                        "new_vs_original": distance(current_counts, original_counts),
                                        "new_vs_retained": distance(current_counts, retained_counts),
                                        "original_vs_retained": distance(original_counts, retained_counts),
                                        "current_counts": current_counts, "retained_counts": retained_counts})
    assert comparisons == 820 and len(margins) == 410
    config = np.__config__.show(mode="dicts")
    blas = config.get("Build Dependencies", {}).get("blas", {})
    result = {
        "schema": "hepta.frozen-head.portability-diagnosis.v1",
        "purpose": "Arithmetic diagnosis; no target access, selection, fitting, scoring or new media emission",
        "archive_sha256": require_sha, "members_read": MEMBERS,
        "source_sha256": sha(Path(__file__).read_bytes()),
        "new_head_source_sha256": sha(new_source.read_bytes()),
        "python": platform.python_version(), "numpy": np.__version__, "machine": platform.machine(),
        "blas": {k: blas.get(k) for k in ("name", "version", "openblas configuration")},
        "comparisons": comparisons, "contexts": len(margins),
        "new_original_mismatches": sum(r["new_vs_original"]["different_atoms"] > 0 for r in differences),
        "new_retained_mismatches": sum(r["new_vs_retained"]["different_atoms"] > 0 for r in differences),
        "original_retained_mismatches": sum(r["original_vs_retained"]["different_atoms"] > 0 for r in differences),
        "atom_endpoint_mismatches": sum(r["arm"] == "learned_atom" for r in differences),
        "max_total_variation_new_retained": max((r["new_vs_retained"]["total_variation"] for r in differences), default=0),
        "all_mismatches": differences, "winner_margins": margins,
        "test_target_laws_opened": 0, "optimizer_updates": 0, "neural_calls": 0,
        "acceptance_tolerance_changed": False,
    }
    write(output / "RESULTS.json", result)
    print(json.dumps({k: v for k, v in result.items() if k not in ("winner_margins", "all_mismatches", "members_read")}), flush=True)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("new_source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.archive, args.new_source, args.output)
