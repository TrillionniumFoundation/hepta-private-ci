"""Fixed L2 dyadic basis expansion and tau-coordinate restoration; no external optimizer.

The 48 gradient files are native F32 producer outputs. Float contractions and
bounded Hildreth sweeps are proposal machinery only. Actual endpoint assessment
must decide quality/NDU acceptance independently. Prepared without execution.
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
OUTER, SWEEPS, MODEL_ROWS = 16, 16, 291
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
    for r, part in enumerate(parts):
        check()
        need(part.dtype == torch.int64 and part.shape == index.shape
             and bool(((part >= 0) & (part < (1 << 37))).all()),
             "each square limb coefficient below 2^37")
        bins[r].scatter_add_(0, index, part)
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
              "integer_scatter_calls": 5, "float_norm_used_for_scale": False}
    return numerator, record


def least_l2_scale(gmax, numerator):
    """Fixed 292 dyadic comparisons, no float sqrt or reduction-based norm."""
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
    for exponent in range(-149, 143):
        scale = math.ldexp(1.0, exponent)
        gradient_ok = F.from_float(scale) >= maximum
        norm_ok = (127 * 127 << (2 * exponent + 446)) >= ((1 << 20) * numerator)
        if gradient_ok and norm_ok and chosen is None:
            chosen = exponent
    need(chosen is not None, "a finite dyadic scale exists in the fixed menu")
    scale = math.ldexp(1.0, chosen)
    previous = math.ldexp(1.0, chosen - 1)
    current_g = F.from_float(scale) >= maximum
    current_n = (127 * 127 << (2 * chosen + 446)) >= ((1 << 20) * numerator)
    previous_g = F.from_float(previous) >= maximum
    previous_n = (127 * 127 << (2 * (chosen - 1) + 446)) >= ((1 << 20) * numerator)
    need(current_g and current_n and not (previous_g and previous_n), "exact least-scale witness")
    return scale, chosen, {"zero_gradient": False, "tested_exponents": 292,
           "exponent_range": [-149, 142], "gradient_max_exact": rational(maximum),
           "current_gradient_pass": current_g, "current_norm_pass": current_n,
           "previous_gradient_pass": previous_g, "previous_norm_pass": previous_n,
           "nominal_L2_radius": ["127", "1024"], "actual_F32_norm_gate_unchanged": ["1", "8"]}


def ceil_positive_power_two(value):
    value = scalar(value, "positive coordinate scale")
    need(value > 0, "positive scale rule without a floor at one")
    mantissa, exponent = math.frexp(value)
    exponent = exponent - 1 if mantissa == 0.5 else exponent
    scale = math.ldexp(1.0, exponent)
    need(math.isfinite(scale) and F.from_float(scale) >= F.from_float(value)
         and F.from_float(scale) / 2 < F.from_float(value), "least positive dyadic gamma")
    return scale, exponent


def fixed_norm_functional_contract(check):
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
        numerator, norm_record = exact_square_sum(vector, check, "fixture:" + name)
        reference = sum((F.from_float(x) ** 2 for x in values), F(0))
        need(F(numerator, 1 << 446) == reference, "independent direct Fraction norm fixture")
        scale, exponent, witness = least_l2_scale(gmax, numerator)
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

def build_coefficients(theta_raw, gradient_records, read_gradient, root, check, progress):
    need(len(gradient_records) == ROWS, "all 48 gradient records")
    theta = f32_vector(theta_raw).double()
    h = headroom(theta)
    scales, basis_records = [], []
    progress["l2_basis_records"] = basis_records
    for k, record in enumerate(gradient_records):
        check()
        need(record["ordinal"] == k and record["context"] == k // 6
             and record["modality"] == 1 + (k % 6) // 2
             and record["family"] == ("continuous_q" if k % 2 == 0 else "legacy_cell"),
             "immutable context/modality/family gradient order")
        progress.update(stage="l2_basis_metadata", row=k)
        raw = read_gradient(record["file"])
        g = f32_vector(raw).double()
        v = h * g
        finite(v, "exact dyadic headroom times native gradient")
        gmax, vmax = float(g.abs().max()), float(v.abs().max())
        numerator, norm_record = exact_square_sum(v, check, "native:" + str(k))
        scale, exponent, witness = least_l2_scale(gmax, numerator)
        old_scale, old_exponent = ceil_power_two(max(1.0, gmax, 8192 * vmax))
        need(scale <= old_scale, "new nominal real basis family contains the original one")
        basis = v / scale
        finite(basis, "new dyadic basis")
        need(bool((basis.abs() <= h).all()) and float(basis.abs().max()) <= 127 / 1024,
             "new basis headroom and component bounds")
        need(F(numerator, 1 << 446) <= F(127, 1024) ** 2 * F.from_float(scale) ** 2,
             "exact per-basis L2 bound")
        basis_records.append({"row": k, "source_gradient_sha256": record["file"]["sha256"],
            "scale_pow2_exponent": exponent, "scale_f64_hex": hexes([scale]),
            "max_gradient_f64_hex": hexes([gmax]),
            "max_headroom_gradient_f64_hex": hexes([vmax]),
            "max_basis_f64_hex": hexes([float(basis.abs().max())]),
            "exact_norm": norm_record, "scale_witness": witness,
            "old_scale_pow2_exponent_for_inclusion_only": old_exponent,
            "new_scale_le_old": True, "nominal_L2_radius": ["127", "1024"],
            "F32_word_image_inclusion_claimed": False})
        scales.append(scale)
        del raw, g, v, basis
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
            b = (g * h[start:start + width][None, :]) / scale_tensor[:, None]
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
        "nominal_basis_proof": "exact integer squared norm and least dyadic scale; each L2 <=127/1024",
        "stream_sha256_verified_files": 48, "new_VJP_calls": 0,
        "nominal_real_family_expansion": True, "F32_word_image_inclusion_claimed": False,
    }


def build_local_model(unique, baseline, floors, check):
    need(tuple(unique.shape) == (48, 48) and len(floors) == 8, "fixed coefficient/floor shapes")
    finite(unique, "complete unscaled contraction matrix")
    rows, indices, deltas = [], [], []
    for law in LAW_ORDER:
        saved = baseline["laws"][law]["quality"]
        need(baseline["laws"][law]["available"] is True and len(saved) == 32, "complete anchor law")
        for context in range(8):
            for mode in range(4):
                qrow = saved[4 * context + mode]
                need((qrow["context"], qrow["modality"]) == (context, mode), "original row order")
                q0, kappa = frac(qrow["expected"]), frac(floors[context][mode])
                need(0 <= q0 <= 1 and 0 <= kappa <= 1
                     and frac(qrow["floor"]) == kappa, "unchanged actual floor and anchor")
                target = max(kappa, q0)
                delta = target - q0
                value = scalar(float(delta), "represented model target deficit")
                need(delta == 0 or value > 0, "positive exact deficit must not disappear")
                if mode == 0:
                    need(q0 == kappa == target == 1, "text ceiling equality")
                    index = None
                else:
                    index = context * 6 + (mode - 1) * 2 + int(law == "legacy_hamilton16")
                rows.append({"ordinal": len(rows), "law": law, "context": context, "modality": mode,
                             "baseline_quality": rational(q0), "kappa": rational(kappa),
                             "joint_target": rational(target), "exact_target_deficit": rational(delta),
                             "represented_deficit_f64_hex": hexes([value]),
                             "unique_gradient_row": index,
                             "fine_uses_continuous_proposal_only": law == "fine64_q"})
                indices.append(index)
                deltas.append(value)
    t0 = max(deltas)
    largest = max(t0, float(unique.abs().max()))
    gamma, gamma_exponent = ceil_positive_power_two(largest) if largest > 0 else (1.0, 0)
    gamma_exact = F.from_float(gamma)
    scaled = unique / gamma
    finite(scaled, "dyadic coordinate-normalized contraction matrix")
    scale_checks = 0
    for original_row, scaled_row in zip(unique.tolist(), scaled.tolist()):
        check()
        for original, represented in zip(original_row, scaled_row):
            need(F.from_float(represented) == F.from_float(original) / gamma_exact,
                 "every stored contraction scales exactly without lost low bits")
            scale_checks += 1
    scaled_deltas = []
    for row, value in zip(rows, deltas):
        represented = scalar(value / gamma, "scaled target deficit")
        need(F.from_float(represented) == F.from_float(value) / gamma_exact,
             "every represented deficit scales exactly")
        scale_checks += 1
        row["scaled_deficit_f64_hex"] = hexes([represented])
        scaled_deltas.append(represented)
    tau0 = scalar(t0 / gamma, "coordinate-scaled feasible anchor")
    need(F.from_float(tau0) == F.from_float(t0) / gamma_exact and 0 <= tau0 <= 1,
         "exact original-to-tau anchor mapping")
    scale_checks += 1
    need(scale_checks == 2401, "fixed 2304 matrix, 96 deficit, one anchor exact scaling checks")
    a = torch.stack([torch.zeros(48, dtype=torch.float64) if index is None else scaled[index].clone()
                     for index in indices])
    coefficients, rhs, labels = [], [], []
    for j in range(96):
        coefficients.append(torch.cat((a[j], -a[j], torch.ones(1, dtype=torch.float64))))
        rhs.append(scaled_deltas[j])
        labels.append(["quality_elastic_scaled", j])
    for j in range(96):
        coefficients.append(torch.cat((a[j], -a[j], torch.zeros(1, dtype=torch.float64))))
        rhs.append(0.0)
        labels.append(["baseline_nonregression_scaled", j])
    for j in range(96):
        row = torch.zeros(97, dtype=torch.float64)
        row[j] = 1
        coefficients.append(row)
        rhs.append(0.0)
        labels.append(["nonnegative_coefficient_part", j])
    row = torch.zeros(97, dtype=torch.float64)
    row[:96] = -1
    coefficients.append(row)
    rhs.append(-1.0)
    labels.append(["coefficient_l1", 0])
    for sign, bound, label in ((1, 0.0, "tau_nonnegative"), (-1, -tau0, "tau_upper")):
        row = torch.zeros(97, dtype=torch.float64)
        row[96] = sign
        coefficients.append(row)
        rhs.append(bound)
        labels.append([label, 0])
    mat = torch.stack(coefficients)
    right = torch.tensor(rhs, dtype=torch.float64)
    need(tuple(mat.shape) == (291, 97) and tuple(right.shape) == (291,), "full model dimension")
    finite(mat, "proxy projection rows")
    finite(right, "proxy projection right sides")
    start = torch.zeros(97, dtype=torch.float64)
    start[96] = tau0
    need(bool((mat @ start >= right).all()), "explicit feasible elastic model anchor")
    return mat, right, start, gamma_exact, {
        "scientific_quality_rows": rows, "row_labels": labels,
        "rows_f64_hex": hexes(mat.reshape(-1).tolist()),
        "rhs_f64_hex": hexes(right.tolist()), "start_f64_hex": hexes(start.tolist()),
        "scaled_unique_coefficient_matrix_f64_hex": hexes(scaled.reshape(-1).tolist()),
        "coordinate_scale_gamma": rational(gamma_exact), "gamma_f64_hex": hexes([gamma]),
        "gamma_pow2_exponent": gamma_exponent, "exact_scaling_checks": scale_checks,
        "original_t0_f64_hex": hexes([t0]), "scaled_tau0_f64_hex": hexes([tau0]),
        "coefficient_variable_order": "u_plus[48],u_minus[48],tau",
        "t_equals_gamma_times_tau": True,
        "objective_is_tau_with_fixed_step_not_old_t_iterates": True,
        "represented_proxy_model_only": True,
        "exact_original_quality_acceptance_is_separate": True,
    }


def finite_projection_steps(mat, rhs, start, gamma, check, progress):
    """16 explicit projected-descent steps; each uses 16 bounded Hildreth sweeps."""
    norm2 = (mat * mat).sum(dim=1)
    finite(norm2, "F64 row norm squares")
    need(bool((norm2 >= 0).all()), "nonnegative projection row norms")
    x, records, visits, updates, zero_visits = start.clone(), [], 0, 0, 0
    progress["finite_solver_records"] = records
    for outer in range(OUTER):
        check()
        origin = x.clone()
        origin[96] -= 1 / 8
        x = origin.clone()
        dual = torch.zeros(MODEL_ROWS, dtype=torch.float64)
        for sweep in range(SWEEPS):
            for j in range(MODEL_ROWS):
                if j % 32 == 0:
                    check()
                    progress.update(stage="bounded_hildreth", outer=outer, sweep=sweep, row=j)
                visits += 1
                denom = scalar(norm2[j], "row norm")
                if denom == 0:
                    need(float(rhs[j]) <= 0, "zero model row must be feasible")
                    zero_visits += 1
                    continue
                gap = scalar(rhs[j] - torch.dot(mat[j], x), "projection gap")
                before = scalar(dual[j], "previous projection dual")
                proposed = scalar(before + gap / denom, "new projection dual before positive part")
                after = max(0.0, proposed)
                change = scalar(after - before, "projection dual change")
                x.add_(mat[j] * change)
                dual[j] = after
                updates += 1
            finite(x, "finite bounded projection iterate")
            finite(dual, "finite bounded projection dual")
        residual = mat @ x - rhs
        finite(residual, "saved model residual")
        records.append({"outer": outer, "origin_f64_hex": hexes(origin.tolist()),
                        "iterate_f64_hex": hexes(x.tolist()), "dual_f64_hex": hexes(dual.tolist()),
                        "constraint_residual_f64_hex": hexes(residual.tolist()),
                        "minimum_residual": float(residual.min()),
                        "model_tau": float(x[96]),
                        "model_t_original_units_exact": rational(F.from_float(float(x[96])) * gamma),
                        "global_solution_claimed": False})
    need(visits == 74496 and updates + zero_visits == visits,
         "one fixed 16 by 16 by 291 finite projection menu")
    return x, {"outer_steps": OUTER, "sweeps_each": SWEEPS, "model_rows": MODEL_ROWS,
               "row_visits": visits, "nonzero_row_updates": updates, "zero_row_visits": zero_visits,
               "row_norms_f64_hex": hexes(norm2.tolist()), "steps": records,
               "finite_not_converged_solver": True, "local_optimality_claimed": False,
               "step_in_tau_coordinate": ["1", "8"],
               "gamma": rational(gamma), "same_iterate_as_unscaled_algorithm_claimed": False}


def repair_coefficient_simplex(iterate):
    finite(iterate, "saved finite coefficient iterate")
    original = [float(v) for v in iterate[:96]]
    clipped = [max(0.0, v) for v in original]
    exact = [F.from_float(v) for v in clipped]
    total = sum(exact, F(0))
    divisor = max(F(1), total)
    parts, proofs = [], []
    for index, value in enumerate(exact):
        target = value / divisor
        represented = float(target)
        need(math.isfinite(represented) and represented >= 0, "finite coefficient conversion")
        if F.from_float(represented) > target:
            represented = math.nextafter(represented, 0.0)
        next_value = math.nextafter(represented, math.inf)
        need(F.from_float(represented) <= target <= F.from_float(next_value),
             "one-sided binary64 coefficient conversion")
        parts.append(represented)
        proofs.append({"index": index, "target": rational(target),
                       "represented": rational(F.from_float(represented)),
                       "next_up": rational(F.from_float(next_value))})
    need(sum((F.from_float(v) for v in parts), F(0)) <= 1, "exact represented nonnegative simplex")
    coefficients = [parts[k] - parts[48 + k] for k in range(48)]
    need(all(math.isfinite(v) for v in coefficients), "finite coefficient subtraction")
    norm = sum((abs(F.from_float(v)) for v in coefficients), F(0))
    need(norm <= 1, "exact represented F64 coefficient L1, without tolerance")
    return coefficients, {
        "before_f64_hex": hexes(original), "clipped_nonnegative_f64_hex": hexes(clipped),
        "exact_nonnegative_sum": rational(total), "normalization_divisor": rational(divisor),
        "after_nonnegative_parts_f64_hex": hexes(parts), "downward_conversion_proofs": proofs,
        "coefficients_f64_hex": hexes(coefficients), "exact_coefficient_l1": rational(norm),
        "coefficient_projection_is_not_reward_clipping": True,
        "proxy_model_quality_feasibility_not_inferred_from_cleanup": True,
    }


def compose_direction(theta_raw, gradient_records, scales, coefficients, read_gradient, check, progress):
    need(len(scales) == len(coefficients) == len(gradient_records) == 48, "complete direction operands")
    need(sum((abs(F.from_float(v)) for v in coefficients), F(0)) <= 1, "exact coefficient L1 admission")
    h = headroom(f32_vector(theta_raw).double())
    direction = torch.zeros(P, dtype=torch.float64, device="cpu")
    trace = []
    for k, (record, scale, coefficient) in enumerate(zip(gradient_records, scales, coefficients)):
        check()
        progress.update(stage="shared_direction", row=k)
        g = f32_vector(read_gradient(record["file"])).double()
        basis = (h * g) / scale
        finite(basis, "reconstructed dyadic basis")
        need(float(basis.abs().max()) <= 127 / 1024 and bool((basis.abs() <= h).all()),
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
    bound = 127 / 1024 + 2 ** -40
    need(float(direction.abs().max()) <= bound, "conservative finite direction component guard")
    return direction, {"order": list(range(48)), "trace": trace,
                       "actual_max_abs_f64_hex": hexes([float(direction.abs().max())]),
                       "component_guard_f64_hex": hexes([bound]),
                       "actual_F32_edit_norm_must_be_checked_separately": True}


def propose_direction(theta_raw, gradient_records, baseline, floors, root, read_gradient, check, progress):
    functional = fixed_norm_functional_contract(check)
    progress["fixed_norm_functional_contract"] = functional
    unique, scales, basis_report = build_coefficients(
        theta_raw, gradient_records, read_gradient, root, check, progress)
    mat, rhs, start, gamma, model = build_local_model(unique, baseline, floors, check)
    iterate, solver = finite_projection_steps(mat, rhs, start, gamma, check, progress)
    coefficients, cleanup = repair_coefficient_simplex(iterate)
    represented = torch.tensor(coefficients, dtype=torch.float64)
    mapped = torch.zeros(48, dtype=torch.float64)
    mapped.copy_(represented)
    # Preserve all actual calibration rows after coefficient cleanup; no t=0 inference.
    model_changes = []
    for row in model["scientific_quality_rows"]:
        index = row["unique_gradient_row"]
        change = 0.0 if index is None else float(torch.dot(unique[index], mapped))
        need(math.isfinite(change), "finite final proxy quality change")
        model_changes.append(change)
    model["after_cleanup_quality_change_f64_hex"] = hexes(model_changes)
    quality_residuals = [
        change - struct.unpack("<d", bytes.fromhex(row["represented_deficit_f64_hex"]))[0]
        for change, row in zip(model_changes, model["scientific_quality_rows"])]
    need(all(math.isfinite(v) for v in quality_residuals), "finite post-cleanup quality residuals")
    model["after_cleanup_quality_residual_f64_hex"] = hexes(quality_residuals)
    model["after_cleanup_nonregression_residual_f64_hex"] = hexes(model_changes)
    model["after_cleanup_max_quality_violation"] = max(0.0, -min(quality_residuals))
    model["after_cleanup_max_nonregression_violation"] = max(0.0, -min(model_changes))
    model["after_cleanup_residual_is_actual_proxy_not_pre_cleanup_Hildreth"] = True
    direction, composition = compose_direction(
        theta_raw, gradient_records, scales, coefficients, read_gradient, check, progress)
    return direction, {"schema": "bounded-shared-quality-l2-tau-restoration-proposal.v1",
                       "fixed_norm_functional_contract": functional,
                       "basis_expansion_and_coordinate_change_are_distinct": True,
                       "basis": basis_report, "model": model, "solver": solver,
                       "coefficient_cleanup": cleanup, "direction": composition,
                       "scientific_gate_evaluation_here": False,
                       "neural_or_local_global_optimality_claimed": False,
                       "one_round_only": True, "endpoint_lambda": ["1", "1/2", "1/4"]}
