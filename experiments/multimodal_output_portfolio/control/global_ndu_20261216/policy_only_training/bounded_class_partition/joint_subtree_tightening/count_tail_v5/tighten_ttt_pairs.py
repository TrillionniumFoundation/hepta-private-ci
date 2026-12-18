"""Tighten only the last-count TTT pairs of one immutable coarse result.

No CDF, quadrature, mesh refinement, actor, sampler or RNG is called.
A bounded caller authenticates this source closure and the external input-index
SHA, and retains each emitted original-derived record. No original file changes.
"""
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
import time

from strict_intervals import Interval, scalar, from_bounds, exp, ln
from partition_rows import B, ETA, BINS, FIRST_BINS, clipped, positive_row, total, payoff_weights, packed
from bounded_policy_partition_plan import grouped_terms

ORIGINAL_RESULT_BLOB = "593ab9a193a92cf5ab392d3dba66e5f9f3592d18"
ORIGINAL_PINS = {
    "primitive": "44ce191bc6aa9abd3ad7816218f32cae67a0b1bc",
    "symbolic_plan": "97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d",
    "rows": "c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8",
    "construction": "3736c521fb499dacdf4317bab1a2a0044112aadb",
    "candidate": "e0c7e6ba4d206f49d80087a2fd2826401fa26883",
}
COORDINATES = ("-7/8", "-3/8", "3/8", "7/8")
ALPHA = Fraction(9, 1 << 55)
TAIL = Fraction(118747308534183, 10995116277760000000000)
PROMPT_LIMIT = 512 * 1024
REPORT_LIMIT = 64 * 1024


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def invalid_number(value):
    raise ValueError("unexpected noninteger JSON number: " + value)


def decode(raw, limit):
    need(type(raw) is bytes and len(raw) <= limit, "bounded immutable raw bytes required")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=invalid_number,
                      parse_constant=invalid_number)


def bound(value):
    need(type(value) is list and len(value) == 2
         and all(type(x) is str and len(x) <= 512 for x in value), "saved interval format")
    return Interval(Decimal(value[0]), Decimal(value[1]))


def meet(*values):
    lower, upper = max(v.lo for v in values), min(v.hi for v in values)
    need(lower <= upper, "empty intersection of purported bounds for the same quantity")
    return Interval(lower, upper)


def encoded(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False) + "\n").encode("ascii")
    need(len(raw) <= REPORT_LIMIT, "bounded tightening record")
    return raw


