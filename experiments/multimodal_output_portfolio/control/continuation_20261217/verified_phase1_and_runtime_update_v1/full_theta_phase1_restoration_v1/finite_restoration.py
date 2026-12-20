"""Fixed finite coefficient-space restoration; no external optimizer.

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


def build_coefficients(theta_raw, gradient_records, read_gradient, root, check, progress):
    need(len(gradient_records) == ROWS, "all 48 gradient records")
    theta = f32_vector(theta_raw).double()
    h = headroom(theta)
    scales, basis_records = [], []
    for k, record in enumerate(gradient_records):
        check()
        need(record["ordinal"] == k and record["context"] == k // 6
             and record["modality"] == 1 + (k % 6) // 2
             and record["family"] == ("continuous_q" if k % 2 == 0 else "legacy_cell"),
             "immutable context/modality/family gradient order")
        progress.update(stage="basis_metadata", row=k)
        raw = read_gradient(record["file"])
        g = f32_vector(raw).double()
        v = h * g
        finite(v, "dyadic headroom times gradient")
        gmax, vmax = float(g.abs().max()), float(v.abs().max())
        scale, exponent = ceil_power_two(max(1.0, gmax, 8192 * vmax))
        b = v / scale
        need(bool((b.abs() <= h).all()) and float(b.abs().max()) <= 2 ** -13,
             "represented basis component certificate")
        basis_records.append({"row": k, "scale_pow2_exponent": exponent,
                              "scale_f64_hex": hexes([scale]),
                              "max_gradient_f64_hex": hexes([gmax]),
                              "max_headroom_gradient_f64_hex": hexes([vmax]),
                              "max_basis_f64_hex": hexes([float(b.abs().max())]),
                              "nominal_component_bound": ["1", "8192"]})
        scales.append(scale)
        del raw, g, v, b
    matrix = torch.zeros((ROWS, ROWS), dtype=torch.float64, device="cpu")
    scale_tensor = torch.tensor(scales, dtype=torch.float64, device="cpu")
    handles, stamps = [], []
    try:
        for record in gradient_records:
            path = Path(root) / record["file"]["name"]
            need(path.resolve() == path and path.is_file(), "created gradient regular path")
            handle = path.open("rb")
            handles.append(handle)
            stat = os.fstat(handle.fileno())
            need(stat.st_size == 4 * P, "full gradient stream length")
            stamps.append((stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
        blocks = 0
        for start in range(0, P, CHUNK):
            check()
            width = min(CHUNK, P - start)
            parts = []
            for handle in handles:
                raw = handle.read(4 * width)
                need(len(raw) == 4 * width, "no padding or truncated gradient words")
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
        for handle, stamp in zip(handles, stamps):
            stat = os.fstat(handle.fileno())
            need(handle.read(1) == b"" and stamp ==
                 (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns),
                 "complete stable gradient stream")
    finally:
        for handle in handles:
            handle.close()
    return matrix, scales, {
        "basis": basis_records, "rows": ROWS, "parameter_words": P,
        "chunk_words": CHUNK, "blocks": 202, "last_block_words": 3827,
        "unique_coefficient_matrix_f64_hex": hexes(matrix.reshape(-1).tolist()),
        "float_contraction_not_exact_neural_derivative_certificate": True,
        "nominal_basis_proof": "headroom / dyadic scale; each component <= 2^-13",
    }


def build_local_model(unique, baseline, floors):
    need(tuple(unique.shape) == (48, 48) and len(floors) == 8, "fixed coefficient/floor shapes")
    rows, arows, deltas = [], [], []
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
                    index, arow = None, torch.zeros(48, dtype=torch.float64)
                else:
                    index = context * 6 + (mode - 1) * 2 + int(law == "legacy_hamilton16")
                    arow = unique[index].clone()
                rows.append({"ordinal": len(rows), "law": law, "context": context, "modality": mode,
                             "baseline_quality": rational(q0), "kappa": rational(kappa),
                             "joint_target": rational(target), "exact_target_deficit": rational(delta),
                             "represented_deficit_f64_hex": hexes([value]),
                             "unique_gradient_row": index,
                             "fine_uses_continuous_proposal_only": law == "fine64_q"})
                arows.append(arow)
                deltas.append(value)
    a = torch.stack(arows)
    t0 = max(deltas)
    coefficients, rhs, labels = [], [], []
    for j in range(96):
        coefficients.append(torch.cat((a[j], -a[j], torch.ones(1, dtype=torch.float64))))
        rhs.append(deltas[j])
        labels.append(["quality_elastic", j])
    for j in range(96):
        coefficients.append(torch.cat((a[j], -a[j], torch.zeros(1, dtype=torch.float64))))
        rhs.append(0.0)
        labels.append(["baseline_nonregression", j])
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
    for sign, bound, label in ((1, 0.0, "t_nonnegative"), (-1, -t0, "t_upper")):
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
    start[96] = t0
    need(bool((mat @ start >= right).all()), "explicit feasible elastic model anchor")
    return mat, right, start, {
        "scientific_quality_rows": rows, "row_labels": labels,
        "rows_f64_hex": hexes(mat.reshape(-1).tolist()),
        "rhs_f64_hex": hexes(right.tolist()), "start_f64_hex": hexes(start.tolist()),
        "coefficient_variable_order": "u_plus[48],u_minus[48],t",
        "represented_proxy_model_only": True,
        "exact_original_quality_acceptance_is_separate": True,
    }


def finite_projection_steps(mat, rhs, start, check, progress):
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
                        "model_t": float(x[96]), "global_solution_claimed": False})
    need(visits == 74496 and updates + zero_visits == visits,
         "one fixed 16 by 16 by 291 finite projection menu")
    return x, {"outer_steps": OUTER, "sweeps_each": SWEEPS, "model_rows": MODEL_ROWS,
               "row_visits": visits, "nonzero_row_updates": updates, "zero_row_visits": zero_visits,
               "row_norms_f64_hex": hexes(norm2.tolist()), "steps": records,
               "finite_not_converged_solver": True, "local_optimality_claimed": False,
               "step_in_t_coordinate": ["1", "8"]}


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
        need(float(basis.abs().max()) <= 2 ** -13 and bool((basis.abs() <= h).all()),
             "rechecked full basis component bound")
        product = basis * coefficient
        finite(product, "distinct F64 product")
        direction.add_(product)
        finite(direction, "ordered F64 direction sum")
        trace.append({"row": k, "coefficient_f64_hex": hexes([coefficient]),
                      "scale_f64_hex": hexes([scale]),
                      "separate_multiply_then_add": True,
                      "partial_max_abs_f64_hex": hexes([float(direction.abs().max())])})
        del g, basis, product
    bound = 2 ** -13 + 2 ** -40
    need(float(direction.abs().max()) <= bound, "conservative finite direction component guard")
    return direction, {"order": list(range(48)), "trace": trace,
                       "actual_max_abs_f64_hex": hexes([float(direction.abs().max())]),
                       "component_guard_f64_hex": hexes([bound]),
                       "actual_F32_edit_norm_must_be_checked_separately": True}


def propose_direction(theta_raw, gradient_records, baseline, floors, root, read_gradient, check, progress):
    unique, scales, basis_report = build_coefficients(
        theta_raw, gradient_records, read_gradient, root, check, progress)
    mat, rhs, start, model = build_local_model(unique, baseline, floors)
    iterate, solver = finite_projection_steps(mat, rhs, start, check, progress)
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
    return direction, {"schema": "bounded-shared-quality-restoration-proposal.v1",
                       "basis": basis_report, "model": model, "solver": solver,
                       "coefficient_cleanup": cleanup, "direction": composition,
                       "scientific_gate_evaluation_here": False,
                       "neural_or_local_global_optimality_claimed": False,
                       "one_round_only": True, "endpoint_lambda": ["1", "1/2", "1/4"]}
