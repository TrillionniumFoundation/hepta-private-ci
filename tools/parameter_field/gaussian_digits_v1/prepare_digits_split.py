"""Prepare a label-blind, duplicate-grouped digits split without model fitting."""
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import time

EXPECTED_SOURCE_BYTES = 57523
EXPECTED_SOURCE_SHA256 = "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22"
# Preserve the original label-blind preparation provenance in the split object.
# The current serializer's identity is recorded by the external source receipt.
ORIGINAL_PREPARATION_SCRIPT_SHA256 = "3179af3a6b836502de346c37f553d612cbc97e6102ef0e5e87f2ac8d04fcdce5"
DOMAIN = b"pft-digits-input-field-split-20270101-v1\0"
OUT = Path(__file__).resolve().parent


def main() -> None:
    started = time.perf_counter()
    cpu_started = time.process_time()
    package = importlib.util.find_spec("sklearn")
    if package is None or package.origin is None:
        raise RuntimeError("scikit-learn installation is unavailable")
    source = Path(package.origin).parent / "datasets" / "data" / "digits.csv.gz"
    raw = source.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if len(raw) != EXPECTED_SOURCE_BYTES or digest != EXPECTED_SOURCE_SHA256:
        raise ValueError("digits source differs from the frozen input")
    groups: dict[str, list[int]] = {}
    row_count = 0
    for row_id, line in enumerate(gzip.decompress(raw).decode("ascii").splitlines()):
        # The last column is deliberately never parsed, inspected, or returned.
        pixels, label_column_ignored = line.rsplit(",", 1)
        del label_column_ignored
        values = [float(value) for value in pixels.split(",")]
        if len(values) != 64 or any(value != int(value) or not 0 <= value <= 16 for value in values):
            raise ValueError("unexpected image schema")
        image_id = hashlib.sha256(bytes(int(value) for value in values)).hexdigest()
        groups.setdefault(image_id, []).append(row_id)
        row_count += 1
    if row_count != 1797:
        raise ValueError("unexpected row count")
    ordered = sorted(
        groups.items(),
        key=lambda pair: hashlib.sha256(DOMAIN + bytes.fromhex(digest) + bytes.fromhex(pair[0])).digest(),
    )
    split: dict[str, list[int]] = {"train": [], "validation": [], "test": []}
    cumulative = 0
    assignment: dict[str, str] = {}
    for image_id, rows in ordered:
        part = "train" if cumulative < 1000 else "validation" if cumulative < 1300 else "test"
        split[part].extend(rows)
        assignment[image_id] = part
        cumulative += len(rows)
    for rows in split.values():
        rows.sort()
    flattened = [row for rows in split.values() for row in rows]
    if sorted(flattened) != list(range(row_count)) or len(flattened) != len(set(flattened)):
        raise ValueError("partition coverage failed")
    result = {
        "schema": "pft-input-field-digits-split-v1",
        "source": {
            "name": "scikit-learn bundled digits.csv.gz",
            "bytes": len(raw),
            "sha256": digest,
            "rows": row_count,
            "features": 64,
            "pixel_domain": [0, 16],
            "public_target_domain": list(range(10)),
            "target_column_used_for_partition": False,
            "target_values_parsed": 0,
        },
        "rule": {
            "domain_utf8": DOMAIN.decode("utf-8"),
            "group_identity": "SHA256 of the 64 original unsigned integer pixel bytes",
            "group_order": "lexicographic SHA256(domain || source_sha256_bytes || image_sha256_bytes)",
            "boundary": "whole groups assigned before cumulative row boundaries 1000 and 1300",
            "split_labels": ["train", "validation", "test"],
            "stratified": False,
            "pca_or_model_fitted": False,
            "test_performance_evaluated": False,
        },
        "integrity": {
            "unique_image_groups": len(groups),
            "duplicate_image_groups": sum(len(rows) > 1 for rows in groups.values()),
            "duplicate_extra_rows": sum(len(rows) - 1 for rows in groups.values()),
            "cross_split_exact_duplicates": 0,
            "row_id_coverage_exact": True,
        },
        "counts": {part: len(rows) for part, rows in split.items()},
        "row_ids": split,
        "group_assignment_digest": hashlib.sha256(
            json.dumps(assignment, sort_keys=True, separators=(",", ":")).encode("ascii")
        ).hexdigest(),
        "source_script_sha256": ORIGINAL_PREPARATION_SCRIPT_SHA256,
    }
    payload = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    with (OUT / "digits_split_v1.json").open("xb") as handle:
        handle.write(payload)
    receipt = {
        "operation": "label-blind image grouping and partition preparation",
        "scientific_model_fits": 0,
        "target_values_parsed": 0,
        "test_performance_evaluations": 0,
        "split_sha256": hashlib.sha256(payload).hexdigest(),
        "split_bytes": len(payload),
        "cpu_seconds_before_receipt": time.process_time() - cpu_started,
        "wall_seconds_before_receipt": time.perf_counter() - started,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope": "this process after main entry through manifest serialization; receipt write and process exit excluded",
    }
    with (OUT / "digits_split_preparation_receipt.json").open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2)
        handle.write("\n")
    print(json.dumps({"counts": result["counts"], "integrity": result["integrity"], "receipt": receipt}, sort_keys=True))


if __name__ == "__main__":
    main()