class Composition:
    def __init__(self, deadline):
        need(type(deadline) is float and math.isfinite(deadline), "local finite deadline")
        self.deadline, self.lp_calls = deadline, 0
        self.check()
        self.weights, self.e3 = payoff_weights(), exp(scalar(3))

    def check(self):
        if time.monotonic() > self.deadline:
            raise TimeoutError("tightening deadline")

    def row(self, probabilities, values, mass):
        self.check()
        need(self.lp_calls < 464, "fixed 16-prompt LP work cap")
        self.lp_calls += 1
        return positive_row(probabilities, values, mass)

    def last_count(self, row, role):
        cache = {}
        for family, offset, argument, value in row["cdf"]:
            key = family, Fraction(offset)
            need(key not in cache, "duplicate original CDF cache entry")
            cache[key] = bound(value)
        gap, drift_time, variance = (bound(row[key]) for key in ("gap", "m", "q"))
        image7 = exp(2 * drift_time * (gap + 7 * B) / variance)
        f7 = clipped(cache[("D", -7 * B)] + image7 * (1 - cache[("C", 7 * B)]))
        mass = clipped(1 - f7)
        probabilities = [bound(x) for x in row["count_probabilities"]]
        need(len(probabilities) == 8, "original count range 0..7")
        joint = self.row(probabilities, [scalar(1)] + self.weights[role], mass)
        old = bound(row["weighted_marginals"]["zero"]) + bound(row["weighted_marginals"][role])
        result = meet(joint, old)
        if role == "plus_target":
            need(result.hi <= 1, "joint target terminal weight must not exceed one")
        return result, {"gap": row["gap"], "retained_count_mass": packed(mass),
                        "old_separate_sum": packed(old), "joint_row": packed(joint),
                        "intersection": packed(result)}

    def coefficient(self, term):
        answer = exp(scalar(Fraction(term["fee_exponential_argument"])))
        for factor in term["policy_factors"]:
            numerator = self.e3 if factor["numerator"] == "E" else scalar(factor["numerator"])
            denominator = factor["denominator"]
            if set(denominator) == {"integer"}:
                answer = answer * (numerator / denominator["integer"])
            elif set(denominator) == {"E_plus"}:
                answer = answer * (numerator / (self.e3 + denominator["E_plus"]))
            else:
                raise ValueError("frozen policy factor changed")
        return answer


    def prompt(self, record):
        role = "plus_target" if record["target"] == 0 else "plus_wrong"
        rows = record["gap_rows"]
        need(len(rows) == len(BINS) == 9, "original nine input-gap bins")
        last, last_records = [], []
        for row, (left, right) in zip(rows, BINS):
            need(row["gap"] == packed(from_bounds(left, right)), "input-gap bin identity")
            value, detail = self.last_count(row, role)
            last.append(value)
            last_records.append(detail)
        inner, inner_records = {}, []
        for second in (0, 1):
            values = []
            key = str((second, 29))
            for index, row in enumerate(rows[:len(FIRST_BINS)]):
                probabilities = [bound(x) for x in row["bin_probabilities"][key]]
                mass = bound(row["retained_group_mass"][key])
                need(len(probabilities) == 9, "second transition output-bin identity")
                new = self.row(probabilities, last, mass)
                old = (bound(record["shared_inner_TTT"][str((second, "zero"))][index])
                       + bound(record["shared_inner_TTT"][str((second, role))][index]))
                value = meet(new, old)
                values.append(value)
                inner_records.append({"second_flag": second, "input_bin": index,
                                      "old_separate_sum": packed(old),
                                      "joint_composition": packed(new),
                                      "intersection": packed(value)})
            inner[second] = values
        terms = grouped_terms(record["target"])
        atoms = record["count_flag_terms"]
        need(len(terms) == len(atoms) == 129, "original grouped-term count")
        pair_terms = {}
        for index, (term, atom) in enumerate(zip(terms, atoms)):
            flags = term["latest_count_groups_in_refinement_order"]
            need(atom["index"] == index and atom["actions"] == list(term["actions"])
                 and atom["termination"] == term["termination"]
                 and atom["count_flags"] == list(flags), "original term ordering or identity")
            if term["continuous_dimension"] != 2:
                continue
            kernels = term["kernels"]
            need(term["actions"] == ("TEXT", "TEXT", "TEXT")
                 and term["termination"] == "budget_forced"
                 and term["fee_exponential_argument"] == "63/1000"
                 and len(kernels) == 3 and len(term["policy_factors"]) == 3,
                 "forced TTT fee or policy-call contract")
            first, second, terminal = kernels
            need(first == {"family": "joint_count_gap",
                           "count_group": "plus" if flags[0] else "zero",
                           "input_gap": "initial", "output_gap_segment": 1,
                           "output_gap_lower": "1/1000000", "output_gap_upper": 15,
                           "channel": "TEXT"}
                 and second == {"family": "joint_count_gap",
                                "count_group": "plus" if flags[1] else "zero",
                                "input_gap": 1, "output_gap_segment": 2,
                                "output_gap_lower": "1/1000000", "output_gap_upper": 29,
                                "channel": "TEXT"}
                 and terminal == {"family": "weighted_count_marginal",
                                  "weight": role if flags[2] else "zero",
                                  "input_gap": 2, "channel": "TEXT"},
                 "retained TTT kernel or last-payoff identity")
            bucket = pair_terms.setdefault(flags[:2], {})
            need(flags[2] not in bucket, "duplicate TTT terminal flag")
            bucket[flags[2]] = term
        need(set(pair_terms) == {(0, 0), (0, 1), (1, 0), (1, 1)}, "four TTT pairs")
        contributions, outer_records = [], []
        initial = record["initial_row"]
        for (first, second), pair in sorted(pair_terms.items()):
            need(set(pair) == {0, 1}, "both terminal count branches required")
            zero, plus = pair[0], pair[1]
            need(zero["policy_factors"] == plus["policy_factors"]
                 and zero["fee_exponential_argument"] == plus["fee_exponential_argument"]
                 and zero["kernels"][:2] == plus["kernels"][:2],
                 "pair coefficient and two prefix kernels must be exactly identical")
            key = str((first, 15))
            probabilities = [bound(x) for x in initial["bin_probabilities"][key]]
            mass = bound(initial["retained_group_mass"][key])
            need(len(probabilities) == 8, "first transition output-bin identity")
            new = self.row(probabilities, inner[second], mass)
            old = (bound(record["shared_TTT"][str((first, second, "zero"))])
                   + bound(record["shared_TTT"][str((first, second, role))]))
            value = meet(new, old)
            coefficient = self.coefficient(zero)
            contributions.append(coefficient * value)
            outer_records.append({"first_flag": first, "second_flag": second,
                                  "coefficient": packed(coefficient),
                                  "old_separate_sum": packed(old),
                                  "joint_composition": packed(new),
                                  "intersection": packed(value)})
        old_components = record["components_by_dimension"]
        proposed = total(contributions)
        component = meet(proposed, bound(old_components["2"]))
        retained = meet(bound(old_components["0"]) + bound(old_components["1"]) + component,
                        bound(record["retained_partition"]))
        return retained, {
            "prompt": record["prompt"], "target": record["target"],
            "last_count_rows": last_records, "second_operator": inner_records,
            "first_operator": outer_records,
            "old_TTT": old_components["2"], "proposed_TTT": packed(proposed),
            "new_TTT": packed(component), "old_retained": record["retained_partition"],
            "new_retained": packed(retained), "zero_and_one_dimensions_unchanged": True,
            "new_CDF_calls": 0, "LP_calls": 29,
        }


