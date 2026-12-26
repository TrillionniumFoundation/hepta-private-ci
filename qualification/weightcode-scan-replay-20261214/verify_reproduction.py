"""Recount collected rows and weights without running a model or update program."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import zipfile

import numpy as np


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(arrays):
    h = hashlib.sha256()
    for key in sorted(arrays):
        a = np.ascontiguousarray(arrays[key])
        h.update(key.encode() + b"\0")
        h.update(a.dtype.str.encode("ascii") + b"\0")
        h.update(",".join(map(str, a.shape)).encode("ascii") + b"\0")
        h.update(a.tobytes(order="C"))
    return h.hexdigest()


def npz(data):
    with np.load(io.BytesIO(data), allow_pickle=False) as f:
        return {key: f[key] for key in f.files}


def counts(labels, base, child):
    if labels.ndim != 2 or base.shape != labels.shape or child.shape != labels.shape:
        raise ValueError("ROW_SHAPE_MISMATCH")
    valid = labels != -1
    if not np.all(valid.any(axis=1)):
        raise ValueError("UNLABELLED_ROW_REFUSED")
    rb = np.all((base == labels) | ~valid, axis=1)
    rc = np.all((child == labels) | ~valid, axis=1)
    return {"n": len(labels), "base_correct": int(rb.sum()), "child_correct": int(rc.sum()),
            "fixed": int((~rb & rc).sum()), "broken": int((rb & ~rc).sum())}, rb, rc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("--base-model", type=Path)
    parser.add_argument("--preparation-only", action="store_true")
    args = parser.parse_args()
    frozen = Path(__file__).resolve().parent
    worker = json.loads((frozen / "WORKER_MANIFEST.json").read_text())
    bindings = json.loads((frozen / "SOURCE_BINDINGS.json").read_text())
    manifest = json.loads((args.artifact_dir / "artifact_manifest.json").read_text())
    archive = (args.artifact_dir / "science_artifacts.zip").read_bytes()
    items = {x["path"]: x for x in manifest["files"]}
    if len(items) != len(manifest["files"]) or "science_artifacts.zip" not in items:
        raise ValueError("DUPLICATE_OR_MISSING_ARTIFACT")
    members = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        infos = z.infolist()
        if sum(i.file_size for i in infos) > 64 * 2**20:
            raise ValueError("ARCHIVE_EXPANSION_LIMIT")
        for info in infos:
            name = info.filename
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or name in members or info.file_size > 32 * 2**20:
                raise ValueError("INVALID_ARCHIVE_MEMBER")
            members[name] = z.read(info)
    if set(items) != set(members) | {"science_artifacts.zip"}:
        raise ValueError("MANIFEST_ARCHIVE_MEMBERSHIP_MISMATCH")
    for name, item in items.items():
        data = archive if name == "science_artifacts.zip" else members[name]
        if sha(data) != item["sha256"] or len(data) != item["bytes"]:
            raise ValueError("ARTIFACT_HASH_MISMATCH:" + name)
        path = args.artifact_dir / name
        if path.is_file() and path.read_bytes() != data:
            raise ValueError("FLAT_ARTIFACT_DIFFERS_FROM_ARCHIVE:" + name)
    submitted = json.loads(members["submitted_source.json"])
    if submitted["payload_sha256"] != worker["payload_sha256"] or submitted["embedded_files"] != worker["files"]:
        raise ValueError("FROZEN_PAYLOAD_BINDING_MISMATCH")
    allowed_source_hashes = {worker["worker_sha256"]}
    plan_path = frozen / "PLAN_RECEIPT.json"
    if plan_path.is_file():
        plan = json.loads(plan_path.read_text())["body"]["result"]
        if plan["intent"]["source_sha256"] != worker["worker_sha256"]:
            raise ValueError("FROZEN_PROVIDER_PLAN_MISMATCH")
        allowed_source_hashes.add(plan["execution_source"]["sha256"])
    if submitted["wrapper_sha256"] not in allowed_source_hashes:
        raise ValueError("EXECUTED_SOURCE_HASH_NOT_BOUND")
    if json.loads(members["SOURCE_BINDINGS.json"]) != bindings:
        raise ValueError("SOURCE_BINDINGS_CHANGED")
    out = {"schema": "weightcode-scan-collection-verification-v1", "artifact_hashes_verified": len(items),
           "payload_binding_verified": True, "executed_source_binding_verified": True,
           "model_forward_executed_by_verifier": False, "program_executed_by_verifier": False,
           "verifier_numpy": np.__version__}
    if args.preparation_only:
        preparation = json.loads(members["preparation.json"])
        if preparation["program_executed"] or preparation["model_forward_executed"]:
            raise ValueError("PREPARATION_ALREADY_EXECUTED_SCIENCE")
        out["preparation_only"] = True
        out["official_import_smoke"] = preparation["official_entry_import_smoke"]
        print(json.dumps(out, indent=2))
        return
    result = json.loads(members["reproduction_result.json"])
    expected = bindings["expected"]
    if args.base_model is None:
        raise ValueError("EXACT_PARENT_FILE_REQUIRED_FOR_INDEPENDENT_CHANGE_COUNT")
    parent_bytes = args.base_model.read_bytes()
    parent_record = next(x for x in bindings["hf"]["files"] if x["path"].endswith("/model.npz"))
    if sha(parent_bytes) != parent_record["sha256"] or len(parent_bytes) != parent_record["bytes"]:
        raise ValueError("PARENT_FILE_MISMATCH")
    parent = npz(parent_bytes)
    child = npz(members["science/child_model.npz"])
    if set(child) != set(parent) or any(child[k].shape != parent[k].shape or child[k].dtype != parent[k].dtype for k in parent):
        raise ValueError("CHILD_LAYOUT_CHANGED")
    identity = {"base_canonical_sha256": canonical(parent), "child_canonical_sha256": canonical(child),
                "changed_scalar_count": sum(int(np.count_nonzero(parent[k] != child[k])) for k in parent),
                "weight_count": sum(int(v.size) for v in parent.values())}
    paired = npz(members["science/paired_predictions.npz"])
    derived = {k.removeprefix("new__"): np.concatenate([paired[k], paired[k.replace("new__", "old__", 1)]], axis=0)
               for k in paired if k.startswith("new__") and k.removeprefix("new__") not in
               {"base_prediction", "child_prediction", "base_correct", "child_correct"}}
    identity["test_canonical_sha256"] = canonical(derived)
    observed = {}
    for part in ("new", "old"):
        observed[part], rb, rc = counts(paired[part + "__y"], paired[part + "__base_prediction"],
                                        paired[part + "__child_prediction"])
        if not np.array_equal(rb, paired[part + "__base_correct"]) or not np.array_equal(rc, paired[part + "__child_correct"]):
            raise ValueError("SAVED_CORRECTNESS_MASK_MISMATCH")
    if any(identity[k] != result["actual"][k] for k in identity) or observed != result["actual"]["counts"]:
        raise ValueError("INDEPENDENT_RECOUNT_DISAGREES")
    checks = {key: value == expected[key] for key, value in identity.items()}
    for part in ("new", "old"):
        for key in ("n", "base_correct", "child_correct"):
            checks[part + "_" + key] = observed[part][key] == expected[part + "_" + key]
    ablations = {}
    for label, names in (("embedding_only", {"tok_emb.weight"}), ("output_only", {"head.weight", "head.bias"})):
        state = result.get("ablations", {}).get(label, {}).get("state")
        if state != "completed":
            ablations[label] = {"state": state, "verified_as_completed": False}
            continue
        ablation = npz(members["science/" + label + "_model.npz"])
        if set(ablation) != set(parent):
            raise ValueError("ABLATION_LAYOUT_MISMATCH")
        for key in parent:
            expected_array = child[key] if key in names else parent[key]
            if ablation[key].dtype != expected_array.dtype or not np.array_equal(ablation[key], expected_array):
                raise ValueError("ABLATION_SUPPORT_MISMATCH")
        predictions = npz(members["science/" + label + "_predictions.npz"])
        recounted = {}
        for part in ("new", "old"):
            recounted[part], _, correct = counts(paired[part + "__y"], paired[part + "__base_prediction"],
                                                 predictions[part + "__prediction"])
            if not np.array_equal(correct, predictions[part + "__correct"]):
                raise ValueError("ABLATION_CORRECTNESS_MASK_MISMATCH")
        reported = result["ablations"][label]
        changed = sum(int(np.count_nonzero(parent[k] != ablation[k])) for k in parent)
        if (canonical(ablation) != reported["canonical_sha256"] or recounted != reported["counts"]
                or changed != reported["changed_scalar_count"]):
            raise ValueError("ABLATION_RECOUNT_DISAGREES")
        ablations[label] = {"state": "completed", "verified_as_completed": True, "counts": recounted,
                            "changed_scalar_count": changed, "canonical_sha256": canonical(ablation)}
    out.update(independent_identity=identity, independent_counts=observed, strict_checks=checks,
               strict_replication_passed=all(checks.values()), ablations=ablations,
               container_hashes_and_canonical_parameter_hashes_distinguished=True)
    (args.artifact_dir / "collection_verification.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
