"""Independent saved-prefix analysis; never imports or executes native code."""
from collections import Counter
from fractions import Fraction
import hashlib
import random
F, H, U64, MAX_TAU = 1 << 37, 1 << 27, (1 << 64) - 1, 86_400_000_000

def need(value, message):
    if not value:
        raise ValueError(message)

def ratio(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}

def weighted_value_and_log_response(drives, intervals, tau):
    """Accumulate each input's closed-product suffix weight, from right to left."""
    suffix, log_suffix = Fraction(1), Fraction(0)
    value, response = Fraction(0), Fraction(0)
    for index in range(len(drives) - 1, -1, -1):
        if index == 0:
            weight, log_weight = suffix, log_suffix
        else:
            a = Fraction(tau, tau + intervals[index - 1])
            weight, log_weight = (1 - a) * suffix, log_suffix - a
        value += drives[index] * weight
        response += drives[index] * weight * log_weight
        if index:
            suffix *= a
            log_suffix += 1 - a
    return value, response

def check_history(rows, drives, intervals, tau, candidate):
    need(len(rows) == len(drives) == len(intervals) + 1, "complete history shape")
    need(1 + sum(intervals) <= U64 and all(x > 0 for x in intervals), "absolute clock range")
    previous_state = previous_response = 0
    bound = credit = Fraction(0)
    events = []
    for index, row in enumerate(rows):
        need(row["status"] == 192, "history rejected")
        expected = {"previous": int(index > 0), "tau": tau, "candidate": candidate,
                    "dt": intervals[index - 1] if index else 0,
                    "old_state": previous_state, "old_response": previous_response,
                    "drive": drives[index], "prediction": 0}
        need(all(row[key] == value for key, value in expected.items()), "history input prefix")
        actual = row["next_state"], row["next_response"]
        y, g = weighted_value_and_log_response(drives[:index + 1], intervals[:index], tau)
        yu, _ = weighted_value_and_log_response(drives[:index + 1], intervals[:index], candidate)
        reference_r = g if tau == candidate else candidate * (yu - y) / (candidate - tau)
        if index:
            a = Fraction(tau, tau + intervals[index - 1])
            b = Fraction(candidate, candidate + intervals[index - 1])
            credit = b * credit + b * (1 - a) * bound + (b + 1) / F
            bound = a * bound + Fraction(1, F)
        need(abs(Fraction(actual[0], F) - y) <= bound, "saved state versus full product")
        need(abs(Fraction(actual[1], F) - reference_r) <= credit,
             "saved response versus independent full products")
        need(bound <= Fraction(tau + 1, F) and credit <= Fraction(3 * candidate + 1, F),
             "uniform exact radius")
        hint = Fraction(row["numerator"], row["denominator"])
        need(hint == Fraction((candidate - tau) * actual[1], F * candidate), "finite ratio")
        events.append({"state": actual[0], "response": actual[1], "q": row["activation"],
                       "bound": bound, "credit": credit, "hint": hint,
                       "request_sha256": row["request_sha256"]})
        previous_state, previous_response = actual
    return events

def compare(base, direct, tau, candidate, counters):
    maximum, proportion = Fraction(0), Fraction(0)
    final = None
    for index, (old, new) in enumerate(zip(base, direct, strict=True)):
        estimate = old["hint"]
        radius = (old["bound"] + new["bound"] + 2
                  + Fraction(abs(candidate - tau), candidate) * old["credit"]) if index else Fraction(0)
        change = new["q"] - old["q"]
        discrepancy = abs(change - estimate)
        need(discrepancy <= radius, "integer output outside finite-edit interval")
        need(abs(Fraction(new["state"] - old["state"], F) - estimate)
             <= (radius - 2 if index else 0), "Q61 output outside finite-edit interval")
        need(radius <= 2 + Fraction(5 * MAX_TAU - 1, F), "global finite-edit bound")
        counters["prefix_comparisons"] += 1
        counters["q24_changed" if change else "q24_unchanged"] += 1
        if estimate > radius:
            need(change > 0, "resolved positive sign")
            counters["resolved_positive_change"] += 1
        elif estimate < -radius:
            need(change < 0, "resolved negative sign")
            counters["resolved_negative_change"] += 1
        else:
            counters["direction_unresolved"] += 1
        if estimate and not change:
            counters["nonzero_hint_but_quantized_plateau"] += 1
        maximum = max(maximum, radius)
        if radius:
            proportion = max(proportion, discrepancy / radius)
        final = {"actual_q24_change": change, "hint_q24_words": ratio(estimate),
                 "radius_q24_words": ratio(radius),
                 "base_final_request_sha256": old["request_sha256"],
                 "direct_final_request_sha256": new["request_sha256"]}
    return {"max_radius_q24_words": ratio(maximum),
            "max_discrepancy_to_radius": ratio(proportion), "final": final}