def tighten_original(result_raw, prompt_raws, index_raw, index_sha256, emit_prompt, deadline):
    """Apply one frozen transformation to all 16 authenticated original records.

    index_sha256 must come from the caller's trusted manifest, not from an
    untrusted input file. Partial emitted prompts never constitute a mixture.
    """
    need(callable(emit_prompt), "bounded create-only artifact callback required")
    need(type(index_sha256) is str and len(index_sha256) == 64
         and hashlib.sha256(index_raw).hexdigest() == index_sha256, "external input-index SHA")
    index = decode(index_raw, REPORT_LIMIT)
    need(index["schema"] == "hepta.coarse-ttt-tightening.inputs.v1"
         and index["original_inventory_git_blob"] == "80955dc549b63dbb2815e045ecf37361a82a7ee6"
         and index["original_transport_git_blob"] == "fad3a81029b35e79b93d54991fefce78bcce9804",
         "fixed original provenance")
    names = ["prompt_%02d.json" % i for i in range(16)]
    need(set(index["files"]) == set(names + ["result.json"]), "exact 17-input closure")
    need(type(prompt_raws) is tuple and len(prompt_raws) == 16, "immutable complete 16 inputs")
    originals = dict(zip(names, prompt_raws))
    originals["result.json"] = result_raw
    for name, raw in originals.items():
        need(type(raw) is bytes and identity(raw) == index["files"][name],
             "original bytes changed: " + name)
    need(identity(result_raw)["git_blob"] == ORIGINAL_RESULT_BLOB, "fixed original result")
    result = decode(result_raw, REPORT_LIMIT)
    need(result["schema"] == "hepta.bounded_teacher.fixed_coarse_partition.v1"
         and result["arithmetic_complete"] is True and result["verdict"] == "inconclusive"
         and result["source_pins_declared_not_self_authenticated"] == ORIGINAL_PINS
         and result["grid"] == "original_heldout16_only" and result["eta"] == str(ETA)
         and result["barrier"] == str(B) and result["mesh_refinements"] == 0
         and result["RNG_calls"] == result["actor_calls"] == 0
         and result["finite_lambda_log_ratio_upper"] == str(ALPHA)
         and result["domain_partition_upper_added_once"] == str(TAIL),
         "original mathematical profile or completed-result contract")
    work = Composition(deadline)
    partitions, summaries = [], []
    need(len(result["prompt_summaries"]) == 16, "original complete summaries")
    for i, raw in enumerate(prompt_raws):
        work.check()
        record = decode(raw, PROMPT_LIMIT)
        expected = [COORDINATES[i // 4], COORDINATES[i % 4]]
        target = 2 * int(i // 4 >= 2) + int(i % 4 >= 2)
        prior = result["prompt_summaries"][i]
        need(record["prompt"] == prior["prompt"] == expected
             and record["target"] == prior["target"] == target and prior["index"] == i
             and prior["record_bytes"] == len(raw)
             and record["retained_partition"] == prior["retained_partition"],
             "original declared prompt order, target or summary binding")
        before = work.lp_calls
        retained, report = work.prompt(record)
        need(work.lp_calls - before == 29, "fixed per-prompt LP closure")
        report["original_identity"] = index["files"][names[i]]
        report["index"] = i
        emit_prompt(i, encoded(report))
        work.check()
        partitions.append(retained)
        summaries.append({"index": i, "prompt": expected, "target": target,
                          "old_retained": record["retained_partition"],
                          "new_retained": packed(retained),
                          "old_TTT": report["old_TTT"], "new_TTT": report["new_TTT"]})
    need(work.lp_calls == 464, "complete fixed LP closure")
    retained = meet(total(partitions) / 16, bound(result["retained_mixture"]))
    full = meet(from_bounds(Fraction(retained.lo), Fraction(retained.hi) + TAIL),
                bound(result["full_pi_infinity_mixture"]))
    finite = meet(from_bounds((1 - ALPHA) * Fraction(retained.lo),
                             (Fraction(retained.hi) + TAIL) / (1 - ALPHA)),
                  bound(result["finite_lambda_500_mixture"]))
    verdict = ("strict_ideal_gain" if finite.hi < 1 else
               "strict_ideal_loss_for_this_candidate" if finite.lo > 1 else "inconclusive")
    ce_gain = -ln(finite) / scalar(ETA) if finite.lo > 0 else None
    answer = {
        "schema": "hepta.bounded_teacher.ttt_pair_tightening.v1",
        "arithmetic_complete": True, "verdict": verdict, "accepted": False,
        "original_training_trial_modified": False, "statistical_acceptance": False,
        "candidate_changed": False, "ideal_real_constants_only": True,
        "F64_sampler_error_verified": False, "input_index_sha256": index_sha256,
        "original_result_identity": index["files"]["result.json"],
        "original_source_priors": ORIGINAL_PINS,
        "source_identity_requires_external_runner": True,
        "grid": "original_heldout16_only", "eta": str(ETA),
        "original_retained_mixture": result["retained_mixture"],
        "retained_mixture": packed(retained), "full_pi_infinity_mixture": packed(full),
        "original_finite_lambda_500_mixture": result["finite_lambda_500_mixture"],
        "finite_lambda_500_mixture": packed(finite),
        "finite_lambda_500_CE_gain": packed(ce_gain) if ce_gain is not None else None,
        "domain_partition_upper_added_once": str(TAIL),
        "finite_lambda_log_ratio_upper": str(ALPHA),
        "strict_width_reduction": (finite.lo > bound(result["finite_lambda_500_mixture"]).lo
                                   or finite.hi < bound(result["finite_lambda_500_mixture"]).hi),
        "prompt_summaries": summaries,
        "work": {"completed_prompts": 16, "LP_calls": work.lp_calls,
                 "new_CDF_calls": 0, "mesh_refinements": 0, "actor_calls": 0, "RNG_calls": 0,
                 "exp_re_evaluated": True, "last_count_pairs": 64},
        "normalization": result["normalization"],
        "limitations": ["Only fixed candidate, not full 85-parameter Bellman relaxation",
                        "Intersections cover the same original retained estimand",
                        "No new CDF or mesh; elementary exp/ln and rational LP are evaluated",
                        "Original tail is added once, no extra last-count correction",
                        "No natural quality, training or statistical acceptance claim"],
    }
    encoded(answer)
    work.check()
    return answer
