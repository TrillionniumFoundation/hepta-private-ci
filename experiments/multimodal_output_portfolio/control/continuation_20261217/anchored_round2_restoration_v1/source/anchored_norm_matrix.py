"""Fresh anchored masked bases with a received total-radius allowance.

Integer norms and dyadic scaling certify represented column bounds, not hard
codec gradients. Prepared statically; ROOT alone executes the fixed contract.
"""
import hashlib
import math
import os
from pathlib import Path
import struct
import sys
from fractions import Fraction as F

import torch

P, ROWS, CHUNK = 827123, 48, 4096
MODEL_ROWS = 195
PROTECTED_NAMES = ("adapter_w", "adapter_b", "head0_w", "head0_b")
PROTECTED_RANGES = ((0, 12288, "adapter_w"), (12288, 12304, "adapter_b"),
                    (14387, 277555, "head0_w"), (277555, 294003, "head0_b"))
PROTECTED_WORDS, FREE_WORDS = 291920, 535203
LAW_ORDER = ("continuous_q", "fine64_q", "legacy_hamilton16")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def finite(value, label):
    need(value.device.type == "cpu" and bool(torch.isfinite(value).all()), label + " finite CPU")


def scalar(value, label):
    value = float(value)
    need(math.isfinite(value), label + " finite")
    return value


def hexes(values):
    values = list(values)
    need(all(math.isfinite(float(x)) for x in values), "finite F64 words")
    return struct.pack("<" + str(len(values)) + "d", *values).hex()


def frac(pair):
    need(type(pair) is list and len(pair) == 2, "original rational pair")
    return F(int(pair[0]), int(pair[1]))


def rational(value):
    value = F(value)
    return [str(value.numerator), str(value.denominator)]


def f32_vector(raw):
    need(sys.byteorder == "little" and len(raw) == 4 * P, "whole native little-endian F32 row")
    value = torch.frombuffer(bytearray(raw), dtype=torch.float32)
    need(tuple(value.shape) == (P,), "complete vector shape")
    finite(value, "F32 vector")
    return value


def validate_protected_layout(layout):
    need(type(layout) is dict and layout.get("parameters") == P, "complete original layout")
    rows = {row["name"]: row for row in layout["layout"]}
    need(len(rows) == 16 and len(layout["layout"]) == 16, "all original parameter blocks")
    for left, right, name in PROTECTED_RANGES:
        row = rows[name]
        need(row["offset"] == 4 * left and row["bytes"] == 4 * (right - left),
             "text-safe projection matches exact original block offsets")
    need(sum(right - left for left, right, _ in PROTECTED_RANGES) == PROTECTED_WORDS
         and P - PROTECTED_WORDS == FREE_WORDS, "complete protected/free word partition")
    return {"protected_names": list(PROTECTED_NAMES),
            "protected_ranges_words": [[a, b, n] for a, b, n in PROTECTED_RANGES],
            "protected_words": PROTECTED_WORDS, "free_words": FREE_WORDS,
            "projection_before_column_scaling": True,
            "actual_checkpoint_protected_bytes_must_be_copied": True}


def mask_full_vector(value):
    need(value.dtype == torch.float64 and value.device.type == "cpu"
         and tuple(value.shape) == (P,) and not value.requires_grad, "full detached F64 mask input")
    for left, right, _ in PROTECTED_RANGES:
        value[left:right].zero_()
    return value


def mask_basis_block(value, start):
    need(value.dtype == torch.float64 and value.device.type == "cpu" and value.ndim == 2
         and value.shape[0] == ROWS and 0 <= start < P
         and 1 <= value.shape[1] <= CHUNK and start + value.shape[1] <= P,
         "complete coefficient block mask input")
    end = start + value.shape[1]
    for left, right, _ in PROTECTED_RANGES:
        first, last = max(left, start), min(right, end)
        if first < last:
            value[:, first - start:last - start].zero_()
    return value


