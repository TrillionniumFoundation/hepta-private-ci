"""Independent saved-model primal checks for fresh anchored LP endpoints.

No producer, Torch, native VJP, Gram, norm kernel, solver or codec is imported.
The represented A is a saved-data assumption; actual quality is checked elsewhere.
"""
from array import array
from fractions import Fraction as F
import hashlib
import math
import struct
import sys

CHECKS = 0
WORK = {"coefficient_words": 0, "unique_A_words": 0, "quality_rows": 0,
        "primal_products": 0, "saved_basis_links": 0, "trace_words": 0}
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
SOURCE_SHA = "a2f0acf34090cb8607fc2853b8bee60ea722faa52a31ebe0df53a4d859c0f174"


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(why)


def pair(value):
    value = F(value)
    return [str(value.numerator), str(value.denominator)]


def rat(value):
    need(type(value) is list and len(value) == 2
         and all(type(x) is str and 1 <= len(x) <= 4096 for x in value), "bounded exact pair")
    result = F(int(value[0]), int(value[1]))
    need(pair(result) == value, "canonical reduced rational data")
    return result


def doubles(raw, count):
    need(type(raw) is bytes and len(raw) == 8*count, "complete F64 words")
    words = array("d")
    words.frombytes(raw)
    need(words.itemsize == 8, "actual word width")
    if sys.byteorder != "little":
        words.byteswap()
    need(all(math.isfinite(x) for x in words), "finite saved F64 words")
    return list(words)


def word(text):
    need(type(text) is str and len(text) == 16 and text == text.lower(), "one canonical F64 hex word")
    raw = bytes.fromhex(text)
    need(raw.hex() == text, "canonical complete hex")
    return doubles(raw, 1)[0]


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()}


