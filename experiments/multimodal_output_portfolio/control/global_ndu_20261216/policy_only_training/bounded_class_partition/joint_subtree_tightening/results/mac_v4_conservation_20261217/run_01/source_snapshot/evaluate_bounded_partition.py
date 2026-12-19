"""Fixed heldout16, one coarse outward partition enclosure; no hidden search.

Call evaluate_fixed_profile(emit_prompt, deadline) only from an independently
pinned, bounded runner. emit_prompt(index, bytes) persists each already bounded
complete prompt record. This module does not authenticate its own source pins.
There is no actor import, random input, simulation, optimizer, or mesh refinement.
"""
from fractions import Fraction
from itertools import product
import json

from strict_intervals import scalar, from_bounds, exp, ln
from bounded_policy_partition_plan import grouped_terms, terminal_skeletons
from partition_rows import (
    B, EPS, ETA, MESH, BINS, FIRST_BINS, Work, KernelRow, payoff_weights,
    positive_row, total, tanh, sigmoid, packed, MAX_CDF_CALLS, MAX_ROWS,
)

DECLARED_SOURCE_PINS = {
    "primitive": "44ce191bc6aa9abd3ad7816218f32cae67a0b1bc",
    "symbolic_plan": "97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d",
    "rows": "c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8",
    "construction": "3736c521fb499dacdf4317bab1a2a0044112aadb",
    "candidate": "e0c7e6ba4d206f49d80087a2fd2826401fa26883",
}
COORDINATES = (Fraction(-7, 8), Fraction(-3, 8), Fraction(3, 8), Fraction(7, 8))
PROMPTS = tuple(product(COORDINATES, repeat=2))
ALPHA = Fraction(9, 1 << 55)
DOMAIN_PROBABILITY_UPPER = Fraction(39582436178061, 10995116277760000000000)
DOMAIN_PARTITION_UPPER = 3 * DOMAIN_PROBABILITY_UPPER
PROMPT_BYTES_LIMIT = 512 * 1024
RESULT_BYTES_LIMIT = 128 * 1024
EVALUATOR_PAYLOAD_LIMIT = 9 * 1024**2
WHOLE_TASK_OUTPUT_LIMIT = 16 * 1024**2
MAX_GROUPED_TERMS = 2064


def compact_json(value, limit):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    if len(raw) > limit:
        raise ArithmeticError("fixed output record budget exceeded")
    return raw


def probability(factor, e3):
    numerator = e3 if factor["numerator"] == "E" else scalar(factor["numerator"])
    denominator = factor["denominator"]
    if set(denominator) == {"integer"}:
        return numerator / denominator["integer"]
    if set(denominator) == {"E_plus"}:
        return numerator / (e3 + denominator["E_plus"])
    raise ArithmeticError("unrecognized fixed symbolic probability")