def upper_float(value):
    need(isinstance(value, F) and -1 <= value <= 1, "bounded exact signed deficit")
    rounded = float(value)
    if F.from_float(rounded) < value:
        rounded = math.nextafter(rounded, math.inf)
    need(math.isfinite(rounded) and F.from_float(rounded) >= value
         and F.from_float(math.nextafter(rounded, -math.inf)) < value,
         "least binary64 upper endpoint, including signed negative slack")
    return rounded


def headroom(theta):
    need(theta.dtype == torch.float64 and tuple(theta.shape) == (P,)
         and bool((theta.abs() <= 4).all()), "original represented box4 theta")
    value = torch.where(theta.abs() <= 3, torch.ones_like(theta), 4 - theta.abs())
    need(bool((value >= 0).all()) and bool((value <= 1).all()), "exact dyadic headroom")
    return value


def ceil_power_two(value):
    value = scalar(value, "basis scaling input")
    need(value >= 1, "positive bounded basis scaling")
    mantissa, exponent = math.frexp(value)
    exponent = exponent - 1 if mantissa == 0.5 else exponent
    scale = math.ldexp(1.0, exponent)
    need(math.isfinite(scale) and scale >= value and (scale == 1 or scale / 2 < value),
         "least power of two upper scale")
    return scale, exponent



def exact_square_sum(value, check, label):
    """Exact sum(value**2), using only bounded int64 bin additions."""
    need(value.dtype == torch.float64 and value.device.type == "cpu"
         and value.ndim == 1 and 1 <= value.numel() <= P and value.is_contiguous()
         and not value.requires_grad, "bounded contiguous CPU F64 norm input")
    finite(value, "norm input")
    check()
    size = value.numel()
    absolute_words = torch.bitwise_and(value.view(torch.int64), (1 << 63) - 1)
    active = absolute_words[absolute_words != 0]  # +0 and -0 both excluded.
    exponent = torch.bitwise_and(torch.bitwise_right_shift(active, 52), 2047)
    need(bool(((exponent >= 852) & (exponent <= 1150)).all()),
         "nonzero hg words are normal, unbiased E in [-171,127]")
    index = exponent - 852
    mantissa = torch.bitwise_and(active, (1 << 52) - 1) + (1 << 52)
    need(index.dtype == mantissa.dtype == torch.int64
         and index.shape == mantissa.shape, "exact normal-word indexing")
    a = torch.bitwise_and(mantissa, (1 << 18) - 1)
    b = torch.bitwise_and(torch.bitwise_right_shift(mantissa, 18), (1 << 18) - 1)
    c = torch.bitwise_right_shift(mantissa, 36)
    need(bool(((a >= 0) & (a < (1 << 18))).all())
         and bool(((b >= 0) & (b < (1 << 18))).all())
         and bool(((c >= 0) & (c < (1 << 17))).all()), "18/18/17 bit limbs")
    parts = (a * a, 2 * a * b, b * b + 2 * a * c, 2 * b * c, c * c)
    bins = torch.zeros((5, 299), dtype=torch.int64, device="cpu")
    for part in parts:
        check()
        need(part.dtype == torch.int64 and part.shape == index.shape
             and bool(((part >= 0) & (part < (1 << 37))).all()),
             "each square limb coefficient below 2^37")
    source = torch.stack(parts, dim=0)
    indices = index.unsqueeze(0).expand(5, -1)  # Read-only stride-zero view.
    need(source.dtype == indices.dtype == torch.int64
         and source.device.type == indices.device.type == "cpu"
         and source.shape == indices.shape == (5, active.numel()),
         "five exact coefficient lanes and read-only matching indices")
    check()
    bins.scatter_add_(1, indices, source)
    del source, indices
    for r in range(5):
        need(bool(((bins[r] >= 0) & (bins[r] < (1 << 57))).all()),
             "positive int64 bin sum below 2^57, no overflow")
    integers = bins.tolist()
    numerator = 0
    for r, row in enumerate(integers):
        check()
        need(len(row) == 299, "every exponent bin retained")
        for bucket, value in enumerate(row):
            need(type(value) is int and 0 <= value < (1 << 57), "exact integer bin export")
            numerator += value << (2 * bucket + 18 * r)
    need(0 <= numerator < (1 << 722), "complete squared-norm grid range")
    record = {"label": label, "coordinate_words": size, "nonzero_words": active.numel(),
              "E_min": -171, "E_max": 127, "mantissa_limb_bits": [18, 18, 17],
              "coefficient_shifts": [0, 18, 36, 54, 72], "integer_bins": integers,
              "grid_denominator_power": 446, "grid_numerator": str(numerator),
              "exact_square_sum": rational(F(numerator, 1 << 446)),
              "integer_scatter_calls": 1, "integer_coefficient_lanes": 5,
              "expanded_index_is_read_only": True,
              "additional_stack_int64_words": 5 * active.numel(),
              "float_norm_used_for_scale": False}
    return numerator, record


