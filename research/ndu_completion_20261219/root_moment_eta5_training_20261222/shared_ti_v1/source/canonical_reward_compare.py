"""Same-mu finite saved-context bounds; no model, exp, log or claim of physical pricing."""
import math
import time
from canonical_reward_math import PROFILE, need, ceil_div

GRID = 1 << 160
NAMES = ("moment", "negative_quality", "pixel", "normalized_linear_mac", "raw_linear_mac")
BINDING_KEYS = ("canonical_freeze_sha256", "input_archive_sha256", "public_sha256",
                "target_sha256", "label_sha256", "index", "identity")


def new_compare_work():
    return dict(schema="hepta.canonical-reward.compare-work.v1", started=False,
        completed=False, context_pairs_reserved=0, context_pairs_returned=0,
        vertices_reserved=0, vertices_returned=0, integer_expression_units_reserved=0,
        first_error=None, reward_moment_exp_calls=0, new_model_calls=0, log_calls=0)


def read_ratio(row, lower, upper):
    need(type(row) is dict, "comparison_exact_ratio")
    values = []
    for key in ("numerator_hex", "denominator_hex"):
        text = row[key]
        need(type(text) is str and 0 < len(text) <= 900, "comparison_ratio_text")
        value = int(text, 16)
        need(hex(value) == text and value.bit_length() <= 3584, "comparison_ratio_bits")
        values.append(value)
    n, d = values
    need(d > 0 and lower * d <= n <= upper * d, "comparison_metric_domain")
    return n, d


def moment(row):
    need(type(row) is dict and row["denominator_power"] == 160, "comparison_moment_grid")
    values = []
    for key in ("lo", "hi"):
        text = row[key]
        need(type(text) is str and 0 < len(text) <= 64, "comparison_moment_text")
        value = int(text)
        need(str(value) == text, "comparison_canonical_decimal")
        values.append(value)
    lo, hi = values
    need(0 < lo <= hi < (1 << 164), "comparison_positive_moment")
    return lo, hi


def projected_difference(before, after, bounds):
    a, b = read_ratio(before, *bounds), read_ratio(after, *bounds)
    numerator, denominator = a[1] * b[0] - a[0] * b[1], a[1] * b[1]
    need(max(numerator.bit_length(), denominator.bit_length()) <= 7169, "comparison_cross_bits")
    numerator <<= 160
    return numerator // denominator, ceil_div(numerator, denominator)


def ratio(n, d):
    need(type(n) is int and type(d) is int and d > 0, "comparison_ratio")
    return dict(numerator_hex=hex(n), denominator_hex=hex(d), reduction_required=False)


def gain_bounds(rlo, rhi):
    need(rlo[0] > 0 and rhi[0] > 0, "comparison_ratio_positive")
    return dict(lower=ratio(rhi[1] - rhi[0], 5 * rhi[1]),
                upper=ratio(rlo[1] - rlo[0], 5 * rlo[0]),
                log_calls=0, interpretation="gain lower/upper; not exact logarithm")


