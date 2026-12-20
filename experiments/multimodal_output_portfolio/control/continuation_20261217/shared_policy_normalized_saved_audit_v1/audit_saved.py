"""Two frozen local results: saved-data audit, no source import or scientific calls.
Missing normalized TRACE residuals are an explicit evidence gap, never fabricated.
"""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import zipfile
from fractions import Fraction

CHECKS = 0
START_CPU = time.process_time()
START_WALL = time.monotonic()
MODES = ("text", "image", "audio", "video")
TRAIN = ("mean", "implicit_cubic_q8over9")
OUTPUTS = ("ADMISSION.json", "GRADIENT_CHECK.json", "TRACE.json", "CANDIDATES.json", "RESULT.json")


def ck(ok, label):
    global CHECKS
    CHECKS += 1
    if CHECKS % 1024 == 0 and (time.process_time() - START_CPU > 18
                             or time.monotonic() - START_WALL > 25):
        raise TimeoutError("saved_audit_work_budget")
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(items):
    out = {}
    for k, v in items:
        ck(k not in out, "duplicate_json_key")
        out[k] = v
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_json")))


def frac(v):
    ck(type(v) is list and len(v) == 2 and all(type(x) is str for x in v), "rational_pair")
    a, b = map(int, v)
    ck(b > 0 and max(abs(a).bit_length(), b.bit_length()) <= 512, "rational_domain")
    return Fraction(a, b)


def pair(v):
    return [str(v.numerator), str(v.denominator)]


def read(path, cap):
    p = Path(path).resolve(strict=True)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        ck(stat.S_ISREG(a.st_mode) and 0 <= a.st_size <= cap, "bounded_regular_input")
        raw = f.read(cap + 1)
        b = os.fstat(f.fileno())
    c = p.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
    ck(len(raw) == a.st_size and all(getattr(a, k) == getattr(b, k) == getattr(c, k)
                                    for k in fields), "stable_input_read")
    return raw


def pinned(pin):
    raw = read(pin["path"], 2 << 20)
    ck(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "input_identity")
    return raw


