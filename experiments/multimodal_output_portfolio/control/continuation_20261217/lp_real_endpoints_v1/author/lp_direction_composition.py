"""Compose one fixed LP coefficient vector in the previously saved basis.

Prepared statically. No VJP, norm kernel, Gram, solver, codec, or neural forward
is called by this module. Actual endpoint generation belongs to the driver.
"""
import hashlib
import math
import struct
import sys
from fractions import Fraction as F

import torch

P, ROWS = 827123, 48
PROTECTED_NAMES = ("adapter_w", "adapter_b", "head0_w", "head0_b")
PROTECTED_RANGES = ((0, 12288, "adapter_w"), (12288, 12304, "adapter_b"),
                    (14387, 277555, "head0_w"), (277555, 294003, "head0_b"))
PROTECTED_WORDS, FREE_WORDS = 291920, 535203
LAW_ORDER = ("continuous_q", "fine64_q", "legacy_hamilton16")
LP_SOURCE_SHA = "96376d1ccccb13bb4b0c788de8823f15c335acf6c22ea5195fe6a4062a747474"
LP_INPUT_SHA = "777d786718e6afb7d5a2f70f547d30af21d24356347c3ff178b5c73a6b2ca9f9"
PROPOSAL_SHA = "a6ac42e64434c7e8a0bc466fc774325df7f4b23760f298f6b499e93a0b3b1bd1"
BASELINE_SHA = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"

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

def headroom(theta):
    need(theta.dtype == torch.float64 and tuple(theta.shape) == (P,)
         and bool((theta.abs() <= 4).all()), "original represented box4 theta")
    value = torch.where(theta.abs() <= 3, torch.ones_like(theta), 4 - theta.abs())
    need(bool((value >= 0).all()) and bool((value <= 1).all()), "exact dyadic headroom")
    return value

def compose_direction(theta_raw, gradient_records, scales, coefficients, read_gradient, check, progress):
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
    need(all(bool((direction[a:b] == 0).all()) for a, b, _ in PROTECTED_RANGES),
         "protected direction coordinates are exactly zero")
    return direction, {"order": list(range(48)), "trace": trace,
                       "protected_direction_coordinates_zero": True,
                       "actual_max_abs_f64_hex": hexes([float(direction.abs().max())]),
                       "component_guard_f64_hex": hexes([bound]),
                       "actual_F32_edit_norm_must_be_checked_separately": True}


def full_digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()}


def decode_f64(raw, count):
    need(len(raw) == 8*count, "complete F64 operand bytes")
    values = list(struct.unpack("<" + str(count) + "d", raw))
    need(all(math.isfinite(x) for x in values), "finite complete F64 operands")
    return values


