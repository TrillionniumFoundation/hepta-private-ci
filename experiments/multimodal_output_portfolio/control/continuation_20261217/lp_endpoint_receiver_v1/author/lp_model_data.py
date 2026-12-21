"""Independent saved-model primal checks for LP coefficient endpoints.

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
SOURCE_SHA = "96376d1ccccb13bb4b0c788de8823f15c335acf6c22ea5195fe6a4062a747474"
INPUT_SHA = "777d786718e6afb7d5a2f70f547d30af21d24356347c3ff178b5c73a6b2ca9f9"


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


def receive(original_raw, original, lp_raw, lp, report, native, baseline_rows, floors, callback=None):
    need(CHECKS == 0 and all(v == 0 for v in WORK.values()), "fresh single-use data receiver")
    need(digest(original_raw)["sha256"] ==
         "a6ac42e64434c7e8a0bc466fc774325df7f4b23760f298f6b499e93a0b3b1bd1"
         and original["schema"] == "bounded-text-safe-signed-kappa-restoration-proposal.norm2d-observed.v1",
         "whole original saved model, no new basis")
    need(report["schema"] == "original-basis-LP-coefficients-to-F64-direction.v1"
         and report["new_VJP_calls"] == report["new_Gram_contractions"]
         == report["new_exact_norm_calls"] == report["new_solver_calls"] == 0
         and report["original_basis_scales_preserved"] is True,
         "new composition has no optimization or derivative call")
    need(set(lp_raw) == {"ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json", "CERTIFICATE.json",
                        "COEFFICIENTS.f64le", "RESULT.json", "RUNTIME.json", "ARTIFACT_MANIFEST.json"},
         "complete original LP publication")
    admission, system, cert, result = (lp[name] for name in
        ("ADMISSION.json", "LP_SYSTEM.json", "CERTIFICATE.json", "RESULT.json"))
    need(admission["source"]["sha256"] == SOURCE_SHA and admission["input_sha256"] == INPUT_SHA
         and admission["normal"] is True and result["numerical_candidate_available"] is True
         and result["solver_status"] == 0 and result["solver_success"] is True
         and result["option_forwarding_admission_pass"] is True
         and cert["coefficient_file_available"] is True, "same eligible single LP data result")
    coefficients_raw = lp_raw["COEFFICIENTS.f64le"]
    coeff = doubles(coefficients_raw, 48)
    WORK["coefficient_words"] += 48
    exact_coeff = [F(x) for x in coeff]
    norm = sum(map(abs, exact_coeff), F(0))
    need(norm <= 1 and cert["cleanup"]["coefficients_f64_hex"] == coefficients_raw.hex()
         and rat(cert["cleanup"]["exact_coefficient_l1"]) == norm,
         "exact represented L1 and actual exported words")
    imported = report["admission"]
    need(imported["LP_source_sha256"] == SOURCE_SHA and imported["LP_input_sha256"] == INPUT_SHA
         and imported["LP_artifact_identities"] == {name: digest(raw) for name, raw in lp_raw.items()}
         and imported["original_proposal"] == digest(original_raw)
         and imported["coefficients_f64_hex"] == coefficients_raw.hex()
         and rat(imported["exact_coefficient_l1"]) == norm
         and imported["original_basis_scale_changes"] == 0,
         "full original LP/basis operand identities, no manifest shortcut")
    encoded = original["basis"]["unique_coefficient_matrix_f64_hex"]
    need(encoded == system["unique_A_f64_hex"], "same original unscaled matrix")
    matrix_raw = bytes.fromhex(encoded)
    flat = doubles(matrix_raw, 2304)
    WORK["unique_A_words"] += 2304
    matrix = [[F(x) for x in flat[48*i:48*i+48]] for i in range(48)]
    records = original["model"]["scientific_quality_rows"]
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
                     and rat(saved["baseline_quality"]) == q0 and rat(saved["kappa"]) == kappa,
                     "same original model coordinate and reference")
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
        "schema": "LP-candidate-independent-original-unit-primal-check.v1",
        "quality_positions": 96, "rational_multiply_terms": 4608,
        "quality_changes_exact": [pair(x) for x in increments],
        "t_required_exact_rhs": pair(required), "t_required_upper_F64_rhs": pair(upper_required),
        "t0_exact_rhs": pair(t0), "t0_upper_F64_rhs": pair(bar_t0),
        "exact_rhs_candidate_satisfies_original_t_bound": exact_pass,
        "upper_F64_rhs_candidate_satisfies_original_t_bound": bar_pass,
        "actual_endpoints_and_selection_are_not_skipped_when_flags_are_false": True,
        "primal_rechecked_from_saved_A_not_native_VJP": True,
        "saved_A_not_recomputed_from_native_files": True,
        "exact_model_zero_elasticity": required == 0,
        "true_codec_quality_certified_here": False}
    need(report["exact_model_check"] == model_check, "entire producer primal record independently rebuilt")
    source_basis = original["basis"]["basis"]
    linked = imported["basis_records"]
    trace = report["direction"]
    need(len(source_basis) == len(linked) == len(native["records"]) == len(trace["trace"]) == 48
         and trace["order"] == list(range(48)), "all original composition operands and ordered trace")
    links = []
    for i, (old, record, native_row, step) in enumerate(zip(source_basis, linked, native["records"], trace["trace"])):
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
        need(record == expected and step["row"] == i and step["separate_multiply_then_add"] is True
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
    need(guard == 127/1024+2**-40 and 0 <= maximum <= guard
         and trace["protected_direction_coordinates_zero"] is True
         and trace["actual_F32_edit_norm_must_be_checked_separately"] is True,
         "declared final component gate retains separate actual endpoint gate")
    WORK["trace_words"] += 2
    need(WORK == {"coefficient_words": 48, "unique_A_words": 2304, "quality_rows": 96,
                  "primal_products": 4608, "saved_basis_links": 48, "trace_words": 146},
         "whole fixed saved-model reception menu")
    return {
        "schema": "LP-endpoint-independent-saved-model-primal-reception.v1",
        "normal": True, "work": dict(WORK), "exact_model_check": model_check,
        "exact_coefficient_L1": pair(norm), "basis_identity_links": links,
        "stored_A_assumed_as_received_data_not_recomputed_from_VJP": True,
        "new_Gram_entrywise_reconstruction": False, "basis_native_norm_reconstruction": False,
        "neural_VJP_correctness_reproved": False, "LP_weak_dual_reproved_here": False,
        "direction_from_native_rows_reconstruction": False,
        "partial_maxima_only_structurally_checked": True,
        "actual_media_quality_or_NDU_deduced_from_proxy": False,
        "proxy_flags_never_veto_actual_endpoint_evaluation_or_selection": True}