def compare_contexts(baseline, candidate, expected_ids, *, work, deadline):
    """Only the explicitly admitted context list is covered, never an unseen input."""
    rows, vertices = [], []
    try:
        need(type(work) is dict and work == new_compare_work(), "fresh_reward_compare_work")
        need(type(deadline) in (int, float) and math.isfinite(deadline)
             and time.monotonic() < deadline, "comparison_deadline")
        need(type(baseline) in (tuple, list) and type(candidate) in (tuple, list)
             and type(expected_ids) in (tuple, list), "comparison_lists")
        n = len(expected_ids)
        need(1 <= n <= 512 and len(baseline) == len(candidate) == n
             and all(type(v) is int and 0 <= v < (1 << 63) for v in expected_ids)
             and len(set(expected_ids)) == n, "comparison_predeclared_unique_ids")
        work.update(started=True, context_pairs_reserved=n, vertices_reserved=n,
                    integer_expression_units_reserved=12288 * n + 4096)
        sums_lo, sums_hi = [0] * 5, [0] * 5
        sums_m = [0] * 4
        for i, (old, new) in enumerate(zip(baseline, candidate)):
            need(time.monotonic() < deadline, "comparison_deadline")
            need(all(type(v) is dict and v["schema"] == "hepta.canonical-reward.context.v1"
                     and v["profile"] == PROFILE and v["identity"] == expected_ids[i]
                     and v["known_linear_path_budget_pass"] is True
                     and v["known_linear_expected_budget_pass"] is True for v in (old, new)),
                 "same_exact_reward_profile")
            need(old["index"] == new["index"] and old["label"] == new["label"]
                 and all(old["binding"][k] == new["binding"][k] for k in BINDING_KEYS),
                 "same_target_public_context")
            bo, bn = moment(old["reward_moment160"]), moment(new["reward_moment160"])
            differences = [(bn[0] - bo[1], bn[1] - bo[0])]
            for key, bounds in (("negative_quality", (-1, 0)), ("pixel", (0, 1)),
                                ("normalized_linear_mac", (0, 1)),
                                ("raw_linear_mac", (0, 18000))):
                differences.append(projected_difference(
                    old["expectations"][key], new["expectations"][key], bounds))
            for value in (old, new):
                raw = read_ratio(value["expectations"]["raw_linear_mac"], 0, 18000)
                normalized = read_ratio(value["expectations"]["normalized_linear_mac"], 0, 1)
                need(raw[0] * normalized[1] == 18000 * normalized[0] * raw[1],
                     "exact_raw_normalized_cost_join")
            for j, (lo, hi) in enumerate(differences):
                sums_lo[j] += lo
                sums_hi[j] += hi
            for j, value in enumerate((*bo, *bn)):
                sums_m[j] += value
            rows.append(dict(identity=expected_ids[i], differences=differences,
                             baseline_moment=bo, candidate_moment=bn))
            work["context_pairs_returned"] += 1
        denominator = 512 * n * GRID
        max_lo, max_hi, ratio_lo, ratio_hi = [None] * 5, [None] * 5, None, None
        for i, row in enumerate(rows):
            need(time.monotonic() < deadline, "comparison_deadline")
            lo = [511 * sums_lo[j] + n * row["differences"][j][0] for j in range(5)]
            hi = [511 * sums_hi[j] + n * row["differences"][j][1] for j in range(5)]
            for j in range(5):
                if max_lo[j] is None or lo[j] > max_lo[j][0]:
                    max_lo[j] = (lo[j], i)
                if max_hi[j] is None or hi[j] > max_hi[j][0]:
                    max_hi[j] = (hi[j], i)
            b0, b1 = [511 * sums_m[j] + n * row["baseline_moment"][j] for j in (0, 1)]
            a0, a1 = [511 * sums_m[j + 2] + n * row["candidate_moment"][j] for j in (0, 1)]
            rl, ru = (a0, b1), (a1, b0)
            if ratio_lo is None or rl[0] * ratio_lo[1] > ratio_lo[0] * rl[1]:
                ratio_lo = rl
            if ratio_hi is None or ru[0] * ratio_hi[1] > ratio_hi[0] * ru[1]:
                ratio_hi = ru
            vertices.append(dict(identity=row["identity"],
                lower_numerators_hex=[hex(v) for v in lo],
                upper_numerators_hex=[hex(v) for v in hi],
                same_mu_moment_ratio_lower=ratio(*rl), same_mu_moment_ratio_upper=ratio(*ru)))
            work["vertices_returned"] += 1
        supports = {}
        for j, name in enumerate(NAMES):
            lower, upper = max_lo[j][0], max_hi[j][0]
            supports[name] = dict(lower=ratio(lower, denominator), upper=ratio(upper, denominator),
                lower_vertex=expected_ids[max_lo[j][1]], upper_vertex=expected_ids[max_hi[j][1]],
                status="certified_nonpositive" if upper <= 0 else
                       "certified_positive" if lower > 0 else "unresolved")
        need(work["context_pairs_returned"] == work["vertices_returned"] == n, "complete_compare_work")
        result = dict(schema="hepta.canonical-reward.saved-context-comparison.v1", profile=PROFILE,
            context_ids=list(expected_ids), n=n, epsilon=dict(numerator=1, denominator=512),
            constraint_order=list(NAMES), vertex_denominator_hex=hex(denominator),
            vertices=vertices, supports=supports,
            all_local_four_hard_upper_bounds_nonpositive=all(
                max_hi[j][0] <= 0 for j in range(4)),
            uniform_moment_ratio_lower=ratio(sums_m[2], sums_m[1]),
            uniform_moment_ratio_upper=ratio(sums_m[3], sums_m[0]),
            uniform_CE_gain_bounds=gain_bounds((sums_m[2], sums_m[1]), (sums_m[3], sums_m[0])),
            worst_same_mu_CE_gain_bounds=gain_bounds(ratio_lo, ratio_hi),
            same_mu_ratio_max_lower=ratio(*ratio_lo), same_mu_ratio_max_upper=ratio(*ratio_hi),
            full_P1078_certificate=None, full_C512_identity_admission=None,
            physical_budget_pass=None, old_gate_transfer=None,
            scope="Only the predeclared saved context list, exact-formula/linear-MAC profile.")
        need(time.monotonic() < deadline, "comparison_deadline")
        work["completed"] = True
        return result
    except BaseException as error:
        if type(work) is dict and work.get("schema") == new_compare_work()["schema"]:
            work["completed"] = False
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
            work["partial_context_pairs"] = len(rows)
            work["partial_vertices"] = vertices
        raise