def allocation(raw_hex):
    raw = bytes.fromhex(raw_hex)
    ck(len(raw) == 20, "five_saved_probability_words")
    words = struct.unpack("<5f", raw)
    ck(all(math.isfinite(x) and x > 0 for x in words), "positive_finite_probabilities")
    exact = [Fraction(*x.as_integer_ratio()) for x in words]
    quota = [11 * x / sum(exact) for x in exact]
    base = [x.numerator // x.denominator for x in quota]
    spare = 11 - sum(base)
    ck(0 <= spare < 5, "hamilton_spare")
    extra = set(sorted(range(5), key=lambda i: (-(quota[i] - base[i]), i))[:spare])
    return [1 + base[i] + (i in extra) for i in range(5)]


def masses(counts):
    ck(len(counts) == 9 and all(len(r) == 5 and all(type(x) is int and x >= 1 for x in r)
                               and sum(r) == 16 for r in counts), "nine_valid_count_rows")
    out = [Fraction(counts[0][4], 16)]
    for branch in range(8):
        row = counts[branch + 1]
        reach = Fraction(counts[0][branch // 2], 32)
        out.append(reach * Fraction(row[4], 16))
        for action in range(4):
            out.extend([reach * Fraction(row[action], 32)] * 2)
    ck(len(out) == 73 and sum(out) == 1 and min(out) > 0, "complete_73_leaf_law")
    return out


def assessment(saved, count_rows, quality_rows, kappas, videos):
    ck(len(saved["roots"]) == 8, "eight_assessment_roots")
    all_margins = []
    for c, row in enumerate(saved["roots"]):
        ck(row["context_for_audit_only"] == c and row["video_id"] == videos[c], "assessment_root_order")
        law = masses(count_rows[c])
        values = [sum(law[i] * quality_rows[c][i][m] for i in range(73)) for m in range(4)]
        margins = []
        for m, name in enumerate(MODES):
            item = row["quality_by_mode"][name]
            d = values[m] - kappas[c][m]
            ck(frac(item["mean"]) == values[m] and frac(item["kappa"]) == kappas[c][m]
               and frac(item["margin"]) == d and item["sign"] == (d > 0) - (d < 0), "exact_quality_and_margin")
            margins.append(d)
        all_margins.append(margins)
    ck(saved["all_32_exact_quality_floors_pass"] ==
       all(x >= 0 for row in all_margins for x in row), "assessment_all32_flag")
    return all_margins


def residual_preimage(multiplier, target):
    """Invert only the saved rounded/clamped subtraction, not the missing law.
    Multiplication of finite bounded binary64 C by 4 is exact here. Endpoints
    use real arithmetic and explicit ties-to-even; this is a necessary cell.
    """
    lam, y = Fraction(multiplier), float(target)
    if y == 0.0:
        lower = (lam - Fraction(1, 1 << 1075)) / 4
        return {"lower": pair(lower), "upper": None,
                "lower_inclusive": True, "upper_inclusive": False}
    previous = Fraction(math.nextafter(y, -math.inf))
    if y == 128.0:
        upper = (lam - (previous + Fraction(y)) / 2) / 4
        return {"lower": None, "upper": pair(upper),
                "lower_inclusive": False, "upper_inclusive": True}
    following = Fraction(math.nextafter(y, math.inf))
    even = struct.unpack("<Q", struct.pack("<d", y))[0] % 2 == 0
    lower = (lam - (Fraction(y) + following) / 2) / 4
    upper = (lam - (previous + Fraction(y)) / 2) / 4
    return {"lower": pair(lower), "upper": pair(upper),
            "lower_inclusive": even, "upper_inclusive": even}


def normalized_cohort_record(record, scales, kappas, constants, label):
    saved = record["normalized_constraint_residuals"]
    ck(len(saved) == len(record["roots"]) == 8 and all(len(row) == 4 for row in saved),
       "saved_normalized_residual_shape")
    differences = []
    for c in range(8):
        for m in range(4):
            value = saved[c][m]
            ck(type(value) in (int, float) and math.isfinite(value), "saved_normalized_residual_finite")
            if scales[c][m] == 0:
                ck(value == 0.0 and constants[c][m] is not None
                   and constants[c][m] >= kappas[c][m], "saved_inactive_constant_residual")
                from_quality = from_margin = Fraction(0)
            else:
                from_quality = (Fraction(record["roots"][c]["quality"][m]) - kappas[c][m]) / scales[c][m]
                from_margin = Fraction(record["roots"][c]["margins"][m]) / scales[c][m]
            differences.append({"context": c, "mode": MODES[m], "saved_centered_float": value,
                "raw_saved_quality_affine_fraction": pair(from_quality),
                "raw_saved_margin_scaled_fraction": pair(from_margin),
                "saved_minus_raw_quality_expression": pair(Fraction(value) - from_quality),
                "equality_required": False})
    ck(record["objective"] == math.fsum(r["utility"] for r in record["roots"]) / 8,
       "saved_cohort_objective_aggregation")
    return {"label": label, "rows": differences,
            "raw_quality_scaled_not_substituted_for_centered_float": True,
            "continuous_mass_and_exact_residual_not_independently_reconstructed": True}


def audit_run(cfg):
    normalized = cfg["constraint_units"] == "exact-complete-support-range-normalized"
    ck(normalized or cfg["constraint_units"] == "raw-quality", "frozen_constraint_units")
    check_start = CHECKS
    blobs = {name: pinned(pin) for name, pin in cfg["files"].items()}
    ck(set(blobs) == set(OUTPUTS) | {"bundle", "scientific_source", "local_entry", "local_contract"},
       "complete_nine_fixed_inputs")
    data = {name: parse(blobs[name]) for name in OUTPUTS}
    admission, grad, trace, candidates, result = [data[n] for n in OUTPUTS]
    ck(all(x["complete"] is True for x in data.values()), "complete_original_five_files")
    ck(result["local_run_id"] == cfg["local_run_id"]
       and result["status"] == "COMPLETED_SHARED_POLICY_REFERENCE_TRAINING_LOCAL"
       and result["input_unchanged_after_work"] is True
       and result["sources_and_contract_unchanged_after_work"] is True,
       "frozen_completed_producer_identity_and_postread_claims")
    ck(result["source_sha256"] == sha(blobs["scientific_source"])
       and result["entry_sha256"] == sha(blobs["local_entry"])
       and result["local_contract_sha256"] == sha(blobs["local_contract"])
       and result["bundle_sha256"] == sha(blobs["bundle"]), "actual_provenance_binding")
    for name in OUTPUTS[:-1]:
        ck(result["other_output_pins"][name] == {"bytes": len(blobs[name]), "sha256": sha(blobs[name])},
           "original_output_pin")
    with zipfile.ZipFile(io.BytesIO(blobs["bundle"])) as z:
        infos = z.infolist()
        ck(len(infos) == len({x.filename for x in infos}) == 16
           and sum(x.file_size for x in infos) == 2903455
           and all(not x.is_dir() and x.file_size <= 2 << 20
                   and not x.flag_bits & 1 for x in infos), "original_zip_namespace_and_size")
        members = {i.filename: z.read(i) for i in infos}
    contract = parse(members["INPUT_CONTRACT.json"])
    ck(contract == admission["input_contract"], "same_input_contract")
    ck(set(contract["original_files"]) == set(members) - {"INPUT_CONTRACT.json"}, "all_member_pins")
    for name, pin in contract["original_files"].items():
        ck(len(members[name]) == pin["bytes"] and sha(members[name]) == pin["sha256"], "member_bytes")
    mapping = parse(members["mapping.json"])
    floor_rows = [r for r in mapping["greater_equal_inequalities"] if r["kind"] == "quality"]
    ck(len(floor_rows) == 32, "original_32_floor_rows")
    floor_map = {(r["context"], r["modality"]): frac(r["rhs"]) for r in floor_rows}
    ck(len(floor_map) == 32, "unique_floor_rows")
    kappas = [[floor_map[c, m] for m in range(4)] for c in range(8)]
    ck([[pair(q) for q in row] for row in kappas] == admission["all_original_kappa"], "same_kappas")
    trees = [parse(members["tree_%02d.json" % c]) for c in range(8)]
    qualities, counts, videos, supports, constants, scales = [], [], [], [], [], []
    for c, tree in enumerate(trees):
        ck(tree["integer_total"] == 1024 and tree["failure_probability_count"] == 0
           and len(tree["leaves"]) == 73 and len(tree["policy_nodes"]) == 9, "complete_original_tree")
        count = [n["integer_counts"] for n in tree["policy_nodes"]]
        for node in tree["policy_nodes"]:
            ck(allocation(node["policy_f32_hex"]) == node["integer_counts"], "original_probability_to_counts")
        law = masses(count)
        q = []
        for i, leaf in enumerate(tree["leaves"]):
            ck(Fraction(leaf["count"], 1024) == law[i] and leaf["structural_complete"] is True
               and leaf["terminal_status"] == "complete", "original_leaf_probability")
            payloads = [tree["payloads"][j] for j in leaf["payload_ids"]]
            ck([p["mode"] for p in payloads] == list(MODES), "original_modality_order")
            row = [frac(p["quality"]) for p in payloads]
            ck(all(0 <= x <= 1 for x in row), "quality_domain")
            mapped = mapping["leaves"][73 * c + i]
            ck(mapped["context"] == c and mapped["leaf"] == i
               and [frac(v) for v in mapped["quality"]] == row, "mapping_leaf_quality")
            q.append(row)
        lo = [min(row[m] for row in q) for m in range(4)]
        hi = [max(row[m] for row in q) for m in range(4)]
        const = [lo[m] if lo[m] == hi[m] else None for m in range(4)]
        support = [lo[m] >= kappas[c][m] for m in range(4)]
        saved_support = admission["quality_feasibility"][c]
        ck(saved_support["exact_support_rows"] == support
           and saved_support["constant_quality"] == [pair(v) if v is not None else None for v in const],
           "exact_support_and_constant_rows")
        qualities.append(q); counts.append(count); videos.append(tree["video_id"])
        supports.append(support); constants.append(const); scales.append([hi[m] - lo[m] for m in range(4)])
    scale_evidence, coefficient_digest = [], hashlib.sha256()
    for c in range(8):
        for m, mode in enumerate(MODES):
            scale = scales[c][m]
            active = scale > 0
            ck(active or constants[c][m] is not None and constants[c][m] >= kappas[c][m],
               "zero_range_exactly_feasible")
            coefficients = ([Fraction(0)] * 73 if not active else
                            [(q[m] - kappas[c][m]) / scale for q in qualities[c]])
            ck(max(map(abs, coefficients)) <= 1 << 32, "finite_bounded_centered_coefficient_domain")
            payload = {"context": c, "mode": mode, "coefficients": [pair(v) for v in coefficients]}
            encoded = (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode()
            coefficient_digest.update(encoded)
            scale_evidence.append({"context_for_audit_only": c, "mode": mode,
                "range": pair(scale), "normalized_active": active,
                "raw_equivalent_dual_cap": pair(Fraction(128) / scale) if active else None,
                "raw_equivalent_residual_step": pair(Fraction(4) / scale ** 2) if active else None})
    if normalized:
        ck(result["constraint_scales"] == admission["problem"]["constraint_scales"] == scale_evidence,
           "all_32_exact_saved_normalization_scales")
        ck(result["method"] == admission["method"] == trace["method"] == candidates["method"]
           == grad["method"] and result["method"]["normalized_dual_cap"] == 128.0
           and result["method"]["dual_per_request_normalized_residual_step"] == 4.0,
           "normalized_method_headers")
        ck(trace["duals_and_lagrangian_use_normalized_constraint_units"] is True
           and trace["roots_quality_margins_and_feasibility_use_original_raw_units"] is True
           and result["cohort_entry_attempts"] == 227, "normalized_local_scope")
    incumbent = assessment(candidates["actual_saved_D16_baseline"], counts, qualities, kappas, videos)
    ck(all(v >= 0 for row in incumbent for v in row), "actual_incumbent_feasible")
    original_theta = struct.unpack("<115f", members["policy_original.f32le"])
    initial_hex = struct.pack("<115d", *original_theta).hex()
    expected_counts = {"adam_updates": 192, "cohort_evaluations": 227, "dual_row_updates": 6144,
                       "finite_difference_evaluations": 16, "integer_node_allocations": 144,
                       "recursive_root_evaluations": 1888, "shared_policy_node_forwards": 16488}
    ck(all(result["counters_before_final_publication"][k] == v for k, v in expected_counts.items()),
       "saved_counter_values")
    ck(grad["passed"] is True and len(grad["cases"]) == 8
       and grad["absolute_threshold"] == 5e-8, "gradient_check_saved_menu")
    actual_menu = set()
    for row in grad["cases"]:
        actual_menu.add((row["profile"], row["direction"], row["step"]))
        error = abs(row["central_difference"] - row["analytic"])
        ck(math.isfinite(error) and error == row["absolute_error"] and row["passed"] == (error <= 5e-8),
           "saved_gradient_difference_arithmetic")
    ck(actual_menu == {(p, d, h) for p in TRAIN for d in range(2) for h in (2.0**-14, 2.0**-16)},
       "complete_gradient_cases")
    ck(set(trace["trajectories"]) == set(TRAIN) and trace["numeric_margin"] == 1e-10,
       "trace_profiles_and_margin")
    ck(candidates["candidate_selection_precedes_integer_assessment"] is True
       and candidates["integer_assessment_does_not_reselect_iterates"] is True, "selection_order_claims")
    candidate_map = {c["training_profile"]: c for c in candidates["candidates"]}
    ck(len(candidates["candidates"]) == len(candidate_map) == 2 and set(candidate_map) == set(TRAIN),
       "two_candidate_records")
    profile_reports = []

    for name in TRAIN:
        rows = trace["trajectories"][name]
        candidate = candidate_map[name]
        ck(len(rows) == 97 and [r["iteration"] for r in rows] == list(range(97)), "complete_97_iterates")
        ck(rows[0]["theta_f64_hex"] == initial_hex and rows[0]["duals"] == [[0.0]*4 for _ in range(8)],
           "same_original_theta_zero_dual")
        max_dual, cap_hits, gradient_cap_hits, feasible_rows = 0.0, 0, 0, []
        exact_updates, missing_updates, exact_lagrangians = 0, 0, 0
        preimage_digest = hashlib.sha256()
        anchored = {}
        normalized_observations = []
        if normalized:
            initial = candidates["continuous_initial_reference_distinct_from_actual_baseline"][name]
            selected = candidate["continuous_selected_float_profiles"][name]
            anchored[0] = initial
            chosen_index = candidate["selected_iteration"]
            ck(type(chosen_index) is int and 0 <= chosen_index <= 96, "selected_index_domain")
            if chosen_index in anchored:
                ck(anchored[chosen_index] == selected, "coincident_anchor_identity")
            anchored[chosen_index] = selected
            for anchor_index, anchor in anchored.items():
                ck(anchor["roots"] == rows[anchor_index]["roots"]
                   and anchor["objective"] == rows[anchor_index]["objective"]
                   and anchor["feasible"] == rows[anchor_index]["feasible"], "saved_anchor_binding")
                normalized_observations.append(normalized_cohort_record(
                    anchor, scales, kappas, constants, label="trace_anchor_" + str(anchor_index)))
            for label, entries in (("selected", candidate["continuous_selected_float_profiles"]),
                                   ("rounded", candidate["rounded_theta_continuous_float_profiles"])):
                ck(set(entries) == {"mean", "recursive_mean_variance", "implicit_cubic_q8over9"},
                   "all_three_saved_candidate_profiles")
                shared = None
                for profile, record in entries.items():
                    normalized_observations.append(normalized_cohort_record(
                        record, scales, kappas, constants, label=label + ":" + profile))
                    if shared is None:
                        shared = record["normalized_constraint_residuals"]
                    else:
                        ck(shared == record["normalized_constraint_residuals"],
                           "same_saved_policy_normalized_residual_across_profiles")
        row_stats = [[{"minimum": None, "maximum": None, "negative_iterates": 0,
                       "failed_gate_iterates": 0, "max_dual": 0.0,
                       "first_transition_preimage": None, "last_transition_preimage": None}
                      for _ in range(4)] for _ in range(8)]
        for k, row in enumerate(rows):
            theta = struct.unpack("<115d", bytes.fromhex(row["theta_f64_hex"]))
            ck(all(math.isfinite(v) and abs(v) <= 4 for v in theta), "saved_theta_box")
            ck(len(row["roots"]) == len(row["duals"]) == 8, "eight_trace_roots")
            root_lagrangians = []
            for c, root in enumerate(row["roots"]):
                ck(root["context_for_audit_only"] == c and len(root["margins"]) == len(root["quality"]) == 4,
                   "trace_root_shape")
                ck(len(row["duals"][c]) == 4, "dual_shape")
                for m in range(4):
                    margin = (float(constants[c][m] - kappas[c][m]) if constants[c][m] is not None
                              else root["quality"][m] - float(kappas[c][m]))
                    ck(root["margins"][m] == margin
                       and root["feasible_rows"][m] == (supports[c][m] or margin >= 1e-10),
                       "saved_raw_margin_gate")
                    multiplier = row["duals"][c][m]
                    ck(math.isfinite(multiplier) and 0 <= multiplier <= 128, "saved_dual_domain")
                    max_dual = max(max_dual, multiplier)
                    cap_hits += multiplier == 128
                    stats = row_stats[c][m]
                    stats["minimum"] = margin if stats["minimum"] is None else min(stats["minimum"], margin)
                    stats["maximum"] = margin if stats["maximum"] is None else max(stats["maximum"], margin)
                    stats["negative_iterates"] += margin < 0
                    stats["failed_gate_iterates"] += not root["feasible_rows"][m]
                    stats["max_dual"] = max(stats["max_dual"], multiplier)
                    if k < 96:
                        target = rows[k+1]["duals"][c][m]
                        ck(type(target) in (int, float) and math.isfinite(target) and 0 <= target <= 128,
                           "next_dual_domain")
                        if not normalized or scales[c][m] == 0 or k in anchored:
                            residual = (margin if not normalized else 0.0 if scales[c][m] == 0 else
                                        anchored[k]["normalized_constraint_residuals"][c][m])
                            expected = min(128.0, max(0.0, multiplier - 4.0 * residual))
                            ck(target == expected, "saved_residual_exact_dual_recurrence")
                            exact_updates += 1
                        else:
                            missing_updates += 1
                        if normalized:
                            preimage = residual_preimage(multiplier, target)
                            item = {"iteration": k, "context": c, "mode": MODES[m], "interval": preimage}
                            encoded = (json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n").encode()
                            preimage_digest.update(encoded)
                            if k == 0:
                                stats["first_transition_preimage"] = preimage
                            if k == 95:
                                stats["last_transition_preimage"] = preimage
                residuals = (root["margins"] if not normalized else
                             anchored[k]["normalized_constraint_residuals"][c] if k in anchored else None)
                if residuals is not None:
                    root_lagrangians.append(root["utility"] + math.fsum(row["duals"][c][m] *
                                             residuals[m] for m in range(4)))
            feasible = all(all(r["feasible_rows"]) for r in row["roots"])
            ck(row["feasible"] == feasible
               and row["objective"] == math.fsum(r["utility"] for r in row["roots"]) / 8,
               "trace_feasibility_and_objective_aggregation")
            ck(math.isfinite(row["lagrangian"]), "saved_finite_lagrangian")
            if root_lagrangians:
                ck(len(root_lagrangians) == 8 and row["lagrangian"] == math.fsum(root_lagrangians) / 8,
                   "saved_residual_lagrangian_exact_aggregation")
                exact_lagrangians += 1
            norm = row["unclipped_gradient_l2"]
            ck(math.isfinite(norm) and norm >= 0
               and row["gradient_scale"] == (1.0 if norm <= 1 else 1.0 / norm), "saved_gradient_cap")
            gradient_cap_hits += row["gradient_scale"] < 1
            if feasible:
                feasible_rows.append(row)
        chosen = max(feasible_rows, key=lambda r: r["objective"]) if feasible_rows else rows[-1]
        expected_status = ("HIGHEST_OWN_OBJECTIVE_FEASIBLE_ITERATE" if feasible_rows
                           else "NO_NUMERICALLY_FEASIBLE_ITERATE_FINAL_DIAGNOSTIC")
        ck(candidate["selected_iteration"] == chosen["iteration"]
           and candidate["selected_theta_f64_hex"] == chosen["theta_f64_hex"]
           and candidate["selected_continuous_numerical_feasible"] == bool(feasible_rows)
           and candidate["selection_status"] == expected_status, "actual_selection_rule")
        own = candidate["continuous_selected_float_profiles"][name]
        ck(own["objective"] == chosen["objective"] and own["roots"] == chosen["roots"]
           and own["feasible"] == chosen["feasible"], "selected_continuous_saved_binding")
        theta = struct.unpack("<115d", bytes.fromhex(chosen["theta_f64_hex"]))
        expected_f32 = struct.pack("<115f", *theta)
        ck(expected_f32.hex() == candidate["policy_f32_word_hex"]
           and sha(expected_f32) == candidate["policy_f32_sha256"] and candidate["policy_words"] == 115,
           "selected_f64_to_f32_word_binding")
        count_rows = candidate["reference_integer_counts"]
        ck(len(count_rows) == len(candidate["reference_probability_f32_words"]) == 8, "candidate_eight_roots")
        for c in range(8):
            ck(len(candidate["reference_probability_f32_words"][c]) == 9, "candidate_nine_nodes")
            for n in range(9):
                ck(allocation(candidate["reference_probability_f32_words"][c][n]) == count_rows[c][n],
                   "candidate_saved_probability_to_exact_hamilton")
        cm = assessment(candidate["reference_integer_assessment"], count_rows, qualities, kappas, videos)
        integer_centered = []
        for c in range(8):
            law = masses(count_rows[c])
            for m in range(4):
                scale = scales[c][m]
                value = (sum(law[i] * (qualities[c][i][m] - kappas[c][m]) / scale
                             for i in range(73)) if scale else Fraction(0))
                ck(value == (cm[c][m] / scale if scale else 0), "exact_integer_centered_residual_identity")
                integer_centered.append({"context": c, "mode": MODES[m], "residual": pair(value),
                    "raw_margin": pair(cm[c][m]), "incumbent_margin": pair(incumbent[c][m]),
                    "relative_to_incumbent": pair(cm[c][m] - incumbent[c][m]),
                    "at_original_floor": cm[c][m] == 0, "strictly_above_original_floor": cm[c][m] > 0})
        t_roots, blocking, negative = [], [], []
        for c in range(8):
            limits = [Fraction(1)]
            for m in range(4):
                if cm[c][m] < 0:
                    limits.append(incumbent[c][m] / (incumbent[c][m] - cm[c][m]))
                    row = {"context": c, "video_id": videos[c], "mode": MODES[m],
                           "candidate_margin": pair(cm[c][m]), "incumbent_margin": pair(incumbent[c][m])}
                    negative.append(row)
                    if incumbent[c][m] == 0:
                        blocking.append(row)
            t_roots.append(min(limits))
        final_failures = [{"context": c, "mode": MODES[m], "raw_margin": chosen["roots"][c]["margins"][m]}
                          for c in range(8) for m in range(4) if not chosen["roots"][c]["feasible_rows"][m]]
        result_row = next(x for x in result["candidates"] if x["profile"] == name)
        ck(result_row["status"] == expected_status
           and result_row["selected_iteration"] == chosen["iteration"]
           and result_row["policy_f32_sha256"] == candidate["policy_f32_sha256"]
           and result_row["reference_integer_32_floors_pass"] ==
               candidate["reference_integer_assessment"]["all_32_exact_quality_floors_pass"],
           "final_result_candidate_binding")
        ck(candidate["deployed_or_adopted"] is False and candidate["full_checkpoint_created"] is False
           and candidate["Torch_actual_probabilities_counts_and_full_tree_verified"] is False,
           "candidate_scope_flags")
        profile_reports.append({"profile": name, "iterates": 97, "feasible_iterates": len(feasible_rows),
            "selected_iteration": chosen["iteration"], "selection_status": expected_status,
            "max_saved_dual": max_dual, "dual_cap_hits": cap_hits, "gradient_cap_hits": gradient_cap_hits,
            "selected_continuous_failed_rows": final_failures, "integer_negative_rows": negative,
            "zero_slack_blocking_rows": blocking, "common_episode_candidate_weight_max": pair(min(t_roots)),
            "per_input_episode_candidate_weight_max": [pair(t) for t in t_roots],
            "candidate_f32_sha256": sha(expected_f32),
            "constraint_units": cfg["constraint_units"],
            "saved_objective_initial": rows[0]["objective"],
            "saved_objective_selected": chosen["objective"],
            "saved_objective_difference": chosen["objective"] - rows[0]["objective"],
            "all_iteration_row_statistics": [dict(v, context=c, mode=MODES[m],
                initial_raw_margin=rows[0]["roots"][c]["margins"][m],
                selected_raw_margin=chosen["roots"][c]["margins"][m],
                raw_equivalent_max_dual=pair(Fraction(v["max_dual"]) / scales[c][m])
                    if normalized and scales[c][m] else None)
                for c, group in enumerate(row_stats) for m, v in enumerate(group)],
            "integer_centered_residuals_and_incumbent_comparison": integer_centered,
            "worst_selected_raw_margin": min(r["margins"][m] for r in chosen["roots"] for m in range(4)),
            "worst_integer_margin": pair(min(v for group in cm for v in group)),
            "dual_replay": {"total_transitions": 96 * 32, "exact_from_saved_residual_or_constant": exact_updates,
                "not_independently_reconstructible": missing_updates,
                "missing_residual_trajectory_is_not_validated_by_inverting_duals": True,
                "derived_preimages_sha256": preimage_digest.hexdigest() if normalized else None,
                "preimage_semantics": "Necessary real residual interval from saved duals and binary64 RNE clamp; not evidence of actual residual"},
            "lagrangians_exactly_reaggregated_from_saved_residuals": exact_lagrangians,
            "other_lagrangians_only_saved_finite": 97 - exact_lagrangians,
            "saved_normalized_residual_observations": normalized_observations})
    ck(result["actual_Torch_or_codec_or_generator_calls"] == result["new_random_trials"] ==
       result["old_model_tree_source_imports"] == 0 and result["normal_colab_attestation_claimed"] is False,
       "original_execution_scope")
    for name, pin in cfg["files"].items():
        ck(pinned(pin) == blobs[name], "all_nine_inputs_unchanged")
    scale_rows = [{"context": c, "video_id": videos[c], "mode": MODES[m],
                   "range": pair(scales[c][m]), "original_kappa": pair(kappas[c][m]),
                   "incumbent_margin": pair(incumbent[c][m]), "exact_support": supports[c][m],
                   "constant": pair(constants[c][m]) if constants[c][m] is not None else None}
                  for c in range(8) for m in range(4)]
    report = {"schema": "hepta.shared-policy.saved-comparison-run.v1", "complete": True,
        "status": "SAVED_DATA_CHECKS_COMPLETED_WITH_EXPLICIT_EVIDENCE_LIMITS",
        "checks": CHECKS - check_start, "local_run_id": cfg["local_run_id"],
        "constraint_units": cfg["constraint_units"],
        "exact_scale_evidence": scale_evidence,
        "exact_centered_73_by32_coefficients_sha256": coefficient_digest.hexdigest(),
        "input_pins": cfg["files"], "profiles": profile_reports, "quality_scale_rows": scale_rows,
        "saved_gradient_max_error": max(r["absolute_error"] for r in grad["cases"]),
        "saved_scientific_counters": result["counters_before_final_publication"],
        "normal_exit_external_to_this_audit": True,
        "not_recomputed": ["recursive objectives", "policy probabilities from theta", "analytic gradients",
                           "Adam theta updates", "Torch/generator/codec"],
        "new_model_or_optimizer_or_exp_log_calls": 0,
        "continuous_feasibility_is_saved_float_gate_not_exact_unknown_law": True,
        "root_specific_mixtures_are_not_automatically_a_new_admitted_policy": True}
    report["independent_complete_normalized_transition_replay"] = False if normalized else True
    report["no_missing_centered_residual_was_reconstructed_from_policy"] = True
    return report


def main():
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("audit_alarm30")))
    signal.alarm(30)
    for kind, desired in ((resource.RLIMIT_CPU, (20, 21)), (resource.RLIMIT_AS, (256 << 20, 256 << 20)),
                          (resource.RLIMIT_FSIZE, (1 << 20, 1 << 20)), (resource.RLIMIT_NOFILE, (64, 64)),
                          (resource.RLIMIT_CORE, (0, 0))):
        old = resource.getrlimit(kind)
        hard = desired[1] if old[1] == resource.RLIM_INFINITY else min(old[1], desired[1])
        soft = min(desired[0], hard) if old[0] == resource.RLIM_INFINITY else min(old[0], desired[0], hard)
        resource.setrlimit(kind, (soft, hard))
    ck(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16),
       "fixed_saved_arithmetic_python31216")
    ck(len(sys.argv) == 4, "input_sha_output_arguments")
    config_raw = read(sys.argv[1], 32768)
    ck(sha(config_raw) == sys.argv[2], "frozen_audit_input")
    cfg = parse(config_raw)
    ck(cfg["schema"] == "hepta.shared-policy.raw-normalized-saved-audit-input.v1", "audit_schema")
    own = read(__file__, 65536)
    ck(sha(own) == cfg["reader_sha256"] and len(cfg["runs"]) == 2, "reader_and_two_runs")
    ck([r["constraint_units"] for r in cfg["runs"]] ==
       ["raw-quality", "exact-complete-support-range-normalized"], "fixed_comparison_order")
    ck(cfg["runs"][0]["files"]["bundle"] == cfg["runs"][1]["files"]["bundle"], "same_frozen_bundle")
    reports = [audit_run(run) for run in cfg["runs"]]
    ck(reports[0]["quality_scale_rows"] == reports[1]["quality_scale_rows"], "same_32_floors_ranges_incumbent")
    comparisons = []
    for old, new in zip(reports[0]["profiles"], reports[1]["profiles"]):
        ck(old["profile"] == new["profile"], "profile_comparison_order")
        comparisons.append({"profile": old["profile"],
            "raw_feasible_iterates": old["feasible_iterates"],
            "normalized_feasible_iterates": new["feasible_iterates"],
            "raw_selected_failed_rows": old["selected_continuous_failed_rows"],
            "normalized_selected_failed_rows": new["selected_continuous_failed_rows"],
            "raw_integer_negative_rows": old["integer_negative_rows"],
            "normalized_integer_negative_rows": new["integer_negative_rows"],
            "raw_worst_margin": old["worst_selected_raw_margin"],
            "normalized_worst_margin": new["worst_selected_raw_margin"],
            "raw_dual_cap_hits": old["dual_cap_hits"], "normalized_dual_cap_hits": new["dual_cap_hits"],
            "raw_gradient_cap_hits": old["gradient_cap_hits"], "normalized_gradient_cap_hits": new["gradient_cap_hits"],
            "raw_common_episode_weight_max": old["common_episode_candidate_weight_max"],
            "normalized_common_episode_weight_max": new["common_episode_candidate_weight_max"],
            "saved_data_no_causal_hardware_equivalence_claim": True})
    ck(read(sys.argv[1], 32768) == config_raw and read(__file__, 65536) == own,
       "reader_and_config_postidentity")
    report = {"schema": "hepta.shared-policy.raw-normalized-saved-audit-report.v1",
        "complete": True, "all_available_checks_pass": True, "checks_before_publication": CHECKS,
        "status": "SAVED_ONLY_COMPARISON_COMPLETE_WITH_MISSING_TRACE_RESIDUALS_EXPLICIT",
        "runs": reports, "comparisons": comparisons,
        "scientific_source_import_or_execution": False, "model_optimizer_exp_log_calls": 0,
        "normal_training_exit_external_to_this_reader": True,
        "new_adoption_or_reselection": False, "continuous_class_feasibility_decided": False,
        "reader_runtime": {"python": sys.version, "executable": sys.executable},
        "missing_normalized_trace_residuals_cannot_be_exactly_replayed": True,
        "cpu_seconds_before_publication": time.process_time() - START_CPU,
        "wall_seconds_before_publication": time.monotonic() - START_WALL}
    body = (json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    ck(len(body) <= 1 << 20, "audit_report_cap")
    target = Path(sys.argv[3]).resolve(strict=False)
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        ck(f.write(body) == len(body), "complete_report_write")
        f.flush(); os.fsync(f.fileno())
    ck(read(target, 1 << 20) == body, "report_readback")
    signal.alarm(0)
    print(json.dumps({"complete": True, "checks_after_publication": CHECKS,
                      "bytes": len(body), "sha256": sha(body)}, sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:
        signal.alarm(0)
        print(json.dumps({"complete": False, "error_type": type(e).__name__, "reason": str(e)[:240],
                          "checks": CHECKS, "new_scientific_calls": 0}, allow_nan=False), flush=True)
        raise SystemExit(1)