class PromptEnclosure:
    def __init__(self, prompt, work, weights, e3):
        self.prompt, self.work, self.e3 = prompt, work, e3
        self.target = (2 if prompt[0] > 0 else 0) + (1 if prompt[1] > 0 else 0)
        encoded = tuple(tanh(scalar(x)) for x in prompt)
        initial_gap = ln(1 + exp(-scalar(Fraction(7, 10))))
        self.initial = KernelRow(initial_gap, encoded, weights, work, full=True)
        self.rows = [KernelRow(from_bounds(left, right), encoded, weights, work,
                               full=right <= 15) for left, right in BINS]
        self.encoded, self.initial_gap = encoded, initial_gap
        self.i_cache, self.inner_cache, self.j_cache, self.fee_cache = {}, {}, {}, {}

    def integral_one(self, rho, weight, upper):
        key = rho, weight, upper
        if key not in self.i_cache:
            self.work.check()
            count = len(FIRST_BINS) if upper == 15 else len(BINS) if upper == 29 else 0
            if not count:
                raise ArithmeticError("unexpected retained endpoint")
            values = [row.marginals[weight] for row in self.rows[:count]]
            self.i_cache[key] = positive_row(
                self.initial.group_bins(rho, upper), values,
                self.initial.group_mass(rho, upper))
        return self.i_cache[key]

    def integral_two(self, first_rho, second_rho, weight):
        key = first_rho, second_rho, weight
        if key not in self.j_cache:
            self.work.check()
            inside = second_rho, weight
            if inside not in self.inner_cache:
                values = [row.marginals[weight] for row in self.rows]
                self.inner_cache[inside] = [
                    positive_row(row.group_bins(second_rho, 29), values,
                                 row.group_mass(second_rho, 29))
                    for row in self.rows[:len(FIRST_BINS)]]
            self.j_cache[key] = positive_row(
                self.initial.group_bins(first_rho, 15), self.inner_cache[inside],
                self.initial.group_mass(first_rho, 15))
        return self.j_cache[key]

    def term(self, term):
        self.work.check()
        argument = Fraction(term["fee_exponential_argument"])
        if argument not in self.fee_cache:
            self.fee_cache[argument] = exp(scalar(argument))
        coefficient = self.fee_cache[argument]
        for factor in term["policy_factors"]:
            coefficient = coefficient * probability(factor, self.e3)
        joints, variable_marginals = [], []
        for kernel in term["kernels"]:
            if kernel["family"] == "joint_count_gap":
                joints.append(kernel)
            elif kernel["family"] == "weighted_count_marginal":
                if kernel["input_gap"] == "initial":
                    coefficient = coefficient * self.initial.marginals[kernel["weight"]]
                else:
                    variable_marginals.append(kernel)
            else:
                raise ArithmeticError("unrecognized kernel factor")
        dimension = term["continuous_dimension"]
        if dimension == 0:
            if joints or variable_marginals:
                raise ArithmeticError("zero-dimensional factor graph changed")
            integral = scalar(1)
        elif dimension == 1:
            if len(joints) != 1 or len(variable_marginals) != 1:
                raise ArithmeticError("one-dimensional factor graph changed")
            first, last = joints[0], variable_marginals[0]
            if (first["input_gap"] != "initial"
                    or last["input_gap"] != first["output_gap_segment"]
                    or last["channel"] != first["channel"]):
                raise ArithmeticError("one-dimensional same-channel chain changed")
            integral = self.integral_one(
                int(first["count_group"] == "plus"), last["weight"],
                first["output_gap_upper"])
        elif dimension == 2:
            if len(joints) != 2 or len(variable_marginals) != 1:
                raise ArithmeticError("two-dimensional factor graph changed")
            first, second, last = joints[0], joints[1], variable_marginals[0]
            if (tuple(term["actions"]) != ("TEXT", "TEXT", "TEXT")
                    or first["input_gap"] != "initial"
                    or second["input_gap"] != first["output_gap_segment"]
                    or last["input_gap"] != second["output_gap_segment"]
                    or first["output_gap_upper"] != 15
                    or second["output_gap_upper"] != 29):
                raise ArithmeticError("TTT factor graph changed")
            integral = self.integral_two(
                int(first["count_group"] == "plus"),
                int(second["count_group"] == "plus"), last["weight"])
        else:
            raise ArithmeticError("continuous dimension escaped frozen tree")
        return coefficient * integral

    def evaluate(self):
        groups = {0: [], 1: [], 2: []}
        atoms = []
        for index, term in enumerate(grouped_terms(self.target)):
            value = self.term(term)
            if value.lo < 0:
                raise ArithmeticError("negative positive-factor contribution")
            groups[term["continuous_dimension"]].append(value)
            atoms.append({"index": index, "actions": term["actions"],
                          "termination": term["termination"],
                          "count_flags": term["latest_count_groups_in_refinement_order"],
                          "value": packed(value)})
        if len(atoms) != 129:
            raise ArithmeticError("fixed grouped term count changed")
        components = {dimension: total(values) for dimension, values in groups.items()}
        partition = total(components.values())
        full = from_bounds(Fraction(partition.lo),
                           Fraction(partition.hi) + DOMAIN_PARTITION_UPPER)
        finite = from_bounds((1 - ALPHA) * Fraction(partition.lo),
                             (Fraction(partition.hi) + DOMAIN_PARTITION_UPPER) / (1 - ALPHA))
        record = {
            "prompt": [str(x) for x in self.prompt], "target": self.target,
            "encoded": [packed(x) for x in self.encoded],
            "initial_gap": packed(self.initial_gap),
            "retained_partition": packed(partition),
            "pi_infinity_full_enclosure": packed(full),
            "finite_lambda_500_enclosure": packed(finite),
            "tail_scope": "uniform 3*delta_dom; per-prompt display only, mixture adds it ONCE",
            "components_by_dimension": {str(k): packed(v) for k, v in components.items()},
            "count_flag_terms": atoms,
            "shared_one_dimensional": {str(k): packed(v) for k, v in sorted(self.i_cache.items())},
            "shared_inner_TTT": {str(k): [packed(x) for x in v]
                                 for k, v in sorted(self.inner_cache.items())},
            "shared_TTT": {str(k): packed(v) for k, v in sorted(self.j_cache.items())},
            "initial_row": self.initial.audit(),
            "gap_rows": [row.audit() for row in self.rows],
            "per_prompt_gain_verdict_claimed": False,
        }
        return partition, record