def admit_lp_package(lp_raw, parse, original_raw, gradient_records, check):
    """Admit saved data, not the optimizer implementation or its convergence."""
    names = ("ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json", "CERTIFICATE.json",
             "COEFFICIENTS.f64le", "RESULT.json", "RUNTIME.json", "ARTIFACT_MANIFEST.json")
    need(set(lp_raw) == set(names), "whole normal LP publication is required")
    data = {name: parse(raw) for name, raw in lp_raw.items() if name.endswith(".json")}
    manifest = data["ARTIFACT_MANIFEST.json"]
    need(manifest["schema"] == "single-highs-ds-signed-kappa-data-lp.v1.manifest"
         and manifest["publication_complete"] is True
         and manifest["data_status"] == "COMPLETE_SINGLE_LP_WITH_EXACT_MODEL_WITNESSES",
         "normal LP with an actual eligible coefficient vector")
    expected = {item["name"]: item for item in manifest["files"]}
    need(set(expected) == set(names)-{"ARTIFACT_MANIFEST.json"}, "all7 LP payloads")
    for name in names[:-1]:
        check()
        got = full_digest(lp_raw[name])
        need(all(got[k] == expected[name][k] for k in got), "complete LP artifact identity")
    admission, result = data["ADMISSION.json"], data["RESULT.json"]
    numerical, system, certificate = data["NUMERICAL.json"], data["LP_SYSTEM.json"], data["CERTIFICATE.json"]
    need(admission["normal"] is True and admission["input_sha256"] == LP_INPUT_SHA
         and admission["source"]["sha256"] == LP_SOURCE_SHA, "same frozen data LP source/input")
    need(admission["inputs"]["proposal"]["sha256"] == PROPOSAL_SHA, "same original represented model")
    need(result["status"] == manifest["data_status"] and result["data_task_normal"] is True
         and result["fixed_menu_completed"] is True and result["input_postimages_match"] is True
         and result["numerical_candidate_available"] is True and result["solver_status"] == 0
         and result["solver_success"] is True and result["option_forwarding_admission_pass"] is True,
         "no missing-primal fallback is a new candidate")
    need(result["model_VJP_codec_calls"] == result["Torch_imports"] == result["heldout_reads"] == 0
         and result["new_Gram_or_native_VJP_or_basis_norm_reconstruction"] is False,
         "LP data scope remains separate from neural generation")
    need(numerical["status"] == 0 and numerical["success"] is True
         and numerical["solver_calls"] == 1 and numerical["eligible_finite_numerical_primal"] is True
         and numerical["only_expected_option_forwarding_warning"] is True,
         "same single numerical data proposal")
    coefficient_raw = lp_raw["COEFFICIENTS.f64le"]
    need(len(coefficient_raw) == 384 and result["coefficient_artifact"] == expected["COEFFICIENTS.f64le"],
         "nonempty complete 48 coefficients")
    coefficients = decode_f64(coefficient_raw, 48)
    norm = sum((abs(F.from_float(x)) for x in coefficients), F(0))
    need(norm <= 1, "exact represented coefficient L1 without tolerance")
    need(certificate["coefficient_file_available"] is True
         and certificate["cleanup"]["coefficients_f64_hex"] == coefficient_raw.hex()
         and frac(certificate["cleanup"]["exact_coefficient_l1"]) == norm
         and certificate["candidate"] is not None, "same cleaned LP primal witness")
    need(hashlib.sha256(original_raw).hexdigest() == PROPOSAL_SHA, "unchanged original signed proposal")
    original = parse(original_raw)
    need(original["schema"] == "bounded-text-safe-signed-kappa-restoration-proposal.norm2d-observed.v1",
         "same prior completed scientific proposal")
    need(system["unique_A_f64_hex"] == original["basis"]["unique_coefficient_matrix_f64_hex"]
         and system["variables"] == 97 and system["rows"] == 195, "same saved unscaled A")
    basis = original["basis"]["basis"]
    need(len(basis) == len(gradient_records) == 48 and original["basis"]["parameter_words"] == P,
         "whole old basis with all native records")
    scales, basis_records = [], []
    for i, (entry, native) in enumerate(zip(basis, gradient_records)):
        check()
        scale = decode_f64(bytes.fromhex(entry["scale_f64_hex"]), 1)[0]
        need(entry["row"] == native["ordinal"] == i
             and entry["source_gradient_sha256"] == native["file"]["sha256"],
             "every original native row bound to the saved basis")
        need(scale > 0 and math.frexp(scale)[0] == 0.5
             and math.ldexp(1.0, entry["scale_pow2_exponent"]) == scale,
             "same positive dyadic scale without a new normalization")
        need(entry["nominal_L2_radius"] == ["127", "1024"]
             and entry["text_projection_before_exact_norm_and_scale"] is True
             and entry["scale_witness"]["current_gradient_pass"] is True
             and entry["scale_witness"]["current_norm_pass"] is True,
             "saved projected basis witnesses retained as saved data")
        scales.append(scale)
        basis_records.append({"row": i, "source_gradient_file": native["file"],
                              "scale_f64_hex": entry["scale_f64_hex"],
                              "scale_pow2_exponent": entry["scale_pow2_exponent"],
                              "saved_exact_norm": entry["exact_norm"]["exact_square_sum"],
                              "saved_norm_kernel_not_reexecuted": True})
    return coefficients, scales, original, data, {
        "schema": "admitted-saved-LP-and-basis-proposal.v1",
        "LP_source_sha256": LP_SOURCE_SHA, "LP_input_sha256": LP_INPUT_SHA,
        "LP_artifact_identities": {name: full_digest(lp_raw[name]) for name in names},
        "original_proposal": full_digest(original_raw),
        "exact_coefficient_l1": rational(norm), "coefficients_f64_hex": coefficient_raw.hex(),
        "basis_records": basis_records, "original_basis_scale_changes": 0,
        "new_Gram_or_basis_norm_reconstruction": False,
        "whole_LP_dual_certificate_reproved_here": False,
        "normal_external_LP_terminal_is_ROOT_observation_not_reexecuted_here": True}


