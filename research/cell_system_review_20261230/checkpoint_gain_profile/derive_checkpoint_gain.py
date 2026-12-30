#!/usr/bin/env python3
"""Read one pinned private NPZ and derive a public rational research profile.

Only Python's standard library is used. No array, model, optimizer, native HIA
kernel, or historical qualification program is imported or executed. Raw tensor
payloads and the private manifest are never written to the output directory.
"""

import argparse
import ast
import datetime
import hashlib
import io
import json
import math
import os
import platform
import resource
import stat
import struct
import sys
import time
import zipfile
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path


IDENTITIES_SHA256 = "91dc5abc2d10c6db408ff040e22e2f1e1bf2f4d90e55d233af76b57519776c5f"
SOURCE_COMMIT = "2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b"
MODEL_SHA256 = "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3"
CONFIG_SHA256 = "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e"
SCALE = 1 << 24
MAX_GAIN_RAW = (1 << 32) - 1
F = Fraction


class CheckError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise CheckError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path, limit):
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode), "input is not a regular file")
        require(before.st_size <= limit, "input exceeds the fixed byte limit")
        data = handle.read(limit + 1)
        after = os.fstat(handle.fileno())
    require(len(data) == before.st_size, "input length changed while reading")
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, k) == getattr(after, k) for k in fields),
            "input identity changed while reading")
    return data


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def reject_json_constant(_value):
    raise CheckError("nonfinite JSON constant")


def parse_json(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=no_duplicate_keys,
                      parse_constant=reject_json_constant)


def write_bytes_new(path, data):
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def write_json_new(path, obj):
    data = (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + "\n").encode("utf-8")
    write_bytes_new(path, data)
    return {"file": path.name, "bytes": len(data), "sha256": digest(data)}


def approximate(value):
    """Display only. Exact decisions never use this rounded decimal string."""
    with localcontext() as ctx:
        ctx.prec = 30
        return str(Decimal(value.numerator) / Decimal(value.denominator))


def rational(value):
    value = F(value)
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator),
            "decimal_display_not_a_bound": approximate(value)}


def rational_list(values):
    return [rational(value) for value in values]


