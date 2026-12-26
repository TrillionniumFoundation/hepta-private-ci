"""Bounded saved-artifact audit; no model, optimizer, or policy evaluation."""
import copy
import gzip
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import struct
import sys
import tarfile
import time
from fractions import Fraction as F


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def read_json(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def rational(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator),
            "float_display": float(x)}


def f64(x):
    assert math.isfinite(x)
    return struct.pack("<d", x)


def f32(x):
    y = struct.unpack("<f", struct.pack("<f", x))[0]
    assert math.isfinite(y)
    return y


def slot(body, coordinate):
    n = body["network"]
    if coordinate["block"] == "w2":
        return n["w2"][coordinate["row"]][coordinate["column"]]
    assert coordinate["block"] == "b2" and coordinate["column"] is None
    return n["b2"][coordinate["row"]]


def put(body, coordinate, value):
    n = body["network"]
    if coordinate["block"] == "w2":
        n["w2"][coordinate["row"]][coordinate["column"]] = value
    else:
        n["b2"][coordinate["row"]] = value


def main():
    started_wall, started_cpu = time.monotonic(), time.process_time()
    root = Path(__file__).resolve().parent
    protocol_raw = (root / "STORAGE_AUDIT_PROTOCOL.json").read_bytes()
    protocol = read_json(protocol_raw)
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    signal.alarm(30)
    assert not (root / "STORAGE_AUDIT_RESULT.json").exists()
    for pin in protocol["files"]:
        raw = (root / pin["relative_path"]).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], pin

    # Reconstruct compressed originals in memory; no archive extraction,
    # upstream-code execution, or semantic use of history/confirmation data.
    parent_raw = None
    original_count = original_size = transcoded = payload_count = 0
    compression_failures = []
    archive = root / "QP_V2_V3_COMPLETE.private.tar.xz"
    with tarfile.open(archive, "r:xz") as tar:
        members = tar.getmembers()
        names = [m.name for m in members]
        assert len(names) == len(set(names)) and all(m.isfile() for m in members)
        manifest_raw = tar.extractfile("ARCHIVE_MANIFEST.json").read()
        assert sha(manifest_raw) == protocol["manifest_sha256"]
        manifest = read_json(manifest_raw)
        assert set(names) == {"ARCHIVE_MANIFEST.json"} | {
            e["member"] for e in manifest["files"].values()}
        for name, entry in manifest["files"].items():
            path = PurePosixPath(name)
            assert not path.is_absolute() and ".." not in path.parts
            assert entry["member"] == "payload/" + name
            assert entry["payload_bytes"] <= 4 << 20 and entry["bytes"] <= 4 << 20
            payload = tar.extractfile(entry["member"]).read()
            assert len(payload) == entry["payload_bytes"] and sha(payload) == entry["payload_sha256"]
            payload_count += 1
            if entry["transcoded_gzip"]:
                raw = gzip.compress(payload, mtime=0)
                if sha(raw) != entry["sha256"]:
                    raw = raw[:9] + bytes([255]) + raw[10:]
                transcoded += 1
            else:
                raw = payload
            if len(raw) != entry["bytes"] or sha(raw) != entry["sha256"]:
                compression_failures.append({"file": name, "expected_sha256": entry["sha256"],
                                             "actual_sha256": sha(raw)})
            else:
                original_count += 1
                original_size += len(raw)
            if name == protocol["parent_member"]:
                assert sha(raw) == protocol["parent_checkpoint_sha256"]
                parent_raw = raw
        assert payload_count == manifest["original_files"] == 1138
        if not compression_failures:
            assert original_size == manifest["original_bytes"] == 12315092
    assert parent_raw is not None
    parent = read_json(gzip.decompress(parent_raw))
    selected_raw = (root / "SELECTED_TARGET012.json.gz").read_bytes()
    selected = read_json(gzip.decompress(selected_raw))
    patch = read_json((root / "../qp_primary/qp_results_v2_v3/PARAMETER_PATCH_AND_ROLLBACK.json").read_bytes())
    qp = read_json((root / "../qp_primary/QP_PROTOCOL_V3.json").read_bytes())
    assert sha(selected_raw) == patch["selected_checkpoint_sha256"]
    assert sha(parent_raw) == patch["parent_checkpoint_sha256"]
    coordinates = patch["coordinates"]
    assert len(coordinates) == 147
    allowed = {("w2", row, col) for row in range(3) for col in range(48)} | {
        ("b2", row, None) for row in range(3)}
    actual = {(c["block"], c["row"], c["column"]) for c in coordinates}
    assert actual == allowed and len(actual) == len(coordinates)
    forward, reverse = copy.deepcopy(parent), copy.deepcopy(selected)
    squared = F(0)
    cast_squared = F(0)
    row_storage_error = [F(0), F(0), F(0)]
    parent_f32_exact = selected_f32_exact = cast_changed_from_parent = 0
    changed_f64 = 0
    for c in coordinates:
        a, b = slot(parent, c), slot(selected, c)
        assert f64(a).hex() == c["before_f64le"]
        assert f64(b).hex() == c["after_f64le"]
        assert a.hex() == c["before_float_hex"] and b.hex() == c["after_float_hex"]
        assert (f64(a) != f64(b)) == c["changed"]
        changed_f64 += f64(a) != f64(b)
        put(forward, c, b)
        put(reverse, c, a)
        fa, fb, fc = F(a), F(b), F(f32(b))
        squared += (fb - fa) ** 2
        cast_squared += (fc - fa) ** 2
        row_storage_error[c["row"]] += abs(fc - fb)
        parent_f32_exact += f64(f32(a)) == f64(a)
        selected_f32_exact += f64(f32(b)) == f64(b)
        cast_changed_from_parent += f64(f32(b)) != f64(a)
    # Canonical JSON comparison also distinguishes signed zero.
    canonical = lambda x: json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    forward_equal = canonical(forward) == canonical(selected)
    reverse_equal = canonical(reverse) == canonical(parent)
    assert forward_equal and reverse_equal
    radius_squared = F(qp["radius_squared_exact"])
    assert squared <= radius_squared
    guard, root_margin = F(1, 1 << 30), F(1, 1 << 20)
    pairs = []
    for a in range(3):
        for b in range(a + 1, 3):
            bound = row_storage_error[a] + row_storage_error[b]
            pairs.append({"rows": [a, b], "storage_only_gap_error_upper_bound": rational(bound),
                          "ratio_to_safety_guard": rational(bound / guard),
                          "less_than_safety_guard": bound < guard,
                          "less_than_root_margin": bound < root_margin})
    protected = []
    for name in ["w1", "b1"]:
        assert canonical(parent["network"][name]) == canonical(selected["network"][name])
        values = parent["network"][name]
        protected.extend([v for row in values for v in row] if name == "w1" else values)
    protected.extend(parent["network"]["w2"][3])
    protected.append(parent["network"]["b2"][3])
    protected_f32_exact = sum(f64(f32(x)) == f64(x) for x in protected)
    result = {
        "schema": "wsp-v90-selected-qp-storage-audit-v1",
        "protocol_sha256": sha(protocol_raw), "upstream_commit": protocol["upstream_commit"],
        "archive_integrity": {"all_payloads_verified": payload_count == 1138,
            "all_original_bytes_verified": not compression_failures,
            "verified_original_files": original_count, "verified_original_bytes": original_size,
            "transcoded_gzip_files": transcoded, "compression_failures": compression_failures,
            "restored_to_disk": False},
        "selected_checkpoint": {"bytes": len(selected_raw), "sha256": sha(selected_raw)},
        "parent_checkpoint": {"bytes": len(parent_raw), "sha256": sha(parent_raw)},
        "architecture": {"input": 85, "hidden": 48, "head_rows": 4,
                         "edited_continuation_rows": 3, "protected_belief_coordinates": 49},
        "edited_f64_coordinates": changed_f64,
        "forward_canonical_full_body_equal": forward_equal,
        "inverse_canonical_full_body_equal": reverse_equal,
        "original_container_rollback": "Restore original pinned parent blob; no gzip-byte identity claimed for reserialization",
        "exact_displacement_squared": rational(squared), "radius_squared": rational(radius_squared),
        "actual_f64_within_radius": squared <= radius_squared,
        "f32_cast_diagnostic": {
            "parent_editable_exactly_representable": parent_f32_exact,
            "selected_editable_exactly_representable": selected_f32_exact,
            "cast_coordinates_changed_from_parent": cast_changed_from_parent,
            "protected_network_coordinates": len(protected),
            "protected_network_exactly_representable": protected_f32_exact,
            "cast_displacement_squared": rational(cast_squared),
            "cast_within_original_radius": cast_squared <= radius_squared,
            "per_row_storage_error_upper_bound": [rational(x) for x in row_storage_error],
            "pairwise": pairs,
            "assumption": "The same hidden features have absolute value <=1; bound includes bias and storage rounding only",
            "interpretation": "A bound exceeding the safety guard does not prove an actual bad action. Original F64 Actor result cannot transfer to a F32 consumer without actual producer qualification. F32 arithmetic is excluded from this storage-only bound.",
            "candidate_written": False, "actual_f32_Actor_calls": 0},
        "scientific_work": {"new_models": 0, "model_forward_calls": 0, "gradient_steps": 0,
            "LP_QP_calls": 0, "new_worlds": 0, "PMF_DP_calls": 0,
            "candidate_selection": 0, "production_mutations": 0,
            "semantic_data_use": "Only original parent, selected checkpoint, patch, protocol; other archive members have byte-integrity checks only"},
        "CPU_seconds": time.process_time() - started_cpu,
        "wall_seconds_before_write": time.monotonic() - started_wall,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "python": sys.version,
    }
    raw = (json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    assert len(raw) <= 131072
    with (root / "STORAGE_AUDIT_RESULT.json").open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps({"completed": True, "bytes": len(raw), "sha256": sha(raw),
        "all_original_bytes_verified": not compression_failures,
        "changed_f64": changed_f64, "parent_f32_exact": parent_f32_exact,
        "selected_f32_exact": selected_f32_exact,
        "CPU_seconds": result["CPU_seconds"], "wall_seconds_before_write": result["wall_seconds_before_write"]}))


if __name__ == "__main__":
    main()