def candidate_model_check(original, data, coefficients, baseline, floors, check):
    """Independent original-unit primal contraction; neither proxy flag vetoes actual work."""
    encoded = original["basis"]["unique_coefficient_matrix_f64_hex"]
    unique = decode_f64(bytes.fromhex(encoded), 2304)
    unique = [[F.from_float(x) for x in unique[48*i:48*(i+1)]] for i in range(48)]
    rows = original["model"]["scientific_quality_rows"]
    need(len(rows) == 96 and len(floors) == 8, "complete original quality target menu")
    c = list(map(F.from_float, coefficients))
    changes, deficits, upper_deficits = [], [], []
    products = 0
    for i, row in enumerate(rows):
        check()
        law, context, mode = LAW_ORDER[i//32], (i % 32)//4, i % 4
        index = None if mode == 0 else 6*context + 2*(mode-1) + int(law == "legacy_hamilton16")
        need((row["ordinal"], row["law"], row["context"], row["modality"], row["unique_gradient_row"])
             == (i, law, context, mode, index), "original three-law coordinate mapping")
        before = baseline["laws"][law]
        need(before["available"] is True and len(before["quality"]) == 32, "same actual anchor law")
        qrow = before["quality"][4*context+mode]
        need((qrow["context"], qrow["modality"]) == (context, mode), "anchor quality coordinate")
        q0, kappa = frac(qrow["expected"]), frac(floors[context][mode])
        need(frac(qrow["floor"]) == kappa == frac(row["kappa"])
             and q0 == frac(row["baseline_quality"]), "no baseline or kappa rebasing")
        if mode == 0:
            need(q0 == kappa == 1, "original full-support text equality boundary")
        delta = kappa-q0
        need(delta == frac(row["signed_exact_target_deficit"]), "same exact signed deficit")
        upper = F.from_float(decode_f64(bytes.fromhex(row["represented_deficit_f64_hex"]), 1)[0])
        need(upper >= delta, "same upper binary64 deficit")
        a = [F(0)]*48 if index is None else unique[index]
        total = F(0)
        for value, coefficient in zip(a, c):
            total += value*coefficient
            products += 1
        changes.append(total); deficits.append(delta); upper_deficits.append(upper)
    required = max(F(0), max(d-v for d, v in zip(deficits, changes)))
    bar_required = max(F(0), max(d-v for d, v in zip(upper_deficits, changes)))
    t0, bar_t0 = max(F(0), max(deficits)), max(F(0), max(upper_deficits))
    cert, system, result = data["CERTIFICATE.json"], data["LP_SYSTEM.json"], data["RESULT.json"]
    candidate = cert["candidate"]
    need(products == 4608 and candidate["quality_changes_exact"] == [rational(v) for v in changes],
         "complete independently contracted LP candidate model")
    need(candidate["t_required_exact_rhs"] == rational(required)
         and candidate["t_required_upper_F64_rhs"] == rational(bar_required)
         and system["original_t0_exact"] == rational(t0)
         and system["original_t0_upper_F64"] == rational(bar_t0), "both original-unit primal witnesses")
    exact_pass, upper_pass = required <= t0, bar_required <= bar_t0
    need(candidate["exact_rhs_original_t_bound_pass"] == exact_pass
         and candidate["upper_F64_rhs_original_t_bound_pass"] == upper_pass
         and result["candidate_proxy_flags"] == {
             "exact_rhs_original_t_bound_pass": exact_pass,
             "upper_F64_rhs_original_t_bound_pass": upper_pass}, "both proxy flags separately checked")
    return {"schema": "LP-candidate-independent-original-unit-primal-check.v1",
        "quality_positions": 96, "rational_multiply_terms": products,
        "quality_changes_exact": [rational(v) for v in changes],
        "t_required_exact_rhs": rational(required), "t_required_upper_F64_rhs": rational(bar_required),
        "t0_exact_rhs": rational(t0), "t0_upper_F64_rhs": rational(bar_t0),
        "exact_rhs_candidate_satisfies_original_t_bound": exact_pass,
        "upper_F64_rhs_candidate_satisfies_original_t_bound": upper_pass,
        "actual_endpoints_and_selection_are_not_skipped_when_flags_are_false": True,
        "primal_rechecked_from_saved_A_not_native_VJP": True,
        "saved_A_not_recomputed_from_native_files": True,
        "exact_model_zero_elasticity": required == 0,
        "true_codec_quality_certified_here": False}


def compose_from_lp(theta_raw, layout, gradient_records, baseline, floors, lp_raw, original_raw,
                    parse, read_gradient, check, progress, observer):
    need(hashlib.sha256(theta_raw).hexdigest() == BASELINE_SHA, "original theta0, not previous lambda1")
    protection = validate_protected_layout(layout)
    with observer.phase("lp_admission", "complete_received_data_LP"):
        coefficients, scales, original, data, admission = admit_lp_package(
            lp_raw, parse, original_raw, gradient_records, check)
    with observer.phase("model_check", "all_96_saved_A_primal_rows"):
        model_check = candidate_model_check(original, data, coefficients, baseline, floors, check)
    with observer.phase("direction_composition", "48_original_masked_dyadic_columns"):
        direction, trace = compose_direction(theta_raw, gradient_records, scales,
                                             coefficients, read_gradient, check, progress)
    progress.update(stage="coefficient_composition_complete_pending_actual_acceptance")
    report = {"schema": "original-basis-LP-coefficients-to-F64-direction.v1",
        "admission": admission, "text_protection": protection,
        "exact_model_check": model_check, "direction": trace,
        "new_VJP_calls": 0, "new_Gram_contractions": 0, "new_exact_norm_calls": 0,
        "new_solver_calls": 0, "original_basis_scales_preserved": True,
        "direction_uses_separate_F64_mul_then_add_in_original_row_order": True,
        "actual_F32_endpoint_radius_is_measured_from_original_theta0": True,
        "all_three_actual_endpoints_required_even_if_proxy_model_flags_fail": True,
        "whole_global_LP_or_neural_optimality_claimed": False}
    return direction, report
