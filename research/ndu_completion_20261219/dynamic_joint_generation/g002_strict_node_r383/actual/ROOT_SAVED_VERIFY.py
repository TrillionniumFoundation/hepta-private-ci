"""Independent exact arithmetic review of saved g002 records, not an H rerun."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
from fractions import Fraction as Q

REPORT_SHA = "70da86dacc8cfe6696e034ba1627fde4686085be0ad0e0234a7e34984659073f"
REPORT_BYTES = 365510
checks = 0


def need(value, label):
    global checks
    checks += 1
    if not value:
        raise ValueError(label)


def rational(pair):
    need(type(pair) is list and len(pair) == 2, "rational shape")
    need(all(type(x) is str and len(x) <= 1300 for x in pair), "bounded rational strings")
    value = Q(*map(int, pair))
    need([str(value.numerator), str(value.denominator)] == pair, "canonical fraction")
    return value


def interval(pair):
    need(type(pair) is list and len(pair) == 2, "interval shape")
    lo, hi = map(rational, pair)
    need(lo <= hi, "interval order")
    return lo, hi


def ieee(word):
    need(type(word) is str and len(word) == 16, "binary64 word")
    value = struct.unpack(">d", bytes.fromhex(word))[0]
    need(math.isfinite(value), "finite word")
    return Q(*value.as_integer_ratio())


def packed(value):
    return [str(value.numerator), str(value.denominator)]


def grid_floor(value, scale):
    return Q((value.numerator * scale) // value.denominator, scale)


def grid_ceil(value, scale):
    return -grid_floor(-value, scale)


def check_inverse(row, spec, a, b):
    need(row["role"] == spec["role"] and row["status"] == "ENCLOSED", "fixed inverse role")
    rhs = rational(spec["rhs"])
    need(rational(row["rhs"]) == rhs, "fixed rhs")
    res, journal = row["result"], row["journal"]
    need(journal["result"] == res and journal["steps"] == res["steps"], "complete journal identity")
    need(journal["status"] == res["status"] == "ENCLOSED", "inverse complete")
    need(journal["target"] == res["target"] == "SOURCE_COEFFICIENT_REAL_LIFT", "H target")
    q = spec["output_bits"]
    need(q == journal["output_bits"] == 80, "frozen q80")
    p, scale, tol = q + 24, 1 << (q + 24), Q(1, 1 << q)
    need(interval(res["rhs"]) == (rhs, rhs) == interval(journal["rhs"]), "point rhs")
    boundary = interval(res["domain_lower_h_interval"])
    need(boundary == interval(journal["domain_lower_h_interval"]), "domain journal")
    need(boundary[1] <= rhs <= 0, "certified domain")
    need(boundary[1] - boundary[0] <= Q(128, scale), "domain H width")
    need(all((x * scale).denominator == 1 for x in boundary), "domain dyadic grid")
    before = (Q(-4), Q(0))
    for index, step in enumerate(res["steps"]):
        need(step["iteration"] == index, "continuous step numbering")
        need(interval(step["before"]) == before, "continuous bracket")
        middle = rational(step["middle"])
        need(middle == sum(before) / 2, "exact bisection midpoint")
        h_lo, h_hi = interval(step["h_interval"])
        need(all((x * scale).denominator == 1 for x in (h_lo, h_hi)), "H outward grid")
        need(h_hi - h_lo <= Q(128, scale), "H analytic width bound")
        branch = step["branch"]
        if h_hi < rhs:
            need(branch == "ROOT_RIGHT", "separated right branch")
            expected = (max(before[0], grid_floor(middle, scale)), before[1])
        elif h_lo > rhs:
            need(branch == "ROOT_LEFT", "separated left branch")
            expected = (before[0], min(before[1], grid_ceil(middle, scale)))
        else:
            need(branch == "OVERLAP_SLOPE", "overlap branch")
            expected = (max(before[0], grid_floor(middle + (rhs - h_hi) / (a - b), scale)),
                        min(before[1], grid_ceil(middle + (rhs - h_lo) / (a - b), scale)))
        after = interval(step["after"])
        need(after == expected, "exact outward bracket update")
        need(before[0] <= after[0] <= after[1] <= before[1], "bracket nesting")
        before = after
    need(interval(res["bracket"]) == before, "terminal bracket")
    need(rational(res["width"]) == before[1] - before[0] <= tol, "terminal width")
    need(rational(res["tolerance"]) == tol, "fixed tolerance")
    need(res["iterations"] == len(res["steps"]) <= q + 8, "iteration budget")
    work = res["work"]
    need(work == journal["work"], "complete work journal")
    need(work["working_bits"] == p and work["target"] == res["target"], "working precision")
    need(work["h_calls"] == len(res["steps"]) + 1, "H calls")
    need(work["exp_calls"] == work["h_calls"], "exp calls")
    need(work["log_calls"] == 2 * work["h_calls"] + 1, "log calls")
    need(0 < work["operations"] <= work["operation_limit"] == 1000000, "bounded work")
    need(0 < work["maximum_integer_bits"] <= work["integer_bits_limit"] == 16384, "bounded integer")
    return before, len(res["steps"]), work["h_calls"]


def main(root):
    raw = (root / "STDOUT.original.json").read_bytes()
    need(len(raw) == REPORT_BYTES and hashlib.sha256(raw).hexdigest() == REPORT_SHA, "full original bytes")
    data = json.loads(raw)
    need(data["status"] == "ENCLOSED_FIXED_NODE" and data["passed"] is True, "actual status")
    need(data["primary_error"] is None and data["integrity_error"] is None, "no hidden failure")
    need(data["inverse_started"] == data["inverse_completed"] == 3, "exact three inverses")
    for name in ("new_isqrt_calls", "new_provider_calls", "new_risk_solver_calls",
                 "new_model_forward_backward_updates"):
        need(data[name] == 0, "no added work: " + name)
    need(data["source_before"] == data["source_after"], "source stable")
    packet = json.loads((root / "SOURCE_PACKET.original.json").read_bytes())
    expected_source = {x["name"]: [x["bytes"], x["sha256"]] for x in packet["files"] if x["name"].endswith(".py")}
    need(expected_source == data["source_before"], "all four executed source identities")
    for item in packet["files"]:
        source = item["text"].encode()
        need([len(source), hashlib.sha256(source).hexdigest()] == [item["bytes"], item["sha256"]], "full source member")
    saved = data["prepared"]
    need(saved["selected_original_label"] == "stratified_global_only.g001.trial.1", "original selected node")
    need(saved["logical_generation"] == 2, "original logical generation")
    need(data["input_after"] == [saved["metadata_pin"], saved["events_pin"], saved["risk_pin"]], "input pin join")
    expected_keys = ["image.train.row." + str(i) for i in range(64)]
    expected_keys += ["speech.train.row." + str(i) for start in (0, 64, 128, 192) for i in range(start, start + 16)]
    need(saved["ordered_task_keys"] == expected_keys, "complete exact task ordering")
    p = rational(saved["nominal_probability_per_atom"])
    need(p == Q(1, 128), "nominal p")
    words = saved["continuation_binary64_words"]
    need(len(words) == 128, "full payoff vector")
    ys = [ieee(x) for x in words]
    need(all(Q(-9, 4) <= y <= Q(-1, 4) for y in ys), "shared complete payoff box")
    mean = sum(ys, Q(0)) * p
    variance = sum((y * y for y in ys), Q(0)) * p - mean * mean
    need(mean == rational(saved["exact_mean"]), "independent exact mean")
    need(variance == rational(saved["exact_variance"]) >= 0, "second-moment variance")
    sqrt_lo, sqrt_hi = interval(saved["saved_sqrt_enclosure"])
    need(1 <= sqrt_lo <= sqrt_hi and sqrt_lo * sqrt_lo <= 1 + variance <= sqrt_hi * sqrt_hi,
         "saved square-root enclosure checked by squares")
    need(sqrt_hi - sqrt_lo <= Q(1, 1 << 128), "saved sqrt width")
    beta, a, b = ieee("3fb999999999999a"), ieee("3ff051eb851eb852"), ieee("3f747ae147ae147b")
    need((rational(saved["H_a"]), rational(saved["H_b"]), rational(saved["H_slope_lower"])) ==
         (a, b, a - b), "source coefficient and slope lift")
    f_band = (mean - beta * (sqrt_hi - 1), mean - beta * (sqrt_lo - 1))
    need(interval(saved["exact_word_law_F_interval"]) == f_band, "original F endpoint identity")
    cert = saved["original_selected_rows"]["risk"]
    need([struct.pack(">d", x).hex() for x in cert["machine_continuation"]] == words, "same retained risk words")
    need(rational(cert["exact_mean"]) == mean and rational(cert["exact_variance"]) == variance, "same risk moments")
    need(interval(cert["sqrt_interval"]) == (sqrt_lo, sqrt_hi), "same saved sqrt")
    need(len(cert["density_intervals"]) == len(cert["probability_intervals"]) == 128, "all density rows")
    q_lo = q_hi = Q(0)
    for y, d_row, q_row in zip(ys, cert["density_intervals"], cert["probability_intervals"]):
        terms = (beta * (y - mean) / sqrt_lo, beta * (y - mean) / sqrt_hi)
        density = (1 - max(terms), 1 - min(terms))
        need(interval(d_row) == density and density[0] >= 0, "independent density endpoints")
        q_pair = tuple(p * x for x in density)
        need(interval(q_row) == q_pair, "nominal p times density")
        q_lo += q_pair[0]
        q_hi += q_pair[1]
    need(q_lo <= 1 <= q_hi and interval(cert["normalization"]["sum_q_enclosure"]) == (q_lo, q_hi),
         "full density normalization interval")
    need(sum((p * (y - mean) for y in ys), Q(0)) == 0, "exact density sum identity")
    need(rational(cert["box_uniform_density_lower"]) == 1 - 2 * beta > 0, "whole box monotonicity")
    specs = saved["frozen_followup_inverse_inputs"]
    need(len(specs) == len(data["inverse_attempts"]) == 3, "fixed inverse menu")
    need([rational(x["rhs"]) for x in specs] == [ieee(saved["machine_summary_rhs_word"]), *f_band], "three original RHS values")
    inverses = [check_inverse(row, spec, a, b) for row, spec in zip(data["inverse_attempts"], specs)]
    machine = inverses[0][0]
    lifted = (inverses[1][0][0], inverses[2][0][1])
    need(interval(data["machine_summary_rhs_real_inverse"]) == machine, "machine summary band")
    need(interval(data["exact_saved_word_law_real_inverse"]) == lifted, "word-law band")
    old = ieee(saved["old_machine_value_word"])
    need(rational(data["old_machine_value"]) == old, "original machine value")
    distances = {}
    for name, band in (("summary_rhs", machine), ("word_law", lifted)):
        lower, upper = band
        bound = (max(Q(0), lower - old, old - upper), max(abs(old - lower), abs(old - upper)))
        need(interval(data["old_machine_value_distance_to_" + name + "_real_inverse"]) == bound, "exact error interval " + name)
        need(data["old_machine_value_is_in_" + ("summary_rhs_interval" if name == "summary_rhs" else "word_law_interval")] ==
             (lower <= old <= upper), "unforced membership boolean")
        distances[name] = {"exact": [packed(x) for x in bound], "approximate": [format(float(x), ".18g") for x in bound]}
    for obj in (data, saved):
        for field in ("machine_internal_rhs_directly_observed", "unrounded_waveform_MSE_error_qualified",
                      "simultaneous_multimodal_joint_law"):
            need(obj[field] is False, "scope retained " + field)
    need(data["whole_DAG_evaluated"] is False and saved["cotangent_weights_used_as_nominal_p"] is False, "scope retained")
    return {"schema": "g002-root-independent-saved-review-v1", "status": "PASS",
            "original_report": {"bytes": len(raw), "sha256": REPORT_SHA},
            "checks": checks, "inverse_traces": 3, "complete_inverse_steps": sum(x[1] for x in inverses),
            "recorded_worker_H_calls": sum(x[2] for x in inverses),
            "new_H_evaluations": 0, "new_sqrt_or_isqrt": 0, "new_model_calls": 0,
            "exact_machine_error_intervals": distances,
            "basis": "Saved outward H evaluations use the independently reviewed strict_h v2 source; this review checks their trace propagation and exact moments without recomputing H.",
            "whole_DAG_or_new_joint_training": False}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    result = main(root)
    raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    with (root / "ROOT_SAVED_REVIEW.json").open("xb") as stream:
        stream.write(raw)
    print(raw.decode(), end="")