def least_l2_scale(gmax, numerator, rho_numerator):
    """Fixed 298 dyadic comparisons, no float sqrt or reduction-based norm."""
    need(type(rho_numerator) is int and 1 <= rho_numerator <= 127, "admitted remaining radius numerator")
    gmax = scalar(gmax, "native F32 maximum")
    need(0 <= gmax < 2 ** 128 and type(numerator) is int and 0 <= numerator < (1 << 722),
         "original F32/headroom bounds")
    if gmax == 0:
        need(numerator == 0, "zero gradient has zero headroom norm")
        return 1.0, 0, {"zero_gradient": True, "tested_exponents": 0,
                        "scale_is_canonical_zero_case": True}
    need(gmax >= 2 ** -149, "nonzero native F32 minimum")
    maximum = F.from_float(gmax)
    chosen = None
    for exponent in range(-149, 149):
        scale = math.ldexp(1.0, exponent)
        gradient_ok = F.from_float(scale) >= maximum
        norm_ok = (rho_numerator * rho_numerator << (2 * exponent + 446)) >= ((1 << 20) * numerator)
        if gradient_ok and norm_ok and chosen is None:
            chosen = exponent
    need(chosen is not None, "a finite dyadic scale exists in the fixed menu")
    scale = math.ldexp(1.0, chosen)
    previous = math.ldexp(1.0, chosen - 1)
    current_g = F.from_float(scale) >= maximum
    current_n = (rho_numerator * rho_numerator << (2 * chosen + 446)) >= ((1 << 20) * numerator)
    previous_g = F.from_float(previous) >= maximum
    previous_n = (rho_numerator * rho_numerator << (2 * (chosen - 1) + 446)) >= ((1 << 20) * numerator)
    need(current_g and current_n and not (previous_g and previous_n), "exact least-scale witness")
    return scale, chosen, {"zero_gradient": False, "tested_exponents": 298,
           "exponent_range": [-149, 148], "gradient_max_exact": rational(maximum),
           "current_gradient_pass": current_g, "current_norm_pass": current_n,
           "previous_gradient_pass": previous_g, "previous_norm_pass": previous_n,
           "nominal_L2_radius": [str(rho_numerator), "1024"], "actual_F32_norm_gate_unchanged": ["1", "8"]}


def ceil_positive_power_two(value):
    value = scalar(value, "positive coordinate scale")
    need(value > 0, "positive scale rule without a floor at one")
    mantissa, exponent = math.frexp(value)
    exponent = exponent - 1 if mantissa == 0.5 else exponent
    scale = math.ldexp(1.0, exponent)
    need(math.isfinite(scale) and F.from_float(scale) >= F.from_float(value)
         and F.from_float(scale) / 2 < F.from_float(value), "least positive dyadic gamma")
    return scale, exponent