def receive(model_raw, model, lp_request_raw, lp_request, lp_raw, lp, report, basis,
            parent_primal, native, baseline_rows, floors, radius_record, callback=None):
    need(CHECKS == 0 and all(v == 0 for v in WORK.values()), "fresh single-use data receiver")
    need(model["schema"] == "fresh-anchored-feedback-signed-kappa-LP-data.v1"
         and model["new_VJP_rows"] == 48 and model["new_Gram_contractions"] == 2304
         and model["saved_old_A_or_old_VJP_reused"] is False, "complete same-current-proxy represented model")
    need(report["schema"] == "fresh-anchored-single-LP-restoration-proposal.v1"
         and report["fresh_VJP_rows"] == 48 and report["all_new_Gram_entries"] == 2304
         and report["one_LP"] is True, "complete fresh current proposal")
    need(set(lp_raw) == {"ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json", "CERTIFICATE.json",
                        "COEFFICIENTS.f64le", "RESULT.json", "RUNTIME.json", "ARTIFACT_MANIFEST.json"},
         "complete original child LP publication")
    admission, system, cert, result = (lp[name] for name in
        ("ADMISSION.json", "LP_SYSTEM.json", "CERTIFICATE.json", "RESULT.json"))
    need(lp_request["source"]["sha256"] == SOURCE_SHA
         and lp_request["model"] == {"relative_path": "actual_one/ANCHORED_MODEL.json", **digest(model_raw)}
         and admission["source"] == lp_request["source"]
         and admission["input_sha256"] == digest(lp_request_raw)["sha256"]
         and admission["model"] == lp_request["model"]
         and admission["normal"] is True and result["numerical_candidate_available"] is True
         and result["solver_status"] == 0 and result["solver_success"] is True
         and result["option_forwarding_admission_pass"] is True
         and result["work"]["solver_calls"] == 1 and cert["coefficient_file_available"] is True,
         "actual eligible child binds this current matrix and source, no old LP reuse")
    coefficients_raw = lp_raw["COEFFICIENTS.f64le"]
    coeff = doubles(coefficients_raw, 48)
    WORK["coefficient_words"] += 48
    exact_coeff = [F(x) for x in coeff]
    norm = sum(map(abs, exact_coeff), F(0))
    need(norm <= 1 and cert["cleanup"]["coefficients_f64_hex"] == coefficients_raw.hex()
         and rat(cert["cleanup"]["exact_coefficient_l1"]) == norm,
         "exact actual represented L1 and complete coefficient words")
    encoded = model["unique_A_f64_hex"]
    need(encoded == system["unique_A_f64_hex"] == basis["unique_coefficient_matrix_f64_hex"],
         "same current unscaled matrix in model, basis and child")
    matrix_raw = bytes.fromhex(encoded)
    flat = doubles(matrix_raw, 2304)
    WORK["unique_A_words"] += 2304
    matrix = [[F(x) for x in flat[48*i:48*i+48]] for i in range(48)]
    records = model["scientific_quality_rows"]
    need(len(records) == len(baseline_rows) == 96 and len(floors) == 8
         and all(len(x) == 4 for x in floors), "whole scientific coordinate menu")
    increments, exact_d, bar_d = [], [], []
    for law_number, law in enumerate(LAWS):
        for context in range(8):
            for mode in range(4):
                ordinal = law_number*32 + context*4 + mode
                if callback is not None:
                    callback("LP_original_quality_coordinate", ordinal)
                before, saved = baseline_rows[ordinal], records[ordinal]
                need((before["law"], before["context"], before["modality"]) == (law, context, mode),
                     "independently decoded baseline coordinate")
                q0, kappa = rat(before["expected"]), rat(floors[context][mode])
                need(0 <= q0 <= 1 and 0 <= kappa <= 1, "original quality ranges")
                index = None if mode == 0 else (context*3+mode-1)*2 + int(law_number == 2)
                need((saved["ordinal"], saved["law"], saved["context"], saved["modality"], saved["unique_gradient_row"])
                     == (ordinal, law, context, mode, index)
                     and rat(saved["anchor_quality"]) == q0 and rat(saved["kappa"]) == kappa,
                     "same current anchored model coordinate and original kappa")
                if mode == 0:
                    need(q0 == kappa == 1, "text equality boundary")
                d = kappa-q0
                upper_float = word(saved["represented_deficit_f64_hex"])
                upper, predecessor = F(upper_float), math.nextafter(upper_float, -math.inf)
                need(math.isfinite(predecessor) and F(predecessor) < d <= upper
                     and rat(saved["signed_exact_target_deficit"]) == d,
                     "least original upper F64 representation")
                row = [F(0)]*48 if index is None else matrix[index]
                change = F(0)
                for j in range(48):
                    change += row[j]*exact_coeff[j]
                    WORK["primal_products"] += 1
                increments.append(change); exact_d.append(d); bar_d.append(upper)
                WORK["quality_rows"] += 1
    required = max([F(0)]+[d-v for d, v in zip(exact_d, increments)])
    upper_required = max([F(0)]+[d-v for d, v in zip(bar_d, increments)])
    t0, bar_t0 = max([F(0)]+exact_d), max([F(0)]+bar_d)
    candidate = cert["candidate"]
    need(candidate["quality_changes_exact"] == [pair(v) for v in increments]
         and candidate["t_required_exact_rhs"] == pair(required)
         and candidate["t_required_upper_F64_rhs"] == pair(upper_required)
         and system["original_t0_exact"] == pair(t0) and system["original_t0_upper_F64"] == pair(bar_t0),
         "LP and independent current original-unit primal agree")
    exact_pass, bar_pass = required <= t0, upper_required <= bar_t0
    need(candidate["exact_rhs_original_t_bound_pass"] == exact_pass
         and candidate["upper_F64_rhs_original_t_bound_pass"] == bar_pass
         and result["candidate_proxy_flags"] == {
             "exact_rhs_original_t_bound_pass": exact_pass,
             "upper_F64_rhs_original_t_bound_pass": bar_pass}, "two separate model flags")
    model_check = {
        "schema": "current-anchored-parent-exact-primal-recheck.v1",
        "rational_multiply_terms": 4608, "coefficient_l1": pair(norm),
        "quality_changes_exact": [pair(x) for x in increments],
        "signed_deficits_exact": [pair(x) for x in exact_d],
        "upper_F64_deficits_exact": [pair(x) for x in bar_d],
        "t_required_exact_rhs": pair(required), "t0_exact_rhs": pair(t0),
        "t_required_upper_F64_rhs": pair(upper_required), "t0_upper_F64_rhs": pair(bar_t0),
        "exact_rhs_candidate_satisfies_original_t_bound": exact_pass,
        "upper_F64_rhs_candidate_satisfies_original_t_bound": bar_pass,
        "actual_endpoints_run_even_if_either_proxy_flag_is_false": True,
        "weak_dual_is_child_exact_certificate_not_parent_recomputed": True,
        "neural_derivative_and_actual_feasibility_claimed": False}
    need(parent_primal == model_check, "entire current parent primal record independently rebuilt")
    source_basis = basis["basis"]
    need(source_basis == model["basis"], "all complete current basis records shared by model and report")
    trace = report["composition"]
    need(len(source_basis) == len(native["records"]) == len(trace["trace"]) == 48
         and trace["order"] == list(range(48)), "all original composition operands and ordered trace")
    links = []
    for i, (old, native_row, step) in enumerate(zip(source_basis, native["records"], trace["trace"])):
        if callback is not None:
            callback("saved_basis_link", i)
        scale = F(word(old["scale_f64_hex"]))
        need(scale > 0 and scale.numerator & (scale.numerator-1) == 0
             and scale.denominator & (scale.denominator-1) == 0, "positive exact dyadic scale")
        exponent = scale.numerator.bit_length()-scale.denominator.bit_length()
        need(exponent == old["scale_pow2_exponent"] and old["row"] == native_row["ordinal"] == i
             and old["source_gradient_sha256"] == native_row["file"]["sha256"]
             and old["text_projection_before_exact_norm_and_scale"] is True,
             "original projected column and source identity")
        expected = {
            "row": i, "source_gradient_file": native_row["file"],
            "scale_f64_hex": old["scale_f64_hex"], "scale_pow2_exponent": exponent,
            "saved_exact_norm": old["exact_norm"]["exact_square_sum"],
            "saved_norm_kernel_not_reexecuted": True}
        need(step["row"] == i and step["separate_multiply_then_add"] is True
             and step["scale_f64_hex"] == old["scale_f64_hex"]
             and step["coefficient_f64_hex"] == coefficients_raw[8*i:8*i+8].hex(),
             "all trace operands are original scale and new cleaned coefficient")
        partial = word(step["partial_max_abs_f64_hex"])
        need(partial >= 0, "reported partial maximum is finite nonnegative, not independently recomposed")
        WORK["trace_words"] += 3
        WORK["saved_basis_links"] += 1
        links.append(expected)
    maximum = word(trace["actual_max_abs_f64_hex"])
    guard = word(trace["component_guard_f64_hex"])
    need(guard == radius_record["remaining_radius_numerator"]/1024+2**-40 and 0 <= maximum <= guard
         and trace["protected_direction_coordinates_zero"] is True
         and trace["actual_F32_edit_norm_must_be_checked_separately"] is True,
         "declared final component gate retains separate actual endpoint gate")
    WORK["trace_words"] += 2
    need(WORK == {"coefficient_words": 48, "unique_A_words": 2304, "quality_rows": 96,
                  "primal_products": 4608, "saved_basis_links": 48, "trace_words": 146},
         "whole fixed saved-model reception menu")
    return {
        "schema": "anchored-endpoint-independent-saved-model-primal-reception.v1",
        "normal": True, "work": dict(WORK), "exact_model_check": model_check,
        "exact_coefficient_L1": pair(norm), "basis_identity_links": links,
        "stored_A_assumed_as_received_data_not_recomputed_from_VJP": True,
        "cleanup_algorithm_independently_replayed": False,
        "actual_cleaned_coefficients_exact_L1_and_primal_rebuilt": True,
        "new_Gram_entrywise_reconstruction": False, "basis_native_norm_reconstruction": False,
        "neural_VJP_correctness_reproved": False, "LP_weak_dual_reproved_here": False,
        "direction_from_native_rows_reconstruction": False,
        "partial_maxima_only_structurally_checked": True,
        "actual_media_quality_or_NDU_deduced_from_proxy": False,
        "proxy_flags_never_veto_actual_endpoint_evaluation_or_selection": True}
