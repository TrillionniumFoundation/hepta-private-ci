"""Exact dyadic analysis of already-read F32 factors; no model inference.

All F32 arithmetic profiles below are explicit emulations. None is represented
as the unknown ROCm GEMM reduction profile or as an equivalent merged forward.
"""
import base64
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import time

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def f32_word(value):
    return struct.pack("<f", value).hex()


def rn32(value):
    """Round an exact rational to finite IEEE binary32, ties to even."""
    value = F(value)
    if not value:
        return 0.0
    sign = int(value < 0)
    n, d = abs(value).as_integer_ratio()
    exponent = n.bit_length() - d.bit_length()
    if (n < d << exponent) if exponent >= 0 else (n << -exponent < d):
        exponent -= 1
    shift = 149 if exponent < -126 else 23 - exponent
    numerator, denominator = (n << shift, d) if shift >= 0 else (n, d << -shift)
    mantissa, residue = divmod(numerator, denominator)
    if 2 * residue > denominator or (2 * residue == denominator and mantissa % 2):
        mantissa += 1
    if exponent < -126:
        bits = mantissa
        assert 0 <= bits <= 1 << 23
    else:
        if mantissa == 1 << 24:
            mantissa >>= 1
            exponent += 1
        assert -126 <= exponent <= 127
        bits = ((exponent + 127) << 23) | (mantissa - (1 << 23))
    return struct.unpack("<f", struct.pack("<I", bits | (sign << 31)))[0]


def tensor(value):
    rows, columns = value["shape"]
    # The extraction records canonical unsigned-u32 display, not byte-order hex.
    words = [struct.unpack(">f", bytes.fromhex(raw))[0] for raw in value["hex"]]
    assert len(words) == rows * columns and all(math.isfinite(x) for x in words)
    return [[F(words[r * columns + c]) for c in range(columns)] for r in range(rows)]


def dot(a, b, mode):
    products = [x * y for x, y in zip(a, b)]
    if mode == "exact_dyadic":
        return sum(products, F(0))
    if mode == "one_round_dot":
        return F(rn32(sum(products, F(0))))
    value = F(0)
    for product in products:
        if mode == "rounded_products_then_sum":
            product = F(rn32(product))
        else:
            assert mode == "sequential_fma"
        value = F(rn32(value + product))
    return value


def ba(a, b, mode):
    rank, columns = len(a), len(a[0])
    assert all(len(row) == rank for row in b)
    return [[dot(row, [a[k][c] for k in range(rank)], mode) for c in range(columns)] for row in b]


def difference(a, b):
    return [[x - y for x, y in zip(ra, rb)] for ra, rb in zip(a, b)]


def summary(matrix):
    values = [x for row in matrix for x in row]
    square = sum((x * x for x in values), F(0))
    maximum = max(abs(x) for x in values)
    return {"coordinates": len(values), "nonzero_real_coordinates": sum(bool(x) for x in values),
            "L2_squared_exact": str(square), "L2_approx": math.sqrt(float(square)),
            "max_abs_exact": str(maximum), "max_abs_approx": float(maximum)}


def exact_rank(matrix):
    values = [row[:] for row in matrix]
    rank = 0
    for column in range(len(values[0])):
        pivot = next((i for i in range(rank, len(values)) if values[i][column]), None)
        if pivot is None:
            continue
        values[rank], values[pivot] = values[pivot], values[rank]
        divisor = values[rank][column]
        values[rank] = [x / divisor for x in values[rank]]
        for row in range(rank + 1, len(values)):
            factor = values[row][column]
            values[row] = [x - factor * y for x, y in zip(values[row], values[rank])]
        rank += 1
        if rank == len(values):
            break
    return rank