def verify_taylor(data, cases, taus, parent_rows, original):
    """Recalculate the published interval formulas from saved same-tau outputs."""
    prefixes = {}
    for number, name in enumerate(cases):
        for ti, tau in enumerate(taus):
            digest = hashlib.sha256(b"hepta.research.logtau.saved-prefix.v1\0")
            offset = 3994 + (number * 4 + ti) * 24
            values = []
            for row in parent_rows[offset:offset + 24]:
                digest.update(row["request"])
                digest.update(row["output"][:152])
                values.append(digest.hexdigest())
            prefixes[name, tau] = values
    counts, summaries = Counter(), []
    steps = [1, 2, 7, 65537, 4294967313]
    for name, drives in cases.items():
        for tau in taus:
            for candidate in taus:
                if tau == candidate:
                    continue
                lower, upper = sorted((tau, candidate))
                delta = candidate - tau
                first_derivative = second_derivative = Fraction(0)
                smallest = largest = drives[0]
                max_ratio = max_radius = Fraction(0)
                for index, drive in enumerate(drives):
                    base, other = data[name, tau, tau][index], data[name, candidate, candidate][index]
                    if index:
                        h = steps[(index - 1) % 5]
                        contraction = Fraction(upper, upper + h)
                        slope = Fraction(h, (lower + h) ** 2)
                        curvature = Fraction(2 * h, (lower + h) ** 3)
                        spread = max(abs(smallest - drive), abs(largest - drive))
                        first_derivative, second_derivative = (
                            contraction * first_derivative + slope * spread,
                            contraction * second_derivative + 2 * slope * first_derivative + curvature * spread)
                    smallest, largest = min(smallest, drive), max(largest, drive)
                    estimate = Fraction(delta * base["response"], F * tau)
                    response_radius = Fraction(abs(delta), tau) * base["credit"]
                    radius = (base["bound"] + other["bound"] + 2 + response_radius
                              + Fraction(delta * delta, 2) * second_derivative) if index else Fraction(0)
                    change = other["q"] - base["q"]
                    distance = abs(change - estimate)
                    need(distance <= radius, "original Taylor interval")
                    need(abs(Fraction(other["state"] - base["state"], F) - estimate)
                         <= (radius - 2 if index else 0), "original Taylor Q61 interval")
                    counts["bounded_prefix_comparisons"] += 1
                    counts["q24_changed" if change else "q24_unchanged"] += 1
                    if estimate > radius:
                        need(change > 0, "original Taylor positive sign")
                        counts["resolved_positive_change"] += 1
                    elif estimate < -radius:
                        need(change < 0, "original Taylor negative sign")
                        counts["resolved_negative_change"] += 1
                    else:
                        counts["direction_unresolved"] += 1
                    if estimate and not change:
                        counts["nonzero_hint_but_quantized_plateau"] += 1
                    if radius:
                        max_ratio = max(max_ratio, distance / radius)
                    max_radius = max(max_radius, radius)
                    final = {"prefix": index + 1, "original_prefix_sha256": prefixes[name, tau][index],
                             "candidate_prefix_sha256": prefixes[name, candidate][index],
                             "hint_q24_words": ratio(estimate), "actual_q24_change": change,
                             "radius_q24_words": ratio(radius), "response_error_contribution": ratio(response_radius),
                             "tau_second_derivative_bound": ratio(second_derivative)}
                summaries.append({"history": name, "tau": tau, "candidate_tau": candidate, "events": 24,
                                  "max_discrepancy_to_bound_ratio": ratio(max_ratio),
                                  "max_radius_q24_words": ratio(max_radius), "final": final})
    need(summaries == original["comparisons"] and dict(counts) == original["checks"],
         "all frozen Taylor records and counters")
    need(counts["resolved_positive_change"] + counts["resolved_negative_change"] == 4,
         "original four resolved directions")
    return {"stored_summaries_recomputed": len(summaries), "counts": dict(counts),
            "same_2016_output_changes_as_v5": True,
            "original_report_sha256": "412dff82a5d26d11335d908fba08d2304eeec1caf67524c4ebed40ab9a05ba61"}