def evaluate_fixed_profile(emit_prompt, deadline):
    """Compute once and emit only complete prompt records; return final data.

    The bounded caller owns create-only files, source identity, total task
    accounting, final publication and failure/timeout receipts. A failed call
    never returns an arithmetic-complete result; previously emitted prompt
    records are a declared partial prefix, not a completed mixture.
    """
    if not callable(emit_prompt):
        raise TypeError("bounded create-only artifact callback required")
    work = Work(deadline)
    work.check()
    skeletons = terminal_skeletons()
    if len(PROMPTS) != 16 or len(skeletons) != 28:
        raise ArithmeticError("fixed grid/tree changed")
    weights, e3 = payoff_weights(), exp(scalar(3))
    base = sigmoid(scalar(-2))
    static_quality = 1 - ((1 - base) * (1 - base) + 3 * base * base) / 4
    static_return = static_quality - scalar(Fraction(1, 25))
    partitions, summaries = [], []
    payload_bytes = terms = 0
    for index, prompt in enumerate(PROMPTS):
        work.check()
        prior_calls, prior_rows = work.cdf_calls, work.rows
        partition, record = PromptEnclosure(prompt, work, weights, e3).evaluate()
        if work.cdf_calls - prior_calls != 763 or work.rows - prior_rows != 10:
            raise ArithmeticError("fixed per-prompt work closure changed")
        record["cdf_interval_calls"] = 763
        record["physical_rows"] = 10
        raw = compact_json(record, PROMPT_BYTES_LIMIT)
        if payload_bytes + len(raw) + RESULT_BYTES_LIMIT > EVALUATOR_PAYLOAD_LIMIT:
            raise ArithmeticError("fixed evaluator payload budget exceeded")
        emit_prompt(index, raw)
        payload_bytes += len(raw)
        work.check()
        partitions.append(partition)
        terms += len(record["count_flag_terms"])
        summaries.append({"index": index, "prompt": record["prompt"], "target": record["target"],
                          "retained_partition": packed(partition), "record_bytes": len(raw)})
    if work.cdf_calls != MAX_CDF_CALLS or work.rows != MAX_ROWS or terms != MAX_GROUPED_TERMS:
        raise ArithmeticError("complete fixed work closure failed")
    retained = total(partitions) / 16
    full = from_bounds(Fraction(retained.lo), Fraction(retained.hi) + DOMAIN_PARTITION_UPPER)
    finite = from_bounds((1 - ALPHA) * Fraction(retained.lo),
                         (Fraction(retained.hi) + DOMAIN_PARTITION_UPPER) / (1 - ALPHA))
    verdict = ("strict_ideal_gain" if finite.hi < 1 else
               "strict_ideal_loss_for_this_candidate" if finite.lo > 1 else "inconclusive")
    ce_gain = (-ln(finite) / scalar(ETA)) if finite.lo > 0 else None
    result = {
        "schema": "hepta.bounded_teacher.fixed_coarse_partition.v1",
        "arithmetic_complete": True, "verdict": verdict,
        "ideal_real_constants_only": True, "F64_sampler_error_verified": False,
        "original_training_trial_modified": False, "statistical_acceptance": False,
        "candidate_changed": False, "RNG_calls": 0, "actor_calls": 0,
        "mesh_refinements": 0, "grid": "original_heldout16_only",
        "source_pins_declared_not_self_authenticated": DECLARED_SOURCE_PINS,
        "eta": str(ETA), "barrier": str(B), "mesh": [str(x) for x in MESH],
        "static_return_common_to_all_prompts": packed(static_return),
        "normalization": "all static heads equal sigmoid(-2), same .04 fees; one common Rstatic",
        "retained_mixture": packed(retained), "full_pi_infinity_mixture": packed(full),
        "finite_lambda_500_mixture": packed(finite),
        "finite_lambda_500_CE_gain": packed(ce_gain) if ce_gain is not None else None,
        "domain_probability_upper": str(DOMAIN_PROBABILITY_UPPER),
        "domain_partition_upper_added_once": str(DOMAIN_PARTITION_UPPER),
        "finite_lambda_log_ratio_upper": str(ALPHA),
        "prompt_summaries": summaries,
        "work": {"CDF_interval_calls": work.cdf_calls, "physical_rows": work.rows,
                 "grouped_terms": terms, "Taylor_summed_terms": work.summed_terms,
                 "CDF_endpoint_summary": work.cdf_endpoint_branches,
                 "first_omitted_updates_not_in_summed_terms": True},
        "output_contract": {"prompt_record_max_bytes": PROMPT_BYTES_LIMIT,
                            "result_max_bytes": RESULT_BYTES_LIMIT,
                            "evaluator_payload_max_bytes": EVALUATOR_PAYLOAD_LIMIT,
                            "whole_task_output_max_bytes": WHOLE_TASK_OUTPUT_LIMIT,
                            "already_emitted_prompt_bytes": payload_bytes},
    }
    compact_json(result, RESULT_BYTES_LIMIT)
    work.check()
    return result
