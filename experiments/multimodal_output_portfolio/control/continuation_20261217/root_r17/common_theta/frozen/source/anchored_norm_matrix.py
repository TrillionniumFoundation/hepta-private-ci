"""Fresh terminal-gradient bases with policy fixed at the common thetaF seed.

Normalize with an integer power of two, then norm the actual represented v.
Tiny-component underflow is reported. Q is the norm of v, not of the rounded
scaled basis. No mathematical property here certifies a hard codec derivative.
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
POLICY_NAMES = ("policy_w", "policy_b")
POLICY_RANGES = ((14272, 14382, "policy_w"), (14382, 14387, "policy_b"))
FROZEN_NAMES = PROTECTED_NAMES + POLICY_NAMES
FROZEN_RANGES = PROTECTED_RANGES + POLICY_RANGES
FROZEN_WORDS, UPDATE_FREE_WORDS = 292035, 535088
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


def f64_vector(raw):
    need(sys.byteorder == "little" and len(raw) == 8 * P, "whole native little-endian F64 row")
    value = torch.frombuffer(bytearray(raw), dtype=torch.float64)
    need(tuple(value.shape) == (P,) and not value.requires_grad, "complete native F64 shape")
    finite(value, "F64 vector")
    return value


def validate_protected_layout(layout):
    need(type(layout) is dict and layout.get("parameters") == P, "complete original layout")
    rows = {row["name"]: row for row in layout["layout"]}
    need(len(rows) == 16 and len(layout["layout"]) == 16, "all original parameter blocks")
    for left, right, name in FROZEN_RANGES:
        row = rows[name]
        need(row["offset"] == 4 * left and row["bytes"] == 4 * (right - left),
             "text-safe projection matches exact original block offsets")
    need(sum(right - left for left, right, _ in PROTECTED_RANGES) == PROTECTED_WORDS
         and P - PROTECTED_WORDS == FREE_WORDS, "complete original protected/free word partition")
    need(sum(right-left for left,right,_ in FROZEN_RANGES) == FROZEN_WORDS
         and P-FROZEN_WORDS == UPDATE_FREE_WORDS, "original protection plus seed-policy freeze")
    return {"protected_names": list(PROTECTED_NAMES),
            "protected_ranges_words": [[a, b, n] for a, b, n in PROTECTED_RANGES],
            "protected_words": PROTECTED_WORDS, "free_words": FREE_WORDS,
            "projection_before_column_scaling": True,
            "actual_checkpoint_protected_bytes_must_be_copied": True,
            "frozen_names": list(FROZEN_NAMES),
            "frozen_ranges_words": [[a,b,n] for a,b,n in FROZEN_RANGES],
            "frozen_words": FROZEN_WORDS, "update_free_words": UPDATE_FREE_WORDS,
            "policy_frozen_to_thetaF_not_theta0": True}


def mask_full_vector(value):
    need(value.dtype == torch.float64 and value.device.type == "cpu"
         and tuple(value.shape) == (P,) and not value.requires_grad, "full detached F64 mask input")
    for left, right, _ in FROZEN_RANGES:
        value[left:right].zero_()
    return value


def mask_basis_block(value, start):
    need(value.dtype == torch.float64 and value.device.type == "cpu" and value.ndim == 2
         and value.shape[0] == ROWS and 0 <= start < P
         and 1 <= value.shape[1] <= CHUNK and start + value.shape[1] <= P,
         "complete coefficient block mask input")
    end = start + value.shape[1]
    for left, right, _ in FROZEN_RANGES:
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


def normalization_exponent(gmax):
    value = scalar(gmax, "masked native F64 maximum")
    need(value >= 0, "nonnegative native maximum")
    if value == 0:
        return 0
    mantissa, exponent = math.frexp(value)
    chosen = exponent - 1 if mantissa == 0.5 else exponent
    need(-1074 <= chosen <= 1024, "all finite nonzero F64 exponents")
    return chosen


def ldexp64(value, exponent):
    need(value.device.type == "cpu" and value.dtype == torch.float64
         and type(exponent) is int and -1074 <= exponent <= 1074,
         "integer-exponent CPU F64 ldexp")
    result = torch.ldexp(value, torch.tensor(exponent, dtype=torch.int64, device="cpu"))
    finite(result, "integer-exponent ldexp result")
    return result


def normalized_headroom(g, h, exponent):
    need(g.dtype == h.dtype == torch.float64 and g.device.type == h.device.type == "cpu"
         and g.shape == h.shape and not g.requires_grad and not h.requires_grad,
         "same detached represented native/headroom vectors")
    need(bool(((h >= 0) & (h <= 1)).all()), "exact admitted headroom interval")
    u = ldexp64(g, -exponent)
    need(bool((u.abs() <= 1).all()), "normalization uses the global masked maximum")
    v = h * u
    finite(v, "represented headroom product")
    need(bool((v.abs() <= h).all()), "represented headroom product remains bounded")
    record = dict(normalization_exponent=exponent,
                  native_nonzero_words=int((g != 0).sum().item()),
                  normalized_nonzero_words=int((u != 0).sum().item()),
                  normalization_nonzero_to_zero=int(((g != 0) & (u == 0)).sum().item()),
                  positive_headroom_multiply_nonzero_to_zero=int(
                      ((u != 0) & (h > 0) & (v == 0)).sum().item()),
                  zero_headroom_removed_words=int(((u != 0) & (h == 0)).sum().item()),
                  subnormal_losses_are_explicit=True,
                  scale_is_not_stored_as_a_potentially_overflowing_float=True)
    return v, record


def exact_square_sum(value, check, label):
    """Exact norm of finite represented |v| <= 1, including subnormals."""
    need(value.dtype == torch.float64 and value.device.type == "cpu"
         and value.ndim == 1 and 1 <= value.numel() <= P and value.is_contiguous()
         and not value.requires_grad, "bounded contiguous CPU F64 norm input")
    finite(value, "norm input")
    need(bool((value.abs() <= 1).all()), "normalized norm domain")
    check()
    absolute_words = torch.bitwise_and(value.view(torch.int64), (1 << 63)-1)
    active = absolute_words[absolute_words != 0]
    exponent = torch.bitwise_and(torch.bitwise_right_shift(active, 52), 2047)
    fraction = torch.bitwise_and(active, (1 << 52)-1)
    need(bool(((exponent >= 0) & (exponent <= 1023)).all()),
         "normal/subnormal domain with zero words excluded")
    index = torch.clamp(exponent-1, min=0)
    mantissa = torch.where(exponent == 0, fraction, fraction+(1 << 52))
    need(index.dtype == mantissa.dtype == torch.int64 and index.shape == mantissa.shape
         and bool(((index >= 0) & (index < 1023)).all())
         and bool(((mantissa > 0) & (mantissa < (1 << 53))).all()),
         "exact F64 integer significands and common 2^-1074 grid")
    a = torch.bitwise_and(mantissa, (1 << 18)-1)
    b = torch.bitwise_and(torch.bitwise_right_shift(mantissa, 18), (1 << 18)-1)
    c = torch.bitwise_right_shift(mantissa, 36)
    parts = (a*a, 2*a*b, b*b+2*a*c, 2*b*c, c*c)
    bins = torch.zeros((5, 1023), dtype=torch.int64, device="cpu")
    for part in parts:
        check()
        need(part.dtype == torch.int64 and part.shape == index.shape
             and bool(((part >= 0) & (part < (1 << 37))).all()),
             "18/18/17-bit square coefficients below 2^37")
    source = torch.stack(parts, dim=0)
    indices = index.unsqueeze(0).expand(5, -1)
    need(source.dtype == indices.dtype == torch.int64
         and source.shape == indices.shape == (5, active.numel()), "five exact lanes")
    bins.scatter_add_(1, indices, source)
    del source, indices
    need(bool(((bins >= 0) & (bins < (1 << 57))).all()), "no int64 partial sum overflow")
    exported = bins.tolist()
    numerator = 0
    for lane, row in enumerate(exported):
        check()
        need(len(row) == 1023, "all 1023 exponent bins, including subnormals")
        for bucket, coefficient in enumerate(row):
            need(type(coefficient) is int and 0 <= coefficient < (1 << 57), "exact exported bin")
            numerator += coefficient << (2*bucket+18*lane)
    need(0 <= numerator < (1 << 2168), "P < 2^20 and |v| <= 1")
    return numerator, dict(label=label, coordinate_words=value.numel(), nonzero_words=active.numel(),
        exponent_field_range=[0, 1023], index_range=[0, 1022],
        mantissa_limb_bits=[18,18,17], coefficient_shifts=[0,18,36,54,72],
        integer_bins=exported, grid_denominator_power=2148, grid_numerator=str(numerator),
        exact_square_sum=rational(F(numerator, 1 << 2148)), integer_scatter_calls=1,
        integer_coefficient_lanes=5, expanded_index_is_read_only=True,
        additional_stack_int64_words=5*active.numel(), norm_of_actual_represented_v=True,
        norm_of_rounded_scaled_basis_claimed=False, float_norm_used_for_scale=False)


def least_basis_shift(numerator, rho_numerator):
    need(type(numerator) is int and 0 <= numerator < (1 << 2168)
         and type(rho_numerator) is int and 1 <= rho_numerator <= 127,
         "bounded norm and positive received radius")
    chosen = None
    for shift in range(21):
        passed = (rho_numerator*rho_numerator << (2148+2*shift)) >= (numerator << 20)
        if passed and chosen is None:
            chosen = shift
    need(chosen is not None, "2^20 scale always suffices for P<2^20 and rho>=2^-10")
    current = (rho_numerator*rho_numerator << (2148+2*chosen)) >= (numerator << 20)
    previous = chosen > 0 and (
        (rho_numerator*rho_numerator << (2148+2*(chosen-1))) >= (numerator << 20))
    need(current and not previous, "least nonnegative dyadic shift")
    return chosen, dict(tested_shifts=21, shift_range=[0,20], current_norm_pass=current,
        previous_allowed_norm_pass=bool(previous), zero_v=(numerator == 0),
        nominal_L2_radius=[str(rho_numerator),"1024"],
        scaled_subnormal_rounding_not_in_Q=True,
        each_basis_scaling_error_at_most=["1",str(1 << 1075)])

def fixed_norm_functional_contract(check, observe):
    tiny = math.ldexp(1.0, -1074)
    largest = float.fromhex("0x1.fffffffffffffp+1023")
    fixtures = (
        ("zero_and_signed_zero", (0.0,-0.0), (1.0,1.0), 0, 0),
        ("smallest_subnormal", (tiny,), (1.0,), -1074, 4),
        ("largest_finite", (largest,), (1.0,), 1024, 4),
        ("normalization_underflow", (largest,tiny), (1.0,1.0), 1024, 4),
        ("zero_headroom", (1.0,-1.0), (0.0,0.0), 0, 0),
        ("basis_scaling_underflow", (tiny,1.0), (1.0,1.0), 0, 4),
        ("normal_to_subnormal", (math.ldexp(1.0,-1022),1.0), (1.0,1.0), 0, 4),
        ("rho_equality", (127/1024,), (1.0,), -3, 3),
    )
    records = []
    for name, values, headrooms, expected_e, expected_k in fixtures:
        check()
        g = torch.tensor(values, dtype=torch.float64, device="cpu")
        h = torch.tensor(headrooms, dtype=torch.float64, device="cpu")
        exponent = normalization_exponent(max(abs(x) for x in values))
        need(exponent == expected_e, "independently specified normalization exponent")
        v, diagnostic = normalized_headroom(g, h, exponent)
        ref_u = [math.ldexp(x, -expected_e) for x in values]
        ref_v = [hh*uu for hh, uu in zip(headrooms, ref_u)]
        need(hexes(v.tolist()) == hexes(ref_v), "separate scalar normalization/headroom reference")
        with observe.phase("norm", "fixture:"+name):
            numerator, norm_record = exact_square_sum(v, check, "fixture:"+name)
        reference = sum((F.from_float(x)**2 for x in ref_v), F(0))
        need(F(numerator, 1 << 2148) == reference, "independent direct Fraction norm")
        shift, witness = least_basis_shift(numerator, 127)
        need(shift == expected_k, "independently fixed least shift")
        b = ldexp64(v, -shift)
        ref_b = [math.ldexp(x, -expected_k) for x in ref_v]
        need(hexes(b.tolist()) == hexes(ref_b), "scalar reference for scaled words and signed zero")
        diagnostic["basis_scaling_nonzero_to_zero"] = int(((v != 0) & (b == 0)).sum().item())
        records.append(dict(name=name, input_f64_hex=hexes(values), headroom_f64_hex=hexes(headrooms),
            expected_normalization_exponent=expected_e, expected_basis_shift=expected_k,
            represented_v_f64_hex=hexes(ref_v), represented_basis_f64_hex=hexes(ref_b),
            exact_direct_fraction_reference=rational(reference), passed=True,
            norm_record=norm_record, scale_witness=witness, underflow=diagnostic))
    need(len(records) == 8 and sum(len(f[1]) for f in fixtures) == 13,
         "fixed eight arithmetic fixtures and thirteen input words")
    return dict(fixed_functional_cases=8, input_words=13, not_neural_or_quality_cases=True,
                integer_bins_per_case=5115, shift_comparisons_per_case=21, records=records)


def fixed_projection_contract(layout, check):
    """One full mask and four fixed boundary blocks; no model or derivative call."""
    admission = validate_protected_layout(layout)
    reference = torch.ones(P, dtype=torch.float64, device="cpu")
    # Independent contiguous union: adapter blocks, then policy plus text-head blocks.
    reference[0:12304].zero_()
    reference[14272:294003].zero_()
    actual = mask_full_vector(torch.ones(P, dtype=torch.float64, device="cpu"))
    need(torch.equal(actual, reference) and int((actual != 0).sum()) == 535088,
         "full six-block projection agrees with independent two-interval union")
    records = []
    for start in (0, 12288, 290816, 823296):
        check()
        width = min(CHUNK, P-start)
        block = mask_basis_block(torch.ones((ROWS,width),dtype=torch.float64),start)
        expected = reference[start:start+width].unsqueeze(0).expand(ROWS,-1)
        need(torch.equal(block,expected), "fixed protected/policy boundary projection")
        records.append(dict(start=start,width=width,rows=ROWS,passed=True))
    del actual, reference, block, expected
    return dict(schema="terminal-six-block-projection-contract.v1",full_vector_words=P,
                frozen_words=292035,free_words=535088,boundary_blocks=records,
                fixed_full_masks=1,fixed_block_masks=4,model_or_codec_or_VJP_calls=0,
                original_layout=admission)


def build_coefficients(theta_raw, gradient_records, read_gradient, root, check, progress, observe, rho_numerator):
    need(type(rho_numerator) is int and 1 <= rho_numerator <= 127, "received remaining radius")
    need(len(gradient_records) == ROWS, "all 48 fresh complete F64 rows")
    h = headroom(f32_vector(theta_raw).double())
    scales, basis_records = [], []
    progress["l2_basis_records"] = basis_records
    for ordinal, record in enumerate(gradient_records):
        with observe.phase("basis_row", str(ordinal)):
            check()
            need(record["ordinal"] == ordinal and record["context"] == ordinal//6
                 and record["modality"] == 1+(ordinal%6)//2
                 and record["family"] == ("continuous_q" if ordinal%2 == 0 else "legacy_fixed_mass_terminal")
                 and record["dtype"] == "f64le" and record["file"]["bytes"] == 8*P,
                 "complete fresh context/modality/family native order")
            progress.update(stage="F64_l2_basis", row=ordinal)
            g = mask_full_vector(f64_vector(read_gradient(record["file"])))
            gmax = float(g.abs().max())
            exponent = normalization_exponent(gmax)
            v, diagnostic = normalized_headroom(g, h, exponent)
            with observe.phase("norm", "native:"+str(ordinal)):
                numerator, norm_record = exact_square_sum(v, check, "native:"+str(ordinal))
            shift, witness = least_basis_shift(numerator, rho_numerator)
            basis = ldexp64(v, -shift)
            need(bool((basis.abs() <= h).all())
                 and float(basis.abs().max()) <= rho_numerator/1024,
                 "represented basis component/headroom bound")
            diagnostic["basis_scaling_nonzero_to_zero"] = int(((v != 0) & (basis == 0)).sum().item())
            scale = dict(normalization_exponent=exponent, basis_shift=shift)
            scales.append(scale)
            basis_records.append(dict(row=ordinal, source_gradient_sha256=record["file"]["sha256"],
                projected_gradient_all_zero=(gmax == 0), represented_v_all_zero=(numerator == 0),
                normalization_exponent=exponent, basis_shift=shift,
                max_gradient_f64_hex=hexes([gmax]), max_v_f64_hex=hexes([float(v.abs().max())]),
                max_basis_f64_hex=hexes([float(basis.abs().max())]), underflow=diagnostic,
                exact_norm=norm_record, scale_witness=witness,
                text_projection_before_exact_norm_and_scale=True,
                policy_projection_before_exact_norm_and_scale=True,
                policy_frozen_to_seed_bytes=True,
                nominal_L2_radius=[str(rho_numerator),"1024"],
                norm_certifies_v_before_final_ldexp_rounding=True,
                F32_word_image_inclusion_claimed=False))
            del g, v, basis
    with observe.phase("gram", "all_2304_entries"):
        matrix = torch.zeros((ROWS, ROWS), dtype=torch.float64, device="cpu")
        exponents = torch.tensor([-x["normalization_exponent"] for x in scales], dtype=torch.int64)
        shifts = torch.tensor([-x["basis_shift"] for x in scales], dtype=torch.int64)
        handles, stamps, stream_hashes = [], [], []
        try:
            for record in gradient_records:
                path = Path(root)/record["file"]["name"]
                need(path.resolve() == path and path.is_file(), "created native regular path")
                handle = path.open("rb")
                handles.append(handle)
                stat = os.fstat(handle.fileno())
                need(stat.st_size == 8*P, "full native F64 stream length")
                stamps.append((stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns))
                stream_hashes.append(hashlib.sha256())
            blocks = 0
            for start in range(0, P, CHUNK):
                check()
                width = min(CHUNK,P-start)
                parts = []
                for handle, digest in zip(handles,stream_hashes):
                    raw = handle.read(8*width)
                    observe.charge_stream_bytes(len(raw))
                    need(len(raw) == 8*width, "full F64 block, no padding")
                    digest.update(raw)
                    parts.append(torch.frombuffer(bytearray(raw),dtype=torch.float64))
                g = torch.stack(parts)
                finite(g, "all native F64 coefficient input words")
                projected = mask_basis_block(g.clone(),start)
                u = torch.ldexp(projected,exponents[:,None])
                need(bool((u.abs() <= 1).all()), "same global normalization in each stream block")
                v = u*h[start:start+width][None,:]
                b = torch.ldexp(v,shifts[:,None])
                finite(b,"reconstructed F64 basis block")
                need(bool((b.abs() <= h[start:start+width][None,:]).all()),
                     "streamed basis respects exact headroom")
                block_product = g @ b.T
                finite(block_product,"F64 terminal-quality coefficient block")
                matrix.add_(block_product)
                finite(matrix,"ordered 202-block matrix accumulation")
                blocks += 1
                progress.update(stage="coefficient_stream",completed_blocks=blocks,last_width=width)
                del g, projected, u, v, b, parts, block_product
            need(blocks == 202 and width == 3827,"fixed exact parameter blocks")
            for handle, stamp, digest, record in zip(handles,stamps,stream_hashes,gradient_records):
                stat = os.fstat(handle.fileno())
                need(handle.read(1) == b"" and stamp ==
                     (stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns),
                     "complete stable native stream")
                need(digest.hexdigest() == record["file"]["sha256"],"complete stream SHA256")
        finally:
            for handle in handles:
                handle.close()
    return matrix, scales, dict(basis=basis_records, rows=ROWS, parameter_words=P,
        native_dtype="f64le", native_row_bytes=8*P, chunk_words=CHUNK, blocks=202,last_block_words=3827,
        unique_coefficient_matrix_f64_hex=hexes(matrix.reshape(-1).tolist()),
        float_contraction_not_exact_neural_derivative_certificate=True,
        nominal_basis_proof="exact represented-v integer norm; scaled-word errors explicitly allowed",
        stream_sha256_verified_files=48,new_VJP_calls_in_this_module=0,
        consumed_fresh_anchored_VJP_rows=48,reused_old_gradient_rows=0,
        new_terminal_gradient_new_headroom_and_radius=True,
        text_mask_applied_before_new_scale_and_all_contractions=True,
        policy_mask_applied_before_new_scale_and_all_contractions=True,
        frozen_parameter_words=FROZEN_WORDS, update_free_parameter_words=UPDATE_FREE_WORDS,
        gradient_family="legacy_fixed_mass_terminal",
        F32_word_image_inclusion_claimed=False)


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
    need(type(rho_numerator) is int and 1 <= rho_numerator <= 127,"positive received radius")
    need(len(scales) == len(coefficients) == len(gradient_records) == 48,"complete direction operands")
    need(all(math.isfinite(v) for v in coefficients)
         and sum((abs(F.from_float(v)) for v in coefficients),F(0)) <= 1,
         "exact represented coefficient L1 admission")
    h = headroom(f32_vector(theta_raw).double())
    direction = torch.zeros(P,dtype=torch.float64,device="cpu")
    trace = []
    for ordinal,(record,scale,coefficient) in enumerate(zip(gradient_records,scales,coefficients)):
        check()
        progress.update(stage="shared_F64_direction",row=ordinal)
        g = mask_full_vector(f64_vector(read_gradient(record["file"])))
        need(normalization_exponent(float(g.abs().max())) == scale["normalization_exponent"],
             "same complete masked gradient normalization")
        v, diagnostic = normalized_headroom(g,h,scale["normalization_exponent"])
        basis = ldexp64(v,-scale["basis_shift"])
        need(float(basis.abs().max()) <= rho_numerator/1024 and bool((basis.abs() <= h).all()),
             "reconstructed basis component bound; nominal exact norm is separate")
        diagnostic["basis_scaling_nonzero_to_zero"] = int(((v != 0) & (basis == 0)).sum().item())
        product = basis*coefficient
        finite(product,"distinct F64 coefficient product")
        direction.add_(product)
        finite(direction,"fixed row-order F64 direction accumulation")
        trace.append(dict(row=ordinal,coefficient_f64_hex=hexes([coefficient]),**scale,
                          separate_multiply_then_add=True,underflow=diagnostic,
                          partial_max_abs_f64_hex=hexes([float(direction.abs().max())])))
        del g,v,basis,product
    bound = rho_numerator/1024+2**-40
    need(float(direction.abs().max()) <= bound,"conservative direction component check")
    need(all(bool((direction[a:b] == 0).all()) for a,b,_ in FROZEN_RANGES),
         "all frozen directions zero; policy copies thetaF and protected blocks copy theta0")
    return direction,dict(order=list(range(48)),trace=trace,
        protected_direction_coordinates_zero=True, policy_direction_coordinates_zero=True,
        frozen_words=FROZEN_WORDS, update_free_words=UPDATE_FREE_WORDS,
        actual_max_abs_f64_hex=hexes([float(direction.abs().max())]),
        component_guard_f64_hex=hexes([bound]),
        actual_F32_edit_norm_must_be_checked_separately=True,
        exact_norm_of_represented_direction_claimed=False)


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
    need(type(provenance.get("fresh_basis_file")) is dict
         and provenance["fresh_basis_file"]["name"] == "FRESH_BASIS_AND_MATRIX.json",
         "compact child data binds the complete separately saved bins/matrix report")
    compact_basis = []
    for ordinal, source in enumerate(basis_report["basis"]):
        need(source["row"] == ordinal, "all 48 basis records in original order")
        compact_basis.append({
            "row": ordinal, "source_gradient_sha256": source["source_gradient_sha256"],
            "normalization_exponent": source["normalization_exponent"],
            "basis_shift": source["basis_shift"],
            "text_projection_before_exact_norm_and_scale": source["text_projection_before_exact_norm_and_scale"],
            "nominal_L2_radius": source["nominal_L2_radius"],
            "projected_gradient_all_zero": source["projected_gradient_all_zero"],
            "represented_v_all_zero": source["represented_v_all_zero"],
            "represented_v_squared_norm": source["exact_norm"]["exact_square_sum"],
            "represented_v_grid_numerator": source["exact_norm"]["grid_numerator"],
            "represented_v_grid_denominator_power": 2148,
            "rounded_scaled_basis_norm_is_not_Q": True,
            "normalization_and_scaling_underflow": source["underflow"],
            "full_record_in_pinned_basis_report": True})
    return {"schema": "fresh-joint-F64-signed-kappa-LP-data.v1",
        "anchor_checkpoint_sha256": radius_record["anchor_sha256"],
        "original_theta0_sha256": radius_record["baseline_sha256"],
        "unique_A_f64_hex": hexes(unique.reshape(-1).tolist()),
        "basis": compact_basis, "scientific_quality_rows": rows,
        "radius": radius_record, "provenance": provenance,
        "new_VJP_rows": 48, "new_Gram_contractions": 2304,
        "saved_old_A_or_old_VJP_reused": False,
        "actual_hard_quality_gradient_claimed": False,
        "current_anchor_is_shared_across_all_rows": True,
        "no_added_baseline_nonregression_rows": True}