def verify_histories(rows, parent_rows, original_panel, old_taylor):
    cases = {"zero": [0] * 24, "constant_positive": [H] * 24,
             "alternating": [H if i % 2 == 0 else -H for i in range(24)],
             "impulse": [H if i == 4 else 0 for i in range(24)],
             "staircase": [-H + (2 * H * i) // 23 for i in range(24)],
             "sub_q24": [0, 1, 0, -1] * 6,
             "irregular": [((i * 104729 + 13) ** 3 % (2 * H + 1)) - H for i in range(24)]}
    taus = [1, 7, 65537, MAX_TAU]
    steps = [1, 2, 7, 65537, 4294967313]
    intervals = [steps[i % 5] for i in range(23)]
    at, equal_tau, prefixes, data = 1748, 0, 0, {}
    for number, (name, drives) in enumerate(cases.items()):
        for tau_number, tau in enumerate(taus):
            for candidate in taus:
                run = rows[at:at + 24]
                data[name, tau, candidate] = check_history(run, drives, intervals, tau, candidate)
                if tau == candidate:
                    offset = 3994 + (number * 4 + tau_number) * 24
                    for new, old in zip(run, parent_rows[offset:offset + 24], strict=True):
                        need(old["status"] == 152 and len(old["request"]) == 80, "old history status")
                        need(new["request"][8:80] == old["request"][8:], "same-tau request identity")
                        need(new["output"][88:160] == old["output"][80:152], "v4 numeric reply")
                        equal_tau += 1
                at += 24
                prefixes += 24
    frozen_counts, frozen = Counter(), []
    for name in cases:
        for tau in taus:
            for candidate in taus:
                if candidate != tau:
                    summary = compare(data[name, tau, candidate], data[name, candidate, candidate],
                                      tau, candidate, frozen_counts)
                    frozen.append({"history": name, "tau": tau, "candidate": candidate, **summary})
    need(at == 4436 and equal_tau == 672, "frozen history layout")
    need(frozen == original_panel["frozen_comparisons"], "all 84 stored frozen summaries")
    need(dict(frozen_counts) == original_panel["frozen_counts"], "frozen counters")
    rng = random.Random(0xD0535)
    choices = [(1, MAX_TAU), (MAX_TAU, 1), (7, 65537), (65537, 7),
               (123, 1003), (1003, 123), (MAX_TAU - 1, MAX_TAU), (MAX_TAU, MAX_TAU - 1)]
    h_choices = [1, 2, 17, 65537, 4294967313, U64 // 64]
    fresh_counts, fresh = Counter(), []
    for number in range(16):
        drives = [rng.randint(-H, H) for _ in range(32)]
        intervals = [rng.choice(h_choices) for _ in range(31)]
        tau, candidate = choices[number % len(choices)]
        base = check_history(rows[at:at + 32], drives, intervals, tau, candidate)
        direct = check_history(rows[at + 32:at + 64], drives, intervals, candidate, candidate)
        at += 64
        prefixes += 64
        summary = compare(base, direct, tau, candidate, fresh_counts)
        fresh.append({"history": number, "tau": tau, "candidate": candidate,
                      "drives": drives, "intervals": intervals, **summary})
    need(at == 5460 and prefixes == 3712, "entire saved successful history extent")
    need(fresh == original_panel["fresh_synthetic_comparisons"], "all 16 fresh saved summaries")
    need(dict(fresh_counts) == original_panel["fresh_synthetic_counts"], "fresh counters")
    need(original_panel["fresh_synthetic_seed"] == "0xD0535", "fresh seed")
    taylor = verify_taylor(data, cases, taus, parent_rows, old_taylor)
    return {"complete_prefixes_checked": prefixes, "same_tau_v4_replies_equal": equal_tau,
            "frozen_tau_pair_histories": 112, "fresh_tau_pair_histories": 32,
            "frozen_summaries_equal": len(frozen), "fresh_summaries_equal": len(fresh),
            "frozen_counts": dict(frozen_counts), "fresh_counts": dict(fresh_counts),
            "old_taylor_independently_recomputed": taylor,
            "rational_global_radius": ratio(2 + Fraction(5 * MAX_TAU - 1, F)),
            "reference": "closed-product suffix weights; residual admission on saved native outputs",
            "new_native_calls": 0, "new_independent_task_samples": 0}

