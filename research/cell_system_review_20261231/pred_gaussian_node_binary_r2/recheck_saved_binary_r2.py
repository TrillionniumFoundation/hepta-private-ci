"""Read-only audit of the original R2 numerical archive; never imports a model."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import time
from fractions import Fraction
import zipfile

PRIMARY_SHA = "d47e14596d9fa266f7de90bb6c6d25fa60805528451e956acab320e7d1d563f4"
PRIMARY_SIZE = 24412200
REFERENCE_SHA = "9d68781969a58884231144b39c67c9086c728283ba02c16c0a8c4c89e0366e3e"
FIELDS = ("posterior_plus", "posterior_p_mean", "posterior_h_mean",
          "covariance_p_sign", "covariance_h_sign", "covariance_p_h",
          "evidence", "step_evidence", "step_forecast_plus")
CHECKPOINTS = (1, 2, 7, 8, 16, 32, 64)
SHAPES = ((1, 1, 1, 1), (2, 1, 1, 3), (2, 2, 2, 2))
PATTERNS = (("constant", 0), ("constant", 1), ("alternating", 0), ("alternating", 1))
EXPECTED_COUNTS = {"codec_import_attempts": 2, "completed_model_constructors": 6,
    "completed_next_forecasts": 12, "completed_steps": {"direct_complement": 768, "gaussian": 768},
    "external_model_calls": 0, "forward_attempts": 1536, "module_import_attempts": 2,
    "native_calls": 0, "new_random_trajectories": 0, "owner_operations": 0,
    "recorded_rejections": 48, "rejection_attempts": 48, "scalar_comparisons": 1524,
    "state_records": 1560, "state_slots": {"direct_complement": 2196504, "gaussian": 1698840},
    "training_updates": 0}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def no_duplicates(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def read_json(data):
    def reject(value):
        raise ValueError("non-finite JSON constant " + value)
    return json.loads(data, object_pairs_hook=no_duplicates, parse_constant=reject)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rational(value):
    require(type(value) is list and len(value) == 2 and all(type(x) is str for x in value),
            "original rational pair")
    n, d = map(int, value)
    require(d > 0, "positive denominator")
    q = Fraction(n, d)
    require(value == [str(q.numerator), str(q.denominator)], "canonical rational pair")
    return q


def fraction_record(value):
    return {"exact": [str(value.numerator), str(value.denominator)], "approximate": float(value)}


def flow_key(flow, cursor):
    index = flow["index"]
    require(type(index) is int and 0 <= index < 12, "flow index")
    require(tuple(flow["shapes"]) == SHAPES[index // 4], "fixed prior")
    require((flow["pattern"], flow["first"]) == PATTERNS[index % 4], "fixed pattern")
    return (tuple(flow["shapes"]), flow["pattern"], flow["first"], cursor)


def audit(primary, reference):
    require(len(primary) == PRIMARY_SIZE and digest(primary) == PRIMARY_SHA, "original primary ZIP identity")
    require(digest(reference) == REFERENCE_SHA, "original exact reference identity")
    with zipfile.ZipFile(io.BytesIO(primary)) as archive:
        names = archive.namelist()
        expected = {"RUN_INTENT.json", "SOURCE_GUARDS.json", "STATES.f64b", "COMPARISONS.json",
                    "REJECTIONS.json", "RUN_SUMMARY.json", "NUMERICAL_RESULT.json", "ARCHIVE_MANIFEST.json"}
        require(len(names) == 8 and set(names) == expected, "exact ZIP member set")
        require(archive.testzip() is None, "all original CRCs")
        members = {name: archive.read(name) for name in names}
    manifest = read_json(members["ARCHIVE_MANIFEST.json"])
    listed = manifest["members"]
    require(len(listed) == 7 and {r["path"] for r in listed} == expected - {"ARCHIVE_MANIFEST.json"},
            "exact original manifest coverage")
    for row in listed:
        data = members[row["path"]]
        require(len(data) == row["bytes"] and digest(data) == row["sha256"], "original member hash")
    intent = read_json(members["RUN_INTENT.json"])
    guards = read_json(members["SOURCE_GUARDS.json"])
    summary = read_json(members["RUN_SUMMARY.json"])
    numerical = read_json(members["NUMERICAL_RESULT.json"])
    require(guards["complete_bytes_unchanged"] is True, "source guard status")
    require(guards["driver_before"] == guards["driver_after"] == intent["driver"], "driver before/after")
    require(guards["inputs_before"] == guards["inputs_after"] == intent["inputs"], "all eleven source/input identities")
    require(summary["counts"] == numerical["counts"] == EXPECTED_COUNTS, "all frozen call counts")
    require(numerical["accepted"] is True and numerical["source_guards_passed"] is True, "original numerical acceptance")
    require(all(summary[k] is True for k in ("numerical_accept", "refusal_accept", "shape_accept")), "original summary gates")
    require(intent["checkpoints"] == list(CHECKPOINTS) and intent["fields"] == list(FIELDS), "original comparison protocol")
    ref = read_json(reference)
    exact = {(tuple(r["shapes"]), r["pattern"], r["first"], r["cursor"]): r["exact_scalars"] for r in ref["rows"]}
    next_exact = {(tuple(r["shapes"]), r["pattern"], r["first"], 64): r["next_forecast_plus"] for r in ref["next_after_64"]}
    require(len(exact) == 84 and len(next_exact) == 12, "exact reference coverage")
    comparisons = read_json(members["COMPARISONS.json"])["rows"]
    require(len(comparisons) == 1524, "scalar row count")
    seen, maxima = set(), {}
    for row in comparisons:
        algo, field, t = row["algorithm"], row["field"], row["cursor"]
        require(algo in ("gaussian", "direct_complement"), "comparison algorithm")
        fk = flow_key(row["flow"], t)
        key = (algo, row["flow"]["index"], t, field)
        require(key not in seen, "duplicate comparison")
        seen.add(key)
        wanted = next_exact[fk] if field == "next_forecast_plus" else exact[fk][field]
        require(row["exact"] == wanted, "stored comparator binds original exact reference")
        target = rational(wanted)
        actual = float.fromhex(row["actual_hex"])
        require(math.isfinite(actual) and actual.hex() == row["actual_hex"], "canonical finite F64 comparator")
        error = abs(Fraction.from_float(actual) - target)
        relative = error / abs(target) if target else None
        require(rational(row["absolute_error"]) == error, "exact absolute-error transcription")
        require((row["relative_error"] is None and relative is None) or
                (relative is not None and rational(row["relative_error"]) == relative), "exact relative-error transcription")
        limit = abs(target) * Fraction(1, 50000000000) if field == "evidence" else Fraction(1, 500000000000)
        require(rational(row["limit"]) == limit, "unchanged original limit")
        require(row["gate"] == ("relative" if field == "evidence" else "absolute"), "unchanged gate kind")
        require(row["accepted"] is True and error <= limit, "independent saved-row acceptance")
        item = maxima.setdefault((algo, field), {"absolute": Fraction(0), "relative": Fraction(0)})
        item["absolute"] = max(item["absolute"], error)
        if relative is not None:
            item["relative"] = max(item["relative"], relative)
    full = {(a, f, t, field) for a in ("gaussian", "direct_complement") for f in range(12)
            for t in CHECKPOINTS for field in FIELDS}
    full |= {("gaussian", f, 64, "next_forecast_plus") for f in range(12)}
    require(seen == full, "complete unselected comparison population")
    rejects = read_json(members["REJECTIONS.json"])["rows"]
    require(len(rejects) == 48 and len({r["name"] for r in rejects}) == 48, "all distinct rejection records")
    for row in rejects:
        require(row["accepted"] is True and row["required_exception"] == row["observed"]["type"] == "ValueError", "recorded refusal")
        require(row["original_state_unchanged"] is True and row["original_state_before_sha256"] == row["original_state_after_sha256"],
                "original immutable state after rejection")

    raw = members["STATES.f64b"]
    header, frame_header, footer = struct.Struct("<8sIIQ"), struct.Struct("<4sBBHIIII"), struct.Struct("<8sIQ32s")
    require(header.unpack_from(raw) == (b"HPTGTR01", 1, 1560, 3895344), "trace declaration")
    done, count, total, sha = footer.unpack_from(raw, len(raw) - footer.size)
    require(done == b"HGTRDONE" and count == 1560 and total == len(raw) - 76, "complete footer")
    require(hashlib.sha256(raw[:-footer.size]).digest() == sha, "complete raw stream digest")
    model_ids = {(tuple(r["shapes"]), r["algorithm"]): r["model_id"] for r in summary["models"]}
    require(len(model_ids) == 6, "original model identity set")
    pos, slot_counts, word_counts, negative_zero = header.size, {"gaussian": 0, "direct_complement": 0}, {"gaussian": 0, "direct_complement": 0}, 0
    json_hash, json_bytes, max_mass_error = hashlib.sha256(), 0, 0.0
    for ordinal in range(1560):
        magic, version, sparse, reserved, n, stored_n, meta_n, mask_n = frame_header.unpack_from(raw, pos)
        require(magic == b"HGF1" and version == 1 and sparse in (0, 1) and reserved == 0, "frame header")
        require(1 <= n <= 8320 and 0 <= stored_n <= n and meta_n <= 2016, "frame bounds")
        require(mask_n == ((n + 7) // 8 if sparse else 0) and (sparse or stored_n == n), "frame encoding")
        length = frame_header.size + meta_n + mask_n + 8 * stored_n + 32
        require(pos + length <= len(raw) - footer.size, "bounded frame")
        frame = raw[pos:pos + length]
        require(hashlib.sha256(frame[:-32]).digest() == frame[-32:], "per-frame integrity")
        cursor = frame_header.size
        metadata = frame[cursor:cursor + meta_n]
        meta = read_json(metadata)
        require(canonical(meta) == metadata, "original metadata canonical bytes")
        require(set(meta) == {"algorithm", "cursor", "flow", "model_id", "state_entries", "mass_sum_hex", "step"}, "original metadata field set")
        t, algo = meta["cursor"], meta["algorithm"]
        require(type(t) is int and 0 <= t <= 64, "state cursor")
        fk = flow_key(meta["flow"], t)
        require(meta["model_id"] == model_ids[(fk[0], algo)], "state original model binding")
        require(n == meta["state_entries"] == (2178 if algo == "gaussian" else 2 if t == 0 else 2 * t * (t + 1)), "full original slot count")
        require(sparse == int(algo == "direct_complement"), "original per-algorithm encoding")
        rank = sparse if t == 0 else sparse ^ ((meta["flow"]["index"] + t) & 1)
        require(ordinal == 2 * (65 * meta["flow"]["index"] + t) + rank, "unaltered alternating call order")
        cursor += meta_n
        mask = frame[cursor:cursor + mask_n]
        cursor += mask_n
        packed = struct.unpack_from("<" + str(stored_n) + "Q", frame, cursor)
        if sparse:
            require(not n % 8 or mask[-1] >> (n % 8) == 0, "unused bitmap bits")
            require(sum(b.bit_count() for b in mask) == stored_n and all(packed), "canonical positive-zero omission")
            require(stored_n <= (2 if t == 0 else t * (t - 1) + 2), "original fixed-pattern support bound")
            it = iter(packed)
            words = [next(it) if mask[i // 8] & (1 << (i % 8)) else 0 for i in range(n)]
        else:
            words = packed
        values = [struct.unpack("<d", struct.pack("<Q", w))[0] for w in words]
        require(all(math.isfinite(v) and 0 <= v <= 1 for v in values), "all original scientific probability words")
        negative_zero += sum(w == 1 << 63 for w in words)
        mass = math.fsum(values)
        require(abs(mass - float.fromhex(meta["mass_sum_hex"])) <= 2e-12, "saved mass sum cross-check")
        max_mass_error = max(max_mass_error, abs(mass - 1.0))
        line = canonical(dict(meta, masses_hex=[v.hex() for v in values]))
        json_hash.update(line)
        json_bytes += len(line)
        slot_counts[algo] += n
        word_counts[algo] += stored_n
        pos += length
    require(pos == len(raw) - footer.size, "no trailing or omitted frames")
    require(slot_counts == EXPECTED_COUNTS["state_slots"], "every original slot included")
    trace = numerical["complete_original_state_custody"]
    require(len(raw) == trace["bytes"] and digest(raw) == trace["sha256"], "original trace identity")
    require(json_bytes == trace["reconstructed_jsonl_bytes"] and json_hash.hexdigest() == trace["reconstructed_jsonl_sha256"],
            "full original JSON stream reconstructed from every F64 word")
    return {"schema": "hepta.gaussian-node.binary-r2.saved-independent-readback.v2", "accepted": True,
            "scope": "Saved bytes, exact scalar gates and complete bit-pattern reconstruction only. No filter, model, native, training or owner execution.",
            "primary": {"bytes": len(primary), "sha256": digest(primary), "members": 8, "hashes": 7, "crc_passed": True},
            "reference_sha256": digest(reference), "comparison_rows_recomputed_with_fraction": 1524,
            "refusal_records_checked": 48, "source_before_after_identities_checked": 12,
            "frames_fully_decoded": 1560, "slots": slot_counts, "stored_words": word_counts,
            "negative_zero_words": negative_zero, "maximum_decoded_mass_normalization_absolute_error": max_mass_error,
            "original_json": {"bytes": json_bytes, "sha256": json_hash.hexdigest()},
            "maxima": [{"algorithm": a, "field": f, **{k: fraction_record(v) for k, v in r.items()}} for (a, f), r in sorted(maxima.items())],
            "scientific_calls": 0, "candidate_imports": 0, "new_observations": 0,
            "authority_note": "The archive does not itself establish the external exit status or ownership; those remain separately retained original receipts."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--primary", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    result = audit(args.primary.read_bytes(), args.reference.read_bytes())
    result["read_only_elapsed_seconds"] = time.monotonic() - started
    with args.output.open("xb") as handle:
        handle.write(canonical(result))
    print(json.dumps({k: result[k] for k in ("accepted", "comparison_rows_recomputed_with_fraction", "frames_fully_decoded", "slots", "scientific_calls", "read_only_elapsed_seconds")}, sort_keys=True))


if __name__ == "__main__":
    main()
