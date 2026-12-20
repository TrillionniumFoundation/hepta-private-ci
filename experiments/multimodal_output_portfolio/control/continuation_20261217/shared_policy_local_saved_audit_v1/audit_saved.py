"""Saved-data audit only: no scientific import, forward, gradient or optimization."""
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
import zipfile
from fractions import Fraction

CHECKS = 0
MODES = ("text", "image", "audio", "video")
TRAIN = ("mean", "implicit_cubic_q8over9")
OUTPUTS = ("ADMISSION.json", "GRADIENT_CHECK.json", "TRACE.json", "CANDIDATES.json", "RESULT.json")


def ck(ok, label):
    global CHECKS
    CHECKS += 1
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


def main():
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("audit_alarm20")))
    signal.alarm(20)
    for kind, desired in ((resource.RLIMIT_CPU, (10, 11)), (resource.RLIMIT_AS, (256 << 20, 256 << 20)),
                          (resource.RLIMIT_FSIZE, (1 << 20, 1 << 20)), (resource.RLIMIT_CORE, (0, 0))):
        old = resource.getrlimit(kind)
        hard = desired[1] if old[1] == resource.RLIM_INFINITY else min(old[1], desired[1])
        soft = min(desired[0], hard) if old[0] == resource.RLIM_INFINITY else min(old[0], desired[0], hard)
        resource.setrlimit(kind, (soft, hard))
    ck(len(sys.argv) == 4, "input_sha_output_arguments")
    config_raw = read(sys.argv[1], 16384)
    ck(sha(config_raw) == sys.argv[2], "frozen_audit_input")
    cfg = parse(config_raw)
    ck(cfg["schema"] == "hepta.shared-policy.saved-audit-input.v1", "audit_schema")
    own = read(__file__, 32768)
    ck(sha(own) == cfg["reader_sha256"], "reader_identity")
    blobs = {name: pinned(pin) for name, pin in cfg["files"].items()}
    ck(set(blobs) == set(OUTPUTS) | {"bundle", "scientific_source", "local_entry", "local_contract"},
       "complete_nine_fixed_inputs")
    data = {name: parse(blobs[name]) for name in OUTPUTS}
    admission, grad, trace, candidates, result = [data[n] for n in OUTPUTS]
    ck(all(x["complete"] is True for x in data.values()), "complete_original_five_files")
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
           and sum(x.file_size for x in infos) == 2903455, "original_zip_namespace_and_size")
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
                    if k < 96:
                        expected = min(128.0, max(0.0, multiplier - 4.0 * margin))
                        ck(rows[k+1]["duals"][c][m] == expected, "saved_dual_recurrence")
                root_lagrangians.append(root["utility"] + math.fsum(row["duals"][c][m] *
                                         root["margins"][m] for m in range(4)))
            feasible = all(all(r["feasible_rows"]) for r in row["roots"])
            ck(row["feasible"] == feasible
               and row["objective"] == math.fsum(r["utility"] for r in row["roots"]) / 8
               and row["lagrangian"] == math.fsum(root_lagrangians) / 8, "trace_feasibility_and_aggregation")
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
            "candidate_f32_sha256": sha(expected_f32)})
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
    report = {"schema": "hepta.shared-policy.saved-audit-report.v1", "complete": True,
        "status": "SAVED_DATA_VERIFIED_ORIGINAL_TRAINING_FAILURE_RETAINED", "checks": CHECKS,
        "input_pins": cfg["files"], "profiles": profile_reports, "quality_scale_rows": scale_rows,
        "saved_gradient_max_error": max(r["absolute_error"] for r in grad["cases"]),
        "saved_scientific_counters": result["counters_before_final_publication"],
        "normal_exit_external_to_this_audit": True,
        "not_recomputed": ["recursive objectives", "policy probabilities from theta", "analytic gradients",
                           "Adam theta updates", "Torch/generator/codec"],
        "new_model_or_optimizer_or_exp_log_calls": 0,
        "continuous_feasibility_is_saved_float_gate_not_exact_unknown_law": True,
        "root_specific_mixtures_are_not_automatically_a_new_admitted_policy": True}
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