def ceil_sqrt(value):
    require(value >= 0, "negative square-root argument")
    root = math.isqrt(value.numerator // value.denominator)
    if root * root * value.denominator < value.numerator:
        root += 1
    require(F(root * root) >= value, "integer square-root upper check failed")
    require(root == 0 or F((root - 1) ** 2) < value,
            "integer square-root minimality check failed")
    return root


def unique_named(entries, label):
    result = {}
    for entry in entries:
        name = entry["name"]
        require(type(name) is str and name not in result, label + " has duplicate names")
        result[name] = entry
    return result


def decode_npy_v1(data, expected_shape):
    require(data[:8] == b"\x93NUMPY\x01\x00", "NPY is not version 1.0")
    require(len(data) >= 10, "truncated NPY header")
    header_size = struct.unpack("<H", data[8:10])[0]
    require(0 < header_size <= 4096, "NPY header length outside profile")
    offset = 10 + header_size
    require(offset <= len(data) and offset % 16 == 0, "invalid NPY header alignment")
    header_bytes = data[10:offset]
    require(header_bytes.endswith(b"\n"), "NPY header lacks its terminating newline")
    expression = ast.parse(header_bytes.decode("latin1").strip(), mode="eval")
    require(isinstance(expression.body, ast.Dict), "NPY header is not a dictionary")
    header_keys = [ast.literal_eval(key) for key in expression.body.keys]
    require(len(header_keys) == len(set(header_keys)) == 3,
            "NPY header has duplicate or unexpected keys")
    header = ast.literal_eval(expression)
    require(set(header) == {"descr", "fortran_order", "shape"}, "NPY header keys differ")
    require(header["descr"] == "<f4", "NPY dtype is not little-endian float32")
    require(header["fortran_order"] is False, "NPY is not C-order")
    shape = header["shape"]
    require(type(shape) is tuple and all(type(k) is int and k > 0 for k in shape),
            "NPY shape is not a positive integer tuple")
    require(list(shape) == expected_shape, "NPY shape differs from the frozen inventory")
    payload = data[offset:]
    require(len(payload) == math.prod(shape) * 4, "NPY payload length differs from shape")
    values = []
    for (value,) in struct.iter_unpack("<f", payload):
        require(math.isfinite(value), "nonfinite F32 tensor value")
        values.append(value)
    return payload, values, header_size


def tensor_norm(values, shape):
    absolute = [abs(F.from_float(value)) for value in values]
    if len(shape) == 1:
        return max(absolute), "maximum_absolute_coordinate"
    require(len(shape) == 2, "tensor rank outside the fixed profile")
    rows, columns = shape
    return max(sum(absolute[row * columns:(row + 1) * columns], F(0))
               for row in range(rows)), "maximum_absolute_row_sum"


def verify_and_measure(npz_data, manifest, identities):
    inventory = identities["original_parameter_inventory"]
    listed = unique_named(inventory["tensors"], "public inventory")
    declared = unique_named(manifest["tensors"], "private manifest")
    require(len(listed) == len(declared) == 32, "expected exactly 32 tensors")
    require(set(listed) == set(declared), "manifest and public tensor names differ")
    require(inventory["scalars"] == 37212, "public scalar count differs")
    require(manifest["format"] == "npy-v1-f32le", "manifest format differs")
    require(manifest["metadata"]["config"] == identities["config"], "config differs")
    for key in ("source_profile_id", "source_profile_sha256"):
        require(manifest["metadata"][key] == identities[key], "source profile identity differs")
    source_hashes = manifest["metadata"]["source"]["normalized_sha256"]
    require(source_hashes == {"model.py": MODEL_SHA256, "config.py": CONFIG_SHA256},
            "manifest source bytes differ from the derivation source")
    counts = manifest["counts"]
    require(counts["parameter_scalars"] == counts["materialized_scalars"] == 37212,
            "manifest scalar count differs")
    require(counts["buffer_scalars"] == counts["nonzero_buffer_scalars"] == 0,
            "unexpected buffer scalars")
    require(counts["chunks"] == 32, "manifest chunk count differs")
    records = []
    block_norms = {}
    scalar_count = 0
    nonzero_count = 0
    npy_bytes = 0
    with zipfile.ZipFile(io.BytesIO(npz_data), "r") as archive:
        members = archive.infolist()
        names = [member.filename for member in members]
        expected_names = {name + ".npy" for name in listed}
        require(len(names) == len(set(names)) == 32 and set(names) == expected_names,
                "NPZ member set differs or contains duplicates")
        for member in members:
            name = member.filename[:-4]
            expected = listed[name]
            declared_tensor = declared[name]
            shape = expected["shape"]
            require(type(shape) is list and all(type(k) is int and k > 0 for k in shape),
                    "public shape is invalid")
            numel = math.prod(shape)
            require(expected["dtype"] == "float32" and expected["bytes"] == 4 * numel,
                    "public dtype or raw size differs")
            require(expected["requires_grad"] is False and expected["grad_none"] is True,
                    "original qualification was not the expected inference-only inventory")
            require(declared_tensor["dtype"] == "<f4" and declared_tensor["shape"] == shape,
                    "manifest tensor dtype or shape differs")
            require(declared_tensor["category"] == "parameter" and declared_tensor["numel"] == numel,
                    "manifest tensor category or scalar count differs")
            require(declared_tensor["payload_sha256"] == expected["sha256"],
                    "manifest and public raw tensor identities differ")
            chunks = declared_tensor["chunks"]
            require(len(chunks) == 1 and chunks[0]["offset"] == 0 and chunks[0]["count"] == numel,
                    "manifest chunk layout differs from the known profile")
            require(not member.is_dir() and member.flag_bits == 0,
                    "NPZ member has unsupported flags")
            require(member.compress_type == zipfile.ZIP_STORED,
                    "NPZ compression differs from the frozen profile")
            require(member.file_size == member.compress_size and
                    expected["bytes"] < member.file_size <= expected["bytes"] + 4106,
                    "NPZ member size is outside the fixed profile")
            data = archive.read(member)  # ZipFile also checks each member's CRC.
            payload, values, header_size = decode_npy_v1(data, shape)
            require(digest(payload) == expected["sha256"], "raw tensor SHA256 mismatch")
            observed_nonzero = sum(value != 0.0 for value in values)
            require(observed_nonzero == declared_tensor["nonzero"] == chunks[0]["nonzero"],
                    "manifest nonzero count differs")
            scalar_count += numel
            nonzero_count += observed_nonzero
            npy_bytes += len(data)
            record = {"name": name, "shape": shape, "raw_bytes": len(payload),
                      "raw_sha256": digest(payload), "all_finite": True,
                      "scalar_count": numel, "nonzero_count": observed_nonzero,
                      "npy_version": "1.0", "npy_descr": "<f4", "c_order": True,
                      "npy_header_bytes": header_size, "npy_member_sha256": digest(data),
                      "raw_sha_matched_public_inventory_and_manifest": True,
                      "manifest_chunk_file_sha_recomputed": False}
            if name.startswith("blocks."):
                norm, kind = tensor_norm(values, shape)
                block_norms[name] = norm
                record.update({"research_domain_role": "variable_block_parameter",
                               "norm_kind": kind, "observed_norm": rational(norm)})
            else:
                record["research_domain_role"] = "fixed_input_or_excluded_head"
            records.append(record)
    require(scalar_count == 37212 and len(block_norms) == 16, "decoded tensor total differs")
    require(nonzero_count == counts["nonzero_parameter_scalars"], "nonzero total differs")
    require(npy_bytes == counts["physical_bytes"], "uncompressed NPY byte total differs")
    validation = {"schema": "hepta.cell.checkpoint-tensor-validation.v1",
                  "tensor_count": len(records), "scalar_count": scalar_count,
                  "nonzero_scalar_count": nonzero_count, "all_values_finite": True,
                  "uncompressed_npy_bytes": npy_bytes, "tensors": records,
                  "original_inventory_summary_sha256_reference": inventory["sha256"],
                  "original_inventory_summary_digest_recomputed": False,
                  "manifest_chunk_file_digests_recomputed": False,
                  "reason": "NPZ tensor-shaped NPY members are not the original manifest chunk files; raw payloads and both whole input files are verified."}
    return block_norms, validation


def q24_upper(value, contractive):
    require(value >= 0, "cannot quantize a negative gain")
    raw = (value.numerator * SCALE + value.denominator - 1) // value.denominator
    quantized = F(raw, SCALE)
    require(value <= quantized < value + F(1, SCALE), "Q24 upward rounding check failed")
    limit = SCALE - 1 if contractive else MAX_GAIN_RAW
    return {"raw_integer": str(raw), "scale": SCALE,
            "rounding": "ceil(exact_fraction * 2**24)",
            "quantized_value": rational(quantized), "exact_upper_check": True,
            "representable_as_u64": raw < 1 << 64,
            "individual_guard_field_domain_ok": raw <= limit,
            "individual_field_max_raw": str(limit),
            "clipped": False, "kernel_called": False}


def minimum_horizon(constant, rate):
    require(constant >= 1 and 0 < rate < 1, "invalid envelope for horizon search")
    comparisons = 0

    def compare(exponent):
        nonlocal comparisons
        comparisons += 1
        left = constant.numerator * pow(rate.numerator, exponent)
        right = constant.denominator * pow(rate.denominator, exponent)
        return left < right, left.bit_length(), right.bit_length()

    low, high = 0, 1
    require(not compare(low)[0], "N=0 unexpectedly has a strict envelope reduction")
    while not compare(high)[0]:
        low, high = high, high * 2
        require(high <= 262144, "horizon search exceeds the bounded analysis profile")
    while high - low > 1:
        middle = (low + high) // 2
        if compare(middle)[0]:
            high = middle
        else:
            low = middle
    before = compare(high - 1)
    at = compare(high)
    require(not before[0] and at[0], "adjacent exact horizon inequalities failed")
    with localcontext() as ctx:
        ctx.prec = 30
        c = Decimal(constant.numerator) / Decimal(constant.denominator)
        r = Decimal(rate.numerator) / Decimal(rate.denominator)
        display_before = str(c * r ** (high - 1))
        display_at = str(c * r ** high)
    return {"schema": "hepta.cell.checkpoint-minimum-envelope-horizon.v1",
            "minimum_nonnegative_integer_N": high,
            "definition": "minimum N with C * r**N < 1, not a measured trajectory convergence time",
            "C": rational(constant), "r": rational(rate),
            "comparison_method": "C_num * r_num**N < C_den * r_den**N using exact Python integers",
            "search_method": "doubling bracket then monotone integer binary search; adjacent exact checks",
            "exact_integer_comparison_count": comparisons,
            "at_N_minus_1": {"exponent": high - 1, "C_times_r_power_ge_one": not before[0],
                             "left_integer_bits": before[1], "right_integer_bits": before[2],
                             "decimal_display_not_a_bound": display_before},
            "at_N": {"exponent": high, "C_times_r_power_lt_one": at[0],
                     "left_integer_bits": at[1], "right_integer_bits": at[2],
                     "decimal_display_not_a_bound": display_at},
            "large_power_numerators_or_denominators_serialized": False}


def derive_profile(config, norms):
    require(config["layers"] == 2 and config["width"] == 64 and config["input_dim"] == 32,
            "configuration dimensions differ from the fixed profile")
    require(config["bias"] is True and config["residual_scale"] is None,
            "bias/default residual configuration differs")
    epsilon = F.from_float(config["rms_eps"])
    dt_min = F.from_float(config["dt_min"])
    dt_max = F.from_float(config["dt_max"])
    require(epsilon > 0 and 0 < dt_min <= dt_max, "invalid epsilon or duration interval")
    width, depth = config["width"], config["layers"]
    rms_N = ceil_sqrt(F(width) / epsilon)
    B = ceil_sqrt(F(width)) + 1
    require(B == 9, "unexpected normalized input plus bias bound")
    rho_bar = F(1)
    # This is an analysis upper bound, not an assignment to model configuration.
    rho_python_display = depth ** -.5
    require(0 < F.from_float(rho_python_display) <= rho_bar,
            "default residual display falls outside the conservative bound")
    q = F(1) / (1 + dt_min / 2)
    Ld = F(3, 2) * min(dt_max / 2, F(1))
    Lt = (dt_max - dt_min) / 4
    r = (1 + q) / 2
    require(0 < q < r < 1, "invalid common contraction envelope")
    layer_values = []
    layer_records = []
    domain_caps = []
    for layer in range(depth):
        A = {kind: norms[f"blocks.{layer}.{kind}.weight"]
             for kind in ("drive", "time", "gate", "out")}
        bias = {kind: norms[f"blocks.{layer}.{kind}.bias"]
                for kind in ("drive", "time", "gate", "out")}
        K = rms_N * (Ld * A["drive"] + Lt * A["time"])
        U = B * (Ld + Lt)
        G = F(1, 4) * A["gate"] * rms_N
        V = F(B, 4)
        R = 1 + rho_bar * A["out"] * (6 * K + F(15, 4) * G)
        S = 6 * rho_bar * A["out"] * q
        J = rho_bar * (A["out"] * (6 * U + F(15, 4) * V) + F(19, 4))
        values = {"K": K, "U": U, "G": G, "V": V, "R": R, "S": S, "J": J}
        layer_values.append(values)
        layer_records.append({"layer_index_zero_based": layer,
                              **{key: rational(value) for key, value in values.items()}})
        domain_caps.append({"layer_index_zero_based": layer,
                            "matrix_infinity_caps": {key: rational(value) for key, value in A.items()},
                            "bias_infinity_caps": {key: rational(value) for key, value in bias.items()}})
    D = [F(0)]
    for layer in range(depth):
        D.append(layer_values[layer]["R"] * D[-1] + layer_values[layer]["J"])
    T = [[F(0) for _ in range(depth)] for _ in range(depth)]
    A_par = []
    for layer in range(depth):
        T[layer][layer] = q
        for lower in range(layer):
            propagation = math.prod(layer_values[k]["R"] for k in range(lower + 1, layer))
            T[layer][lower] = layer_values[layer]["K"] * layer_values[lower]["S"] * propagation
        A_par.append(layer_values[layer]["U"] + layer_values[layer]["K"] * D[layer])
    v = []
    for layer in range(depth):
        lower_sum = sum((T[layer][j] * v[j] for j in range(layer)), F(0))
        v.append(1 + lower_sum / (r - q))
    Tv = [sum((T[layer][j] * v[j] for j in range(depth)), F(0)) for layer in range(depth)]
    margin = [r * v[layer] - Tv[layer] for layer in range(depth)]
    require(all(value == r - q > 0 for value in margin), "weighted contraction identity failed")
    gamma = max(Tv[layer] / v[layer] for layer in range(depth))
    alpha = max(A_par[layer] / v[layer] for layer in range(depth))
    C = max(v) / min(v)
    physical_q = max(sum(row, F(0)) for row in T)
    physical_alpha = max(A_par)
    require(0 <= gamma < r < 1 and alpha >= 0 and C >= 1, "derived gain checks failed")
    horizon = minimum_horizon(C, r)
    profile = {
        "schema": "hepta.cell.checkpoint-rational-gain-profile.v1",
        "arithmetic": "exact Fraction for all bound construction; decimal strings are display only",
        "configuration": {"layers": depth, "width": width,
                          "epsilon_exact_python_float": rational(epsilon),
                          "epsilon_python_hex": config["rms_eps"].hex(),
                          "dt_min_exact_python_float": rational(dt_min),
                          "dt_max_exact_python_float": rational(dt_max),
                          "rho_source_default_expression": "layers ** -.5",
                          "rho_default_python_display_not_used_as_bound": rho_python_display,
                          "rho_analysis_upper_bound": rational(rho_bar),
                          "rho_bound_basis": "1/sqrt(layers) <= 1 for layers >= 1; no config mutation"},
        "domain": {"status": "research domain defined by observed norm caps; not production mutation policy",
                   "center": "zero-centered matrix norm balls and bias infinity balls",
                   "caps_equal_observed_checkpoint_norms": True, "caps_adjusted_after_results": False,
                   "input_projection_and_config_fixed": True, "heads_excluded_from_state_map": True,
                   "common_external_input_required": True, "state_box": "[0,1]^(2*width) per layer",
                   "parameter_snapshot_fixed_within_each_token": True,
                   "actual_G_preserves_domain": None, "caps": domain_caps},
        "P12": {"rms_lipschitz_integer_N": rms_N, "B_normalized_input_plus_bias": B,
                "N_square_epsilon_minus_width": rational(rms_N * rms_N * epsilon - width),
                "previous_integer_square_epsilon_minus_width": rational((rms_N - 1) ** 2 * epsilon - width),
                "N_is_minimal_integer_verified_exactly": True,
                "local_q_l": rational(q), "L_drive": rational(Ld), "L_time_pre": rational(Lt),
                "comparison_r": rational(r)},
        "P3_to_P6_layers": layer_records,
        "P7_D_activation_parameters": rational_list(D),
        "P7_D_indexing": "D[0]=D_1=0; D[l+1]=R_l*D[l]+J_l; final entry bounds final hidden input",
        "P8_T": [rational_list(row) for row in T], "P8_A_parameter_column": rational_list(A_par),
        "ordinary_infinity": {"state_comparison_gain": rational(physical_q),
                              "parameter_to_state_gain": rational(physical_alpha),
                              "one_step_comparison_gain_less_than_one": physical_q < 1},
        "weighted_infinity": {"definition": "E=max_l e_l/v_l", "v": rational_list(v),
                              "r_v_minus_T_v": rational_list(margin), "gamma": rational(gamma),
                              "alpha": rational(alpha), "C_v_max_over_v_min": rational(C),
                              "gamma_strictly_below_r_exactly": True,
                              "q_for_coupled_comparison_is_gamma_not_local_q": True},
        "Q24": {"local_q_l_information_only": q24_upper(q, True),
                "coupled_q_gamma": q24_upper(gamma, True),
                "conservative_r_alternative": q24_upper(r, True),
                "weighted_alpha": q24_upper(alpha, False),
                "beta": None, "p": None, "small_gain_predicate_evaluated": False,
                "joint_guard_qualification": None, "native_kernel_calls": 0},
        "interpretation": {"initial_state_forgetting": "conditional ideal-real open-loop envelope on the declared common domain",
                           "parameter_perturbation": "E_next <= gamma*E + alpha*d_theta",
                           "checkpoint_forward_measurement": False, "actual_model_quality_measurement": False,
                           "floating_point_execution_error_qualified": False,
                           "closed_loop_learning_convergence_established": False,
                           "production_adoption": False},
    }
    return profile, horizon


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identities", required=True, type=Path)
    parser.add_argument("--private-directory", required=True, type=Path)
    parser.add_argument("--output-directory", required=True, type=Path)
    args = parser.parse_args()
    # Never reuse, overwrite, or erase a prior attempt, including a failed one.
    args.output_directory.mkdir(parents=False, exist_ok=False)
    output = args.output_directory
    started_wall = time.perf_counter()
    started_cpu = time.process_time()
    started_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        source_data = read_regular(Path(__file__), 131072)
        write_bytes_new(output / "derive_checkpoint_gain.py", source_data)
        identity_data = read_regular(args.identities, 1048576)
        require(digest(identity_data) == IDENTITIES_SHA256, "public input identities SHA256 differs")
        identities = parse_json(identity_data)
        require(identities["schema"] == "hepta.cell.checkpoint-gain-input-identities.v1",
                "public identity schema differs")
        require(identities["source_commit"] == SOURCE_COMMIT and identities["raw_weights_published"] is False,
                "public identity source or publication scope differs")
        write_bytes_new(output / "INPUT_IDENTITIES.json", identity_data)
        input_receipts = {}
        private_data = {}
        for key in ("parameters_npz", "manifest"):
            reference = identities[key]
            name = reference["name"]
            require(Path(name).name == name, "private input name is not a basename")
            data = read_regular(args.private_directory / name, 2097152)
            require(len(data) == reference["bytes"] and digest(data) == reference["sha256"],
                    "private whole-file size or SHA256 differs")
            private_data[key] = data
            input_receipts[key] = {"name": name, "bytes": len(data), "sha256": digest(data),
                                   "source_read_only": True, "copied_to_output": False}
        manifest = parse_json(private_data["manifest"])
        norms, validation = verify_and_measure(private_data["parameters_npz"], manifest, identities)
        profile, horizon = derive_profile(identities["config"], norms)
        output_receipts = [write_json_new(output / "TENSOR_VALIDATION.json", validation),
                           write_json_new(output / "PROFILE.json", profile),
                           write_json_new(output / "MINIMUM_HORIZON.json", horizon)]
        forbidden = sorted(name for name in sys.modules
                           if name.split(".")[0] in {"torch", "numpy", "jax", "tensorflow"})
        require(not forbidden, "unexpected model or array library was loaded")
        result = {"schema": "hepta.cell.checkpoint-gain-run.v1", "status": "passed",
                  "started_utc": started_utc, "input_identities_sha256": digest(identity_data),
                  "script_sha256": digest(source_data), "source_commit": SOURCE_COMMIT,
                  "input_receipts": input_receipts, "output_receipts": output_receipts,
                  "cost": {"wall_seconds_before_final_receipt": time.perf_counter() - started_wall,
                           "process_cpu_seconds_before_final_receipt": time.process_time() - started_cpu,
                           "max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                           "model_forward_calls": 0, "training_steps": 0,
                           "native_hia_kernel_calls": 0, "optimizer_calls": 0},
                  "runtime": {"python": sys.version, "platform": platform.platform(),
                              "forbidden_model_or_array_modules_loaded": forbidden},
                  "verification": {"all_32_raw_tensor_identities_matched": True,
                                   "all_37212_f32_values_finite": True,
                                   "all_bound_arithmetic_exact": True,
                                   "minimum_horizon_adjacent_integer_checks_passed": True},
                  "publication": {"raw_weights_written": False, "private_manifest_written": False,
                                  "aggregate_norms_and_public_identities_only": True},
                  "beta": None, "p": None, "production_adoption": False}
        write_json_new(output / "RESULT.json", result)
        print(json.dumps({"status": "passed", "output_directory": str(output),
                          "tensor_count": 32, "scalar_count": 37212,
                          "rms_lipschitz_integer_N": profile["P12"]["rms_lipschitz_integer_N"],
                          "minimum_envelope_horizon_N": horizon["minimum_nonnegative_integer_N"],
                          "native_hia_kernel_calls": 0}, sort_keys=True))
        return 0
    except BaseException as exc:
        # Preserve all completed public files. Do not serialize tensor values or
        # the private manifest, including on failure.
        failure = {"schema": "hepta.cell.checkpoint-gain-failure.v1", "status": "failed",
                   "started_utc": started_utc, "exception_type": type(exc).__name__,
                   "message": str(exc), "wall_seconds": time.perf_counter() - started_wall,
                   "process_cpu_seconds": time.process_time() - started_cpu,
                   "model_forward_calls": 0, "training_steps": 0,
                   "native_hia_kernel_calls": 0, "raw_weights_written": False}
        write_json_new(output / "FAILURE.json", failure)
        print(json.dumps({"status": "failed", "exception_type": type(exc).__name__,
                          "output_directory": str(output)}, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