def main():
    start = time.monotonic()
    raw = (ROOT / "INPUT.private.json").read_bytes()
    source = json.loads(raw)
    segments_raw = (ROOT / "BASE_SEGMENTS.private.json").read_bytes()
    segments = json.loads(segments_raw)
    candidate, parent = source["adapters"]
    original_binary_words = 0
    for artifact, filename in ((candidate, "latest_adapter.safetensors"),
                               (parent, "parent_adapter.safetensors")):
        data = (ROOT / filename).read_bytes()
        assert sha(data) == artifact["sha256"]
        header_length = struct.unpack("<Q", data[:8])[0]
        header = json.loads(data[8:8 + header_length])
        assert header == artifact["header"]
        payload = data[8 + header_length:]
        for name, meta in header.items():
            assert meta["dtype"] == "F32" and meta["shape"] == artifact["tensors"][name]["shape"]
            lo, hi = meta["data_offsets"]
            words = struct.unpack("<" + "I" * ((hi - lo) // 4), payload[lo:hi])
            assert [format(word, "08x") for word in words] == artifact["tensors"][name]["hex"]
            original_binary_words += len(words)
    base = {}
    for segment in segments["segments"]:
        item = segment["read"]
        data = base64.b64decode(item["data_base64"], validate=True)
        assert sha(data) == item["chunk_sha256"]
        assert len(data) == segment["limit"] and item["version"] == segments["header"]["base_version"]
        rows, columns = segment["shape"]
        numbers = struct.unpack("<" + "e" * (rows * columns), data)
        base[segment["tensor"].removesuffix(".weight")] = [
            [F(numbers[r * columns + c]) for c in range(columns)] for r in range(rows)]
    reports = {}
    modes = ("exact_dyadic", "one_round_dot", "rounded_products_then_sum", "sequential_fma")
    for name in ("scorer.1", "scorer.3", "act_head.2"):
        prefix = "model." + name
        current_a, current_b = (tensor(candidate["tensors"][prefix + suffix]) for suffix in (".A", ".B"))
        missing = prefix + ".A" not in parent["tensors"]
        if missing:
            assert name == "act_head.2"
            assert source["actual_checkpoint"]["action_adapter_validation"]["missing_parent_action_effect"] == "ZERO_B_INITIALIZATION"
            old_a = current_a
            old_b = [[F(0) for _ in row] for row in current_b]
        else:
            old_a, old_b = (tensor(parent["tensors"][prefix + suffix]) for suffix in (".A", ".B"))
        shape = [len(current_b), len(current_a[0])]
        base_rows = [row[:shape[1]] for row in base[name]]
        record = {"shape": shape, "rank": len(current_a), "explicit_alpha_over_rank": None,
                  "scaling": "none; native source uses B @ A", "missing_parent_action_A": missing,
                  "unknown_A_factor_change_not_counted": missing, "profiles": {}}
        known_changed = {}
        for suffix in (".A", ".B"):
            if prefix + suffix in parent["tensors"]:
                before = parent["tensors"][prefix + suffix]["hex"]
                after = candidate["tensors"][prefix + suffix]["hex"]
                assert len(before) == len(after)
                known_changed[suffix] = sum(x != y for x, y in zip(before, after))
            elif suffix == ".B":
                known_changed[suffix] = sum(x != "00000000" for x in candidate["tensors"][prefix + suffix]["hex"])
            else:
                known_changed[suffix] = None
        record["factor_changed_words_with_identifiable_reference"] = known_changed
        exact_changes = None
        for mode in modes:
            before, after = ba(old_a, old_b, mode), ba(current_a, current_b, mode)
            delta = difference(after, before)
            details = summary(delta)
            if mode == "exact_dyadic":
                exact_changes = delta
                details["exact_change_matrix_rank"] = exact_rank(delta)
                details["current_adapter_exact_rank"] = exact_rank(after)
                details["parameter_delta_only_not_forward_equivalence"] = True
            else:
                old_effective = [[F(rn32(w + v)) for w, v in zip(wr, vr)] for wr, vr in zip(base_rows, before)]
                new_effective = [[F(rn32(w + v)) for w, v in zip(wr, vr)] for wr, vr in zip(base_rows, after)]
                details["rounded_effective_weight_delta"] = summary(difference(new_effective, old_effective))
                details["actual_GPU_kernel_parity_established"] = False
            record["profiles"][mode] = details
        if name == "act_head.2":
            assert all(exact_changes[0][c] == -exact_changes[1][c] for c in range(shape[1]))
            temperature = F(source["actual_checkpoint"]["action_training_profile"]["action_temperature_training_only"])
            maximum = max(abs(v) for v in exact_changes[0])
            squared = sum(v * v for v in exact_changes[0])
            record["exact_antisymmetric_B_and_effective_rows"] = True
            record["temperature"] = float(temperature)
            record["ideal_probability_change_bound"] = {
                "formula_L1": "|delta p_ACT| <= row_max_abs/(2*T) * ||x_first64||_1",
                "L1_coefficient_exact": str(maximum / (2 * temperature)),
                "L1_coefficient_approx": float(maximum / (2 * temperature)),
                "formula_L2": "|delta p_ACT| <= row_L2/(2*T) * ||x_first64||_2",
                "L2_coefficient_approx": math.sqrt(float(squared)) / (2 * float(temperature)),
                "assumptions": "Real arithmetic, same input features, original action adapter has B=0, fixed T; no claim that actual features are bounded or that this is a measured GPU logit effect."}
        reports[name] = record
    result = {"schema": "hepta.pocket4.lora-effective-weight-audit.v1", "status": "COMPLETE_PARAMETER_ONLY_AUDIT",
              "input_sha256": sha(raw), "base_segments_sha256": sha(segments_raw),
              "base_full_safetensors_sha256": "9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204",
              "base_full_safetensors_bytes": 643835514, "actual_adapter_sha256": candidate["sha256"],
              "parent_adapter_sha256": parent["sha256"], "layers": reports,
              "all_extracted_words_verified_against_original_binary": original_binary_words,
              "current_factor_words": sum(math.prod(t["shape"]) for t in candidate["tensors"].values()),
              "base_selected_data_bytes": sum(s["limit"] for s in segments["segments"]),
              "new_model_forwards": 0, "new_optimizer_steps": 0, "new_worlds": 0,
              "GPU_parity": "NOT_MEASURED", "same_merged_and_factorized_forward": "NOT_CLAIMED",
              "live_files_modified": False, "wall_seconds": time.monotonic() - start}
    output = ROOT / "PARAMETER_AUDIT.json"
    with output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"path": str(output), "bytes": output.stat().st_size, "sha256": sha(output.read_bytes()),
                      "layers": {k: v["profiles"]["exact_dyadic"] for k, v in reports.items()},
                      "wall_seconds": result["wall_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
