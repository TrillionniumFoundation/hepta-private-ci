"""Verify saved base170 diagnostic consistency; never open the model path."""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import stat
import struct


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    raw = path.read_bytes()
    return raw, json.loads(raw)


def ratio(value):
    exact = F(int(value["numerator"]), int(value["denominator"]))
    assert value["display_float"] == float(exact)
    return exact


def displayed(actual, expected):
    assert math.isfinite(actual) and math.isclose(actual, expected, rel_tol=2e-15, abs_tol=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("study", "result", "prior-header", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    source = (args.study / "SOURCE.py").read_bytes()
    protocol_raw, p = read(args.study / "PROTOCOL.json")
    _, freeze = read(args.study / "FREEZE.json")
    result_raw, result = read(args.result)
    previous_raw, previous = read(args.prior_header)
    assert pin(source) == p["source"] == freeze["source"] == result["source"]
    assert pin(protocol_raw) == freeze["protocol"] == result["protocol"]
    assert result["status"] == "completed_source_bound_numeric_audit"
    assert result["started_utc"] > p["frozen_utc"]
    assert result["whole_input"] == {"bytes": p["input"]["bytes"], "sha256": p["input"]["sha256"],
                                    "one_sequential_payload_pass": True, "extra_full_hash_passes": 0}
    assert result["input_before"] == result["input_after"] == result["input_path_after"]
    assert result["stable_descriptor_and_path"] is True
    before = result["input_before"]
    assert int(before["st_size"]) == p["input"]["bytes"] and int(before["st_uid"]) == p["input"]["uid"]
    assert stat.S_ISREG(int(before["st_mode"])) and not int(before["st_mode"]) & 0o022
    assert result["input_path"] == p["input"]["path"]
    for name in ("model_calls", "GPU_calls", "gradient_calls", "parameter_writes", "new_model_copy_bytes"):
        assert result[name] == 0
    assert result["semantic_defect_diagnosis"] is False and result["quality_improvement_claim"] is False
    env = result["environment"]
    assert env["torch_imported"] is False and len(env["affinity"]) == 1
    assert all(v == "1" for v in env["thread_env"].values())
    assert env["executable"] == p["interpreter"]
    assert result["format_qualification"] == {"all_binary16_words": 65536,
        "integer_decode_matches_struct": True, "bincount_coverage": True, "model_calls": 0}
    assert result["maximum_RSS_KiB"] <= p["memory_max_bytes"] // 1024
    assert result["CPU_seconds_before_result"] < p["CPU_seconds"]
    assert result["wall_seconds_before_result"] < p["wall_seconds"]
    header = result["header"]
    assert header["bytes"] == 17504 and header["validated_all_descriptors_before_payload"]
    assert header["tensors"] == 170 and header["F16_tensors"] == 169 and header["F32_tensors"] == 1
    assert header["total_scalars"] == 321908998 and header["parameter_scalars_excluding_temperature"] == 321908995
    assert len(header["sha256"]) == 64
    tensors = result["tensors"]
    assert len(tensors) == len({t["name"] for t in tensors}) == 170
    assert Counter(t["dtype"] for t in tensors) == {"F16": 169, "F32": 1}
    prior = next(json.loads(line) for line in previous["stdout"].splitlines() if "tensor_count" in line)
    assert previous["stderr"] == "" and prior["stable_metadata"] is True
    assert prior["file_bytes"] == p["input"]["bytes"] and prior["tensor_count"] == 170
    assert prior["tensor_scalars"] == 321908998
    selected = {t["name"]: t for t in prior["selected"]}
    selected_checks, descriptor_checks, moment_checks = [], [], []
    cursor = 0
    count_fields = ("elements", "finite", "NaN", "positive_infinity", "negative_infinity",
                    "zero", "positive_zero", "negative_zero")
    for t in tensors:
        count, width = math.prod(t["shape"]), (2 if t["dtype"] == "F16" else 4)
        assert all(type(n) is int and n > 0 for n in t["shape"])
        assert t["elements"] == count and t["bytes"] == count * width
        assert t["data_offsets"] == [cursor, cursor + t["bytes"]]
        cursor += t["bytes"]
        assert len(t["sha256"]) == 64 and all(c in "0123456789abcdef" for c in t["sha256"])
        assert all(type(t[k]) is int and t[k] >= 0 for k in count_fields)
        assert t["finite"] + t["NaN"] + t["positive_infinity"] + t["negative_infinity"] == count
        assert t["zero"] == t["positive_zero"] + t["negative_zero"] <= t["finite"]
        if t["name"] in selected:
            old = selected[t["name"]]
            assert all(t[k] == old[k] for k in ("shape", "dtype", "bytes", "sha256"))
            selected_checks.append(t["name"])
        if t["dtype"] == "F16":
            exponents = t["stored_exponent_counts"]
            assert len(exponents) == 32 and all(type(v) is int and v >= 0 for v in exponents)
            assert sum(exponents) == count and sum(exponents[:31]) == t["finite"]
            assert exponents[31] == count - t["finite"]
            assert exponents[0] == t["zero"] + t["subnormal_nonzero"]
            assert 1 <= t["distinct_stored_words"] <= min(count, 65536)
            total = F(int(t["exact_finite_sum_scaled_2p24"]), 2**24)
            squares = F(int(t["exact_finite_sum_squares_scaled_2p48"]), 2**48)
            assert squares >= 0
        else:
            assert t["name"] == "temperature" and t["shape"] == [3]
            words = [int(v, 16) for v in t["raw_words_hex"]]
            raw = struct.pack("<3I", *words)
            assert pin(raw)["sha256"] == t["sha256"]
            values = struct.unpack("<3f", raw)
            assert t["values"] == [v if math.isfinite(v) else None for v in values]
            finite = [F(v) for v in values if math.isfinite(v)]
            assert len(finite) == t["finite"]
            assert sum(math.isnan(v) for v in values) == t["NaN"]
            assert sum(v == math.inf for v in values) == t["positive_infinity"]
            assert sum(v == -math.inf for v in values) == t["negative_infinity"]
            assert sum(w == 0 for w in words) == t["positive_zero"]
            assert sum(w == 0x80000000 for w in words) == t["negative_zero"]
            total, squares = sum(finite, F(0)), sum((v * v for v in finite), F(0))
        stats, n = t["statistics"], t["finite"]
        assert stats["population"] == "FINITE_VALUES_ONLY" and stats["count"] == n
        if not n:
            assert all(stats[k] is None for k in ("mean", "mean_square", "RMS", "standard_deviation", "min", "max", "minimum_nonzero_absolute", "maximum_absolute_over_RMS"))
        else:
            mean, mean_square = ratio(stats["mean"]), ratio(stats["mean_square"])
            assert mean == total / n and mean_square == squares / n
            variance = mean_square - mean * mean
            assert variance >= 0
            low, high = ratio(stats["min"]), ratio(stats["max"])
            assert low <= mean <= high
            if t["dtype"] == "F16":
                for value in (low, high):
                    assert value * 2**24 == int(value * 2**24)
                    assert F(struct.unpack("<e", struct.pack("<e", float(value)))[0]) == value
            if stats["minimum_nonzero_absolute"] is not None:
                minimum = ratio(stats["minimum_nonzero_absolute"])
                assert 0 < minimum <= max(abs(low), abs(high))
            displayed(stats["RMS"], math.sqrt(float(mean_square)))
            displayed(stats["standard_deviation"], math.sqrt(float(variance)))
            if stats["RMS"]:
                displayed(stats["maximum_absolute_over_RMS"], float(max(abs(low), abs(high))) / stats["RMS"])
            else:
                assert stats["maximum_absolute_over_RMS"] is None
        descriptor_checks.append({"name": t["name"], "dtype": t["dtype"], "shape": t["shape"],
                                  "elements": count, "sha256": t["sha256"]})
        moment_checks.append(t["name"])
    assert len(selected_checks) == len(selected) == 11
    assert 8 + header["bytes"] + cursor == p["input"]["bytes"]
    totals = {k: sum(t[k] for t in tensors) for k in count_fields}
    assert totals == result["totals"] and totals["elements"] == 321908998
    assert result["numeric_health"] == ("ALL_FINITE" if totals["finite"] == totals["elements"] else "NONFINITE_WORDS_PRESENT")
    audit = {"schema": "hepta.base170.independent-saved-result-audit.v1", "status": "passed",
             "reviewer": "repo_audit", "audit_source": pin(Path(__file__).read_bytes()),
             "source": pin(source), "protocol": pin(protocol_raw), "result": pin(result_raw),
             "prior_header_receipt": pin(previous_raw), "model_checkpoint_reads_by_reviewer": 0,
             "new_forward_GPU_gradient_or_science_calls": 0, "original_files_modified": False,
             "descriptors_checked": 170, "finite_count_partitions_checked": 170,
             "exact_saved_moment_identities_checked": len(moment_checks),
             "previous_selected_tensor_hashes_matched": selected_checks,
             "temperature_words_reconstructed_from_saved_result": 3,
             "totals": totals, "numeric_health": result["numeric_health"],
             "whole_input": result["whole_input"], "header": header,
             "maximum_RSS_KiB": result["maximum_RSS_KiB"],
             "CPU_seconds_before_result": result["CPU_seconds_before_result"],
             "wall_seconds_before_result": result["wall_seconds_before_result"],
             "environment": {k: env[k] for k in ("python", "NumPy", "affinity", "thread_env", "torch_imported")},
             "scope": "Independent consistency and source review of saved output, not a second checkpoint scan. Full binary16 histograms were not retained; arbitrary per-word counts are not independently reconstructed here. Durable job/resource/terminal receipts require separate review. No semantic defect or quality claim.",
             "tensor_identities": descriptor_checks}
    with args.output.open("xb") as stream:
        stream.write((json.dumps(audit, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
    print(json.dumps({"status": audit["status"], "descriptors": 170, "totals": totals,
                      "prior_hash_matches": len(selected_checks), "checkpoint_reads": 0}))


if __name__ == "__main__":
    main()