def fixed_norm_functional_contract(check, observe):
    largest_f32 = math.ldexp(2.0 - 2.0 ** -23, 127)
    fixtures = (
        ("zero_and_signed_zero", (0.0, -0.0), 0.0, 0),
        ("unit", (1.0,), 1.0, 4),
        ("positive_negative", (1.0, -1.0), 1.0, 4),
        ("rho_equality", (127 / 1024,), 127 / 1024, 0),
        ("half_rho_equality", (127 / 2048,), 127 / 2048, -1),
        ("smallest_hg", (2.0 ** -171,), 2.0 ** -149, -149),
        ("largest_f32", (largest_f32,), largest_f32, 132),
        ("mixed_exponents", (1.5, -(2.0 ** -30), 2.0 ** 80, -(2.0 ** -171)),
         2.0 ** 80, 84),
    )
    records = []
    for name, values, gmax, expected in fixtures:
        check()
        vector = torch.tensor(values, dtype=torch.float64, device="cpu")
        with observe.phase("norm", "fixture:" + name):
            numerator, norm_record = exact_square_sum(vector, check, "fixture:" + name)
        reference = sum((F.from_float(x) ** 2 for x in values), F(0))
        need(F(numerator, 1 << 446) == reference, "independent direct Fraction norm fixture")
        scale, exponent, witness = least_l2_scale(gmax, numerator, 127)
        need(exponent == expected and F.from_float(scale) == F(2) ** expected,
             "independently specified least dyadic fixture")
        records.append({"name": name, "input_f64_hex": hexes(values),
                        "gradient_max_f64_hex": hexes([gmax]),
                        "exact_direct_fraction_reference": rational(reference),
                        "expected_scale_exponent": expected, "passed": True,
                        "norm_record": norm_record, "scale_witness": witness})
    need(len(records) == 8 and sum(len(row[1]) for row in fixtures) == 13,
         "fixed eight fixtures and thirteen words")
    return {"fixed_functional_cases": 8, "input_words": 13,
            "not_neural_or_quality_cases": True, "records": records}

