"""Read-only identity inventory of existing teacher logits; no fitting or model."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

EXPECTED = {
    "shared_parent": "4095e7464e7def4124941ec1febfac5b5a6d2fa3359082e801671ce1b6681a98",
    "parent_statistics": "cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc",
    "field": "14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c",
}
LOGITS_SHA = "2308ecd07a0aa6c1ae334c72def1a37999fa12f8a92869f6c8c4ec7adf93028a"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def record(value):
    a = np.asarray(value)
    return {"shape": list(a.shape), "dtype": str(a.dtype),
            "sha256": hashlib.sha256(a.tobytes(order="C")).hexdigest(),
            "bytes": a.nbytes}


def lse_rows(a):
    b = a.astype(np.float64)
    shift = b.max(axis=1)
    return shift + np.log(np.exp(b - shift[:, None]).sum(axis=1))


def run(args):
    started, cpu = time.perf_counter(), time.process_time()
    paths = {key: Path(getattr(args, key)) for key in EXPECTED}
    before = {key: digest(path) for key, path in paths.items()}
    if before != EXPECTED:
        raise ValueError("source identity mismatch")
    with np.load(paths["shared_parent"], allow_pickle=False) as archive:
        old = {k: archive[k] for k in (
            "teacher_logits", "teacher_hidden", "teacher_labels", "prompt", "writable")}
    with np.load(paths["parent_statistics"], allow_pickle=False) as archive:
        current = {k: archive[k] for k in (
            "teacher_hidden", "teacher_selected_logits", "teacher_labels",
            "teacher_label_logits", "teacher_frozen_logmass",
            "teacher_log_partition", "prompt", "writable")}
    with np.load(paths["field"], allow_pickle=False) as archive:
        field = {k: archive[k] for k in ("centers", "labels")}
    z = old["teacher_logits"]
    if z.shape != (33, 50304) or z.dtype != np.dtype("float32"):
        raise ValueError("unexpected complete teacher logits")
    if record(z)["sha256"] != LOGITS_SHA or not np.isfinite(z).all():
        raise ValueError("complete teacher array identity or finiteness mismatch")
    writable, labels = current["writable"], current["teacher_labels"]
    selected = z[:, writable]
    label_logits = z[np.arange(33), labels]
    checks = {
        "hidden_same": np.array_equal(old["teacher_hidden"], current["teacher_hidden"]),
        "labels_same": np.array_equal(old["teacher_labels"], labels),
        "prompt_same": np.array_equal(old["prompt"], current["prompt"]),
        "writable_same": np.array_equal(old["writable"], writable),
        "selected_logits_same": np.array_equal(selected, current["teacher_selected_logits"]),
        "label_logits_same": np.array_equal(label_logits, current["teacher_label_logits"]),
        "field_centers_same": np.array_equal(field["centers"], current["teacher_hidden"]),
        "field_labels_same": np.array_equal(field["labels"], labels),
    }
    frozen = np.ones(z.shape[1], dtype=bool)
    frozen[writable] = False
    diagnostics = {
        "f64_partition_max_abs_difference": float(np.max(np.abs(
            lse_rows(z) - current["teacher_log_partition"]))),
        "f64_frozen_logmass_max_abs_difference": float(np.max(np.abs(
            lse_rows(z[:, frozen]) - current["teacher_frozen_logmass"]))),
        "is_exact_transcendental_error_bound": False,
    }
    after = {key: digest(path) for key, path in paths.items()}
    checks["sources_unchanged"] = before == after
    result = {
        "schema": "dense_existing_teacher_inventory_v1",
        "source_before": before, "source_after": after,
        "arrays": {key: record(value) for key, value in old.items()},
        "matches": {key: bool(value) for key, value in checks.items()},
        "all_identity_checks_passed": bool(all(checks.values())),
        "full_dense_float64_coefficient_bytes": 33 * 50304 * 8,
        "frozen_teacher_float32_bytes": z.nbytes,
        "ordinary_f64_diagnostics": diagnostics,
        "new_model_calls": 0, "new_candidate_solves": 0,
        "new_corpus_tokenizations": 0, "iid_panel_arrays_read": 0,
        "additional_array_reads": ["current teacher aliases", "FIELD centers and labels"],
        "scope": "Existing saved F32 affine logits; no claim of all-runtime arithmetic equality.",
        "elapsed_wall_seconds": time.perf_counter() - started,
        "elapsed_cpu_seconds": time.process_time() - cpu,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"complete": True, "identities_passed": result["all_identity_checks_passed"],
                      "result_sha256": digest(output)}, sort_keys=True))
    return 0 if result["all_identity_checks_passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in EXPECTED:
        parser.add_argument("--" + key.replace("_", "-"), required=True)
    parser.add_argument("--output", required=True)
    raise SystemExit(run(parser.parse_args()))