def build_coefficients(theta_raw, gradient_records, read_gradient, root, check, progress, observe, rho_numerator):
    need(type(rho_numerator) is int and 1 <= rho_numerator <= 127, "positive received remaining radius")
    need(len(gradient_records) == ROWS, "all 48 gradient records")
    theta = f32_vector(theta_raw).double()
    h = headroom(theta)
    scales, basis_records = [], []
    progress["l2_basis_records"] = basis_records
    for k, record in enumerate(gradient_records):
        with observe.phase("basis_row", str(k)):
            check()
            need(record["ordinal"] == k and record["context"] == k // 6
                 and record["modality"] == 1 + (k % 6) // 2
                 and record["family"] == ("continuous_q" if k % 2 == 0 else "legacy_cell"),
                 "immutable context/modality/family gradient order")
            progress.update(stage="l2_basis_metadata", row=k)
            raw = read_gradient(record["file"])
            g = mask_full_vector(f32_vector(raw).double())
            v = h * g
            finite(v, "exact dyadic headroom times native gradient")
            gmax, vmax = float(g.abs().max()), float(v.abs().max())
            with observe.phase("norm", "native:" + str(k)):
                numerator, norm_record = exact_square_sum(v, check, "native:" + str(k))
            scale, exponent, witness = least_l2_scale(gmax, numerator, rho_numerator)
            basis = v / scale
            finite(basis, "new dyadic basis")
            need(bool(((v == 0) | (basis != 0)).all()), "dyadic F64 scaling does not silently underflow a nonzero column word")
            need(bool((basis.abs() <= h).all()) and float(basis.abs().max()) <= rho_numerator / 1024,
                 "new basis headroom and component bounds")
            need(F(numerator, 1 << 446) <= F(rho_numerator, 1024) ** 2 * F.from_float(scale) ** 2,
                 "exact per-basis L2 bound")
            basis_records.append({"row": k, "source_gradient_sha256": record["file"]["sha256"],
                "projected_gradient_all_zero": gmax == 0,
                "headroom_gradient_all_zero": numerator == 0,
                "finite_native_F32_VJP_words_not_a_real_arithmetic_underflow_certificate": True,
                "F64_scale_preserves_each_nonzero_headroom_word": True,
                "scale_pow2_exponent": exponent, "scale_f64_hex": hexes([scale]),
                "max_gradient_f64_hex": hexes([gmax]),
                "max_headroom_gradient_f64_hex": hexes([vmax]),
                "max_basis_f64_hex": hexes([float(basis.abs().max())]),
                "exact_norm": norm_record, "scale_witness": witness,
                "text_projection_before_exact_norm_and_scale": True,
                "nominal_L2_radius": [str(rho_numerator), "1024"],
                "F32_word_image_inclusion_claimed": False})
            scales.append(scale)
            del raw, g, v, basis
    with observe.phase("gram", "all_2304_entries"):
        matrix = torch.zeros((ROWS, ROWS), dtype=torch.float64, device="cpu")
        scale_tensor = torch.tensor(scales, dtype=torch.float64, device="cpu")
        handles, stamps, stream_hashes = [], [], []
        try:
            for record in gradient_records:
                path = Path(root) / record["file"]["name"]
                need(path.resolve() == path and path.is_file(), "created gradient regular path")
                handle = path.open("rb")
                handles.append(handle)
                stream_hashes.append(hashlib.sha256())
                stat = os.fstat(handle.fileno())
                need(stat.st_size == 4 * P, "full gradient stream length")
                stamps.append((stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
            blocks = 0
            for start in range(0, P, CHUNK):
                check()
                width = min(CHUNK, P - start)
                parts = []
                for handle, digest in zip(handles, stream_hashes):
                    raw = handle.read(4 * width)
                    need(len(raw) == 4 * width, "no padding or truncated gradient words")
                    digest.update(raw)
                    parts.append(torch.frombuffer(bytearray(raw), dtype=torch.float32))
                g = torch.stack(parts).double()
                b = mask_basis_block((g * h[start:start + width][None, :]) / scale_tensor[:, None], start)
                block_product = g @ b.T
                finite(block_product, "F64 proxy coefficient block")
                matrix.add_(block_product)
                finite(matrix, "ordered coefficient accumulation")
                blocks += 1
                progress.update(stage="coefficient_stream", completed_blocks=blocks, last_width=width)
            need(blocks == 202 and width == 3827, "fixed 202 exact parameter blocks")
            for handle, stamp, digest, record in zip(handles, stamps, stream_hashes, gradient_records):
                stat = os.fstat(handle.fileno())
                need(handle.read(1) == b"" and stamp ==
                     (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns),
                     "complete stable gradient stream")
                need(digest.hexdigest() == record["file"]["sha256"], "complete original gradient stream SHA256")
        finally:
            for handle in handles:
                handle.close()
        return matrix, scales, {
            "basis": basis_records, "rows": ROWS, "parameter_words": P,
            "chunk_words": CHUNK, "blocks": 202, "last_block_words": 3827,
            "unique_coefficient_matrix_f64_hex": hexes(matrix.reshape(-1).tolist()),
            "float_contraction_not_exact_neural_derivative_certificate": True,
            "nominal_basis_proof": "exact integer norm and least dyadic scale within received remaining radius",
            "stream_sha256_verified_files": 48, "new_VJP_calls_in_this_module": 0,
            "consumed_fresh_anchored_VJP_rows": 48, "reused_old_gradient_rows": 0,
            "contains_projection_of_prior_nominal_family_only": False,
            "new_anchor_new_proxy_new_headroom_and_radius": True,
            "contains_prior_unprojected_family_claimed": False,
            "text_mask_applied_before_new_scale_and_all_contractions": True,
            "F32_word_image_inclusion_claimed": False,
        }


def remaining_radius(parameters, original_raw, anchor_raw, layout):
    """Consume the existing exact endpoint receipt; do not infer from a bool."""
    validate_protected_layout(layout)
    need(type(original_raw) is type(anchor_raw) is bytes
         and len(original_raw) == len(anchor_raw) == 4 * P, "both complete F32 checkpoints")
    original_sha = hashlib.sha256(original_raw).hexdigest()
    anchor_sha = hashlib.sha256(anchor_raw).hexdigest()
    need(original_sha == "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
         and anchor_sha == "d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b",
         "same original total-radius origin and preselected historical anchor")
    need(parameters["normal"] is True and len(parameters["endpoints"]) == 3,
         "complete original independent parameter receipt")
    entry = parameters["endpoints"][1]
    need(entry["normal"] is True and entry["index"] == 1
         and entry["schema"] == "phase-I-anchored-kappa-endpoint-bytes.v1"
         and entry["baseline_sha256"] == original_sha
         and entry["checkpoint_sha256"] == anchor_sha
         and entry["generation_anchor_sha256"] == "0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2"
         and entry["actual_radius_reference"] == "original_theta0"
         and entry["verified_parameter_words"] == P
         and entry["protected_words_checked"] == PROTECTED_WORDS
         and entry["free_RNE_words_checked"] == FREE_WORDS
         and entry["protected_parameter_blocks_byte_identical"] is True,
         "same complete retained F32 parameter endpoint")
    squared = frac(entry["edit_l2_squared"])
    need(0 <= squared <= F(1, 64)
         and entry["actual_L2_at_most_one_eighth"] is True, "exact received anchor norm within original radius")
    protected = []
    for left, right, name in PROTECTED_RANGES:
        before, current = original_raw[4*left:4*right], anchor_raw[4*left:4*right]
        need(before == current, "protected anchor bytes equal theta0, including signed zero")
        protected.append({"name": name, "offset_words": left, "parameter_words": right-left,
                          "sha256": hashlib.sha256(current).hexdigest(), "bitwise_equal": True})
    numerator = squared.numerator << 20
    denominator = squared.denominator
    lower = math.isqrt(numerator // denominator)
    n = lower if lower * lower * denominator == numerator else lower + 1
    need(type(n) is int and 0 <= n <= 128
         and n*n*denominator >= numerator
         and (n == 0 or (n-1)*(n-1)*denominator < numerator), "exact least dyadic norm upper bound")
    record = {
        "schema": "received-original-theta0-radius-allowance.v1",
        "baseline_sha256": original_sha, "anchor_sha256": anchor_sha,
        "received_exact_edit_l2_squared": rational(squared),
        "ceil_1024_times_norm": n, "anchor_norm_upper": [str(n), "1024"],
        "nominal_combined_radius": ["127", "1024"],
        "remaining_radius_numerator": 127-n,
        "positive_nominal_radius": n < 127,
        "actual_final_radius_gate": ["1", "8"],
        "F64_component_error_allowance": ["1", str(1 << 40)],
        "final_F32_component_error_allowance": ["1", str(1 << 23)],
        "unused_nominal_total_radius_margin": ["1", "1024"],
        "triangle_margin_does_not_replace_actual_endpoint_norm_check": True,
        "protected_blocks": protected,
        "source_is_prior_exact_receipt_not_a_new_norm_reconstruction": True,
        "no_positive_allowance_does_not_prove_original_infeasibility": True,
    }
    return max(0, 127-n), record


def compose_direction(theta_raw, gradient_records, scales, coefficients, read_gradient, check, progress, rho_numerator):
    need(type(rho_numerator) is int and 1 <= rho_numerator <= 127, "positive received remaining radius")
    need(len(scales) == len(coefficients) == len(gradient_records) == 48, "complete direction operands")
    need(sum((abs(F.from_float(v)) for v in coefficients), F(0)) <= 1, "exact coefficient L1 admission")
    h = headroom(f32_vector(theta_raw).double())
    direction = torch.zeros(P, dtype=torch.float64, device="cpu")
    trace = []
    for k, (record, scale, coefficient) in enumerate(zip(gradient_records, scales, coefficients)):
        check()
        progress.update(stage="shared_direction", row=k)
        g = mask_full_vector(f32_vector(read_gradient(record["file"])).double())
        basis = (h * g) / scale
        finite(basis, "reconstructed dyadic basis")
        need(float(basis.abs().max()) <= rho_numerator / 1024 and bool((basis.abs() <= h).all()),
             "rechecked full basis component bound; exact L2 norm bound saved separately")
        product = basis * coefficient
        finite(product, "distinct F64 product")
        direction.add_(product)
        finite(direction, "ordered F64 direction sum")
        trace.append({"row": k, "coefficient_f64_hex": hexes([coefficient]),
                      "scale_f64_hex": hexes([scale]),
                      "separate_multiply_then_add": True,
                      "partial_max_abs_f64_hex": hexes([float(direction.abs().max())])})
        del g, basis, product
    bound = rho_numerator / 1024 + 2 ** -40
    need(float(direction.abs().max()) <= bound, "conservative finite direction component guard")
    need(all(bool((direction[a:b] == 0).all()) for a, b, _ in PROTECTED_RANGES),
         "protected direction coordinates are exactly zero")
    return direction, {"order": list(range(48)), "trace": trace,
                       "protected_direction_coordinates_zero": True,
                       "actual_max_abs_f64_hex": hexes([float(direction.abs().max())]),
                       "component_guard_f64_hex": hexes([bound]),
                       "actual_F32_edit_norm_must_be_checked_separately": True}


def make_fresh_lp_input(unique, basis_report, anchor, floors, radius_record, provenance, check):
    """All 96 signed kappa rows use this same current anchored proxy matrix."""
    need(tuple(unique.shape) == (48, 48) and len(floors) == 8, "new fixed matrix/floor shapes")
    finite(unique, "complete new anchored coefficient matrix")
    values = unique.tolist()
    rows = []
    for law in LAW_ORDER:
        saved = anchor["laws"][law]
        need(saved["available"] is True and len(saved["quality"]) == 32, "complete current exact anchor law")
        for context in range(8):
            for mode in range(4):
                check()
                item = saved["quality"][4*context+mode]
                need((item["context"], item["modality"]) == (context, mode), "all current quality positions")
                quality, kappa = frac(item["expected"]), frac(floors[context][mode])
                need(0 <= quality <= 1 and 0 <= kappa <= 1 and frac(item["floor"]) == kappa,
                     "unchanged original kappa with current exact quality")
                index = None if mode == 0 else 6*context+2*(mode-1)+int(law == "legacy_hamilton16")
                if mode == 0:
                    need(quality == kappa == 1, "protected full-support text equality")
                deficit = kappa-quality
                upper = upper_float(deficit)
                magnitude = F(0) if index is None else max(abs(F.from_float(v)) for v in values[index])
                zero = F.from_float(upper) <= -magnitude
                rows.append({"ordinal": len(rows), "law": law, "context": context, "modality": mode,
                    "anchor_quality": rational(quality), "kappa": rational(kappa),
                    "signed_exact_target_deficit": rational(deficit),
                    "represented_deficit_f64_hex": hexes([upper]),
                    "upward_representation_error": rational(F.from_float(upper)-deficit),
                    "unique_gradient_row": index, "row_coefficient_linf_exact": rational(magnitude),
                    "solver_zero_replacement": zero, "redundant_on_L1_ball_and_nonnegative_t": zero,
                    "fine_uses_continuous_proposal_only": law == "fine64_q",
                    "original_scientific_row_retained": True})
    need(len(rows) == 96 and len(basis_report["basis"]) == 48, "complete current proxy to original gate mapping")
    return {"schema": "fresh-anchored-feedback-signed-kappa-LP-data.v1",
        "anchor_checkpoint_sha256": radius_record["anchor_sha256"],
        "original_theta0_sha256": radius_record["baseline_sha256"],
        "unique_A_f64_hex": hexes(unique.reshape(-1).tolist()),
        "basis": basis_report["basis"], "scientific_quality_rows": rows,
        "radius": radius_record, "provenance": provenance,
        "new_VJP_rows": 48, "new_Gram_contractions": 2304,
        "saved_old_A_or_old_VJP_reused": False,
        "actual_hard_quality_gradient_claimed": False,
        "current_anchor_is_shared_across_all_rows": True,
        "no_added_baseline_nonregression_rows": True}


