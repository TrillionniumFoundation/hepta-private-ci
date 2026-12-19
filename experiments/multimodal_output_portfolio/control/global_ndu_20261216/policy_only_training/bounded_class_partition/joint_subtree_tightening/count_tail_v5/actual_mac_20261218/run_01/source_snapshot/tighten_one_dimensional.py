"""Tighten the immutable 1D component with four shared positive operators.

No CDF, actor, random draw, mesh refinement or original TTT LP is called.
Only the frozen ideal candidate is enclosed; shared85 optimality is not claimed.
A bounded caller authenticates every source and the external input-index SHA.
"""
from fractions import Fraction

from strict_intervals import scalar, from_bounds, exp, ln
from partition_rows import B, ETA, BINS, FIRST_BINS, clipped, total, positive_row, packed
from bounded_policy_partition_plan import grouped_terms
import tighten_ttt_pairs as prior

TTT_RESULT_BLOB = "79e7f4755ecbb1fc96ffa4206f35ffd9dacf3b50"
TTT_SOURCE_BLOB = "778abd4867393c4bffbf3934952fd71d4acfe523"
ORIGINAL_INDEX_BLOB = "49bdfda2b473405651dd2951e33d160d803e8ae8"
ORIGINAL_INDEX_SHA = "c83ca0674162f0ab7f046da79212e49cac67f05ba9e8530c2fe35a9b1aa49765"
CHANNELS = ("TEXT", "AUDIO", "IMAGE", "VIDEO")
WEIGHT_NAMES = ("zero", "plus_target", "plus_wrong")
GROUP_KEYS = ((0, 15), (0, 29), (1, 15), (1, 29))
LP_LIMIT = 608
need, bound, meet = prior.need, prior.bound, prior.meet


class Composition(prior.Composition):
    def __init__(self, deadline):
        super().__init__(deadline)
        self.fee_cache = {}

    def row(self, probabilities, values, mass):
        self.check()
        need(self.lp_calls < LP_LIMIT, "fixed 608-LP work cap")
        self.lp_calls += 1
        return positive_row(probabilities, values, mass)

    def coefficient(self, term, initial):
        argument = Fraction(term["fee_exponential_argument"])
        if argument not in self.fee_cache:
            self.fee_cache[argument] = exp(scalar(argument))
        value = self.fee_cache[argument]
        for factor in term["policy_factors"]:
            numerator = self.e3 if factor["numerator"] == "E" else scalar(factor["numerator"])
            denominator = factor["denominator"]
            if set(denominator) == {"integer"}:
                value = value * (numerator / denominator["integer"])
            elif set(denominator) == {"E_plus"}:
                value = value * (numerator / (self.e3 + denominator["E_plus"]))
            else:
                raise ValueError("frozen policy factor changed")
        for kernel in term["kernels"]:
            if (kernel["family"] == "weighted_count_marginal"
                    and kernel["input_gap"] == "initial"):
                value = value * bound(initial["weighted_marginals"][kernel["weight"]])
        need(value.lo >= 0, "nonnegative one-dimensional coefficient")
        return value

    def count_row(self, row):
        cache = {}
        for family, offset, argument, value in row["cdf"]:
            key = family, Fraction(offset)
            need(key not in cache, "duplicate original CDF cache entry")
            cache[key] = bound(value)
        gap, drift_time, variance = (bound(row[key]) for key in ("gap", "m", "q"))
        need(gap.lo > 0 and variance.lo > 0, "positive physical gap/variance")
        image = exp(2 * drift_time * (gap + 7 * B) / variance)
        f7 = clipped(cache[("D", -7 * B)] + image * (1 - cache[("C", 7 * B)]))
        mass = clipped(1 - f7)
        probabilities = [bound(x) for x in row["count_probabilities"]]
        need(len(probabilities) == 8, "original counts 0..7")
        return probabilities, mass

    def groups(self, record):
        terms, atoms = grouped_terms(record["target"]), record["count_flag_terms"]
        need(len(terms) == len(atoms) == 129, "original 129-term closure")
        groups = {key: {"coefficients": {name: scalar(0) for name in WEIGHT_NAMES},
                        "indices": [], "old_atoms": []} for key in GROUP_KEYS}
        ledger, pairs = [], {}
        for index, (term, atom) in enumerate(zip(terms, atoms)):
            flags = term["latest_count_groups_in_refinement_order"]
            need(atom["index"] == index and atom["actions"] == list(term["actions"])
                 and atom["termination"] == term["termination"]
                 and atom["count_flags"] == list(flags), "original factor/atom identity")
            if term["continuous_dimension"] != 1:
                continue
            kernels = term["kernels"]
            joints = [(i, k) for i, k in enumerate(kernels) if k["family"] == "joint_count_gap"]
            variables = [(i, k) for i, k in enumerate(kernels)
                         if k["family"] == "weighted_count_marginal" and k["input_gap"] != "initial"]
            need(len(joints) == len(variables) == 1, "one retained same-channel edge")
            joint_position, joint = joints[0]
            position, terminal = variables[0]
            need(joint["input_gap"] == "initial"
                 and joint["output_gap_segment"] == joint_position + 1
                 and joint["output_gap_lower"] == "1/1000000"
                 and terminal["input_gap"] == joint["output_gap_segment"]
                 and terminal["channel"] == joint["channel"] and joint_position < position,
                 "one-dimensional physical chain")
            role = terminal["weight"]
            expected_role = "plus_target" if joint["channel"] == CHANNELS[record["target"]] else "plus_wrong"
            need(role == (expected_role if flags[position] else "zero"), "terminal role/flag")
            rho = int(joint["count_group"] == "plus")
            need(joint["count_group"] in ("zero", "plus")
                 and rho == flags[joint_position], "prefix count flag")
            key = rho, joint["output_gap_upper"]
            need(key in groups, "only original G15/G29 operators")
            coefficient = self.coefficient(term, record["initial_row"])
            group = groups[key]
            group["coefficients"][role] = group["coefficients"][role] + coefficient
            group["indices"].append(index)
            group["old_atoms"].append(bound(atom["value"]))
            ledger.append({"index": index, "operator": list(key), "weight": role,
                           "coefficient": packed(coefficient)})
            pair_key = (tuple(term["actions"]), term["termination"], position,
                        tuple(flags[:position]) + tuple(flags[position + 1:]))
            bucket = pairs.setdefault(pair_key, {})
            need(flags[position] not in bucket, "duplicate terminal branch")
            bucket[flags[position]] = term
        need(len(ledger) == 64 and len(pairs) == 32, "64 atoms / 32 terminal pairs")
        for key, pair in pairs.items():
            need(set(pair) == {0, 1}, "both terminal branches must remain")
            zero, plus = pair[0], pair[1]
            position = key[2]
            need(zero["fee_exponential_argument"] == plus["fee_exponential_argument"]
                 and zero["kernels"][:position] == plus["kernels"][:position]
                 and zero["kernels"][position + 1:] == plus["kernels"][position + 1:],
                 "pair differs only in terminal count and its permitted policy factors")
        need(all(group["indices"] for group in groups.values()), "four nonempty operators")
        return groups, ledger

    def prompt(self, record, ttt_summary):
        rows = record["gap_rows"]
        need(len(rows) == len(BINS) == 9, "original nine input bins")
        count_rows = []
        for row, (left, right) in zip(rows, BINS):
            need(row["gap"] == packed(from_bounds(left, right)), "original full input-bin identity")
            count_rows.append(self.count_row(row))
        groups, ledger = self.groups(record)
        contributions, reports = [], []
        for (rho, upper), group in sorted(groups.items()):
            coefficients = group["coefficients"]
            weights = [coefficients["zero"]] + [
                coefficients["plus_target"] * self.weights["plus_target"][n]
                + coefficients["plus_wrong"] * self.weights["plus_wrong"][n]
                for n in range(7)]
            count = len(FIRST_BINS) if upper == 15 else len(BINS)
            children, child_reports = [], []
            for i, row in enumerate(rows[:count]):
                probabilities, mass = count_rows[i]
                joint = self.row(probabilities, weights, mass)
                separate = total(coefficients[name] * bound(row["weighted_marginals"][name])
                                 for name in WEIGHT_NAMES)
                child = meet(joint, separate)
                children.append(child)
                child_reports.append({"input_bin": i, "retained_count_mass": packed(mass),
                                      "old_separate": packed(separate),
                                      "joint_count": packed(joint), "intersection": packed(child)})
            key = str((rho, upper))
            initial = record["initial_row"]
            probabilities = [bound(x) for x in initial["bin_probabilities"][key]]
            mass = bound(initial["retained_group_mass"][key])
            need(len(probabilities) == count, "original outer-bin identity")
            joint = self.row(probabilities, children, mass)
            historical = total(group["old_atoms"])
            value = meet(joint, historical)
            contributions.append(value)
            reports.append({"operator": [rho, upper], "atom_indices": group["indices"],
                            "coefficients": {name: packed(v) for name, v in coefficients.items()},
                            "count_weights": [packed(v) for v in weights],
                            "children": child_reports, "outer_mass": packed(mass),
                            "joint_outer": packed(joint), "original_atom_sum": packed(historical),
                            "intersection": packed(value)})
        components = record["components_by_dimension"]
        proposed = total(contributions)
        one = meet(proposed, bound(components["1"]))
        need(ttt_summary["old_TTT"] == components["2"]
             and ttt_summary["old_retained"] == record["retained_partition"],
             "TTT summary binds the same original prompt quantities")
        ttt = bound(ttt_summary["new_TTT"])
        need(ttt.lo >= bound(components["2"]).lo and ttt.hi <= bound(components["2"]).hi,
             "published TTT is nested in its original quantity")
        retained = meet(bound(components["0"]) + one + ttt,
                        bound(record["retained_partition"]), bound(ttt_summary["new_retained"]))
        return retained, {
            "prompt": record["prompt"], "target": record["target"],
            "coefficient_ledger": ledger, "shared_operators": reports,
            "old_one_dimensional": components["1"], "proposed_one_dimensional": packed(proposed),
            "new_one_dimensional": packed(one),
            "reused_TTT": ttt_summary["new_TTT"],
            "original_retained": record["retained_partition"],
            "previous_TTT_retained": ttt_summary["new_retained"], "new_retained": packed(retained),
            "zero_dimension_unchanged": True, "TTT_LP_rerun": False,
            "LP_calls": 38, "new_CDF_calls": 0,
        }


def authenticate(result_raw, prompt_raws, ttt_raw, index_raw, index_sha256):
    need(type(index_sha256) is str and len(index_sha256) == 64
         and prior.identity(index_raw)["sha256"] == index_sha256, "trusted input-index SHA")
    index = prior.decode(index_raw, prior.REPORT_LIMIT)
    need(index["schema"] == "hepta.coarse-one-dimensional-tightening.inputs.v1"
         and index["original_inventory_git_blob"] == "80955dc549b63dbb2815e045ecf37361a82a7ee6"
         and index["original_transport_git_blob"] == "fad3a81029b35e79b93d54991fefce78bcce9804"
         and index["original_17_input_index_git_blob"] == ORIGINAL_INDEX_BLOB
         and index["previous_TTT_source_git_blob"] == TTT_SOURCE_BLOB,
         "fixed original and previous-tightening provenance")
    names = ["prompt_%02d.json" % i for i in range(16)]
    need(set(index["files"]) == set(names + ["result.json", "ttt_result.json"]),
         "exact 18-input closure")
    need(type(prompt_raws) is tuple and len(prompt_raws) == 16, "complete immutable16")
    originals = dict(zip(names, prompt_raws))
    originals.update({"result.json": result_raw, "ttt_result.json": ttt_raw})
    for name, raw in originals.items():
        need(type(raw) is bytes and prior.identity(raw) == index["files"][name],
             "immutable input bytes changed: " + name)
    need(prior.identity(result_raw)["git_blob"] == prior.ORIGINAL_RESULT_BLOB
         and prior.identity(ttt_raw)["git_blob"] == TTT_RESULT_BLOB, "fixed original result bytes")
    result, ttt = (prior.decode(raw, prior.REPORT_LIMIT) for raw in (result_raw, ttt_raw))
    need(result["schema"] == "hepta.bounded_teacher.fixed_coarse_partition.v1"
         and result["arithmetic_complete"] is True and result["verdict"] == "inconclusive"
         and result["source_pins_declared_not_self_authenticated"] == prior.ORIGINAL_PINS
         and result["grid"] == "original_heldout16_only" and result["eta"] == str(ETA)
         and result["barrier"] == str(B) and result["mesh_refinements"] == 0
         and result["RNG_calls"] == result["actor_calls"] == 0
         and result["finite_lambda_log_ratio_upper"] == str(prior.ALPHA)
         and result["domain_partition_upper_added_once"] == str(prior.TAIL),
         "original mathematical profile")
    need(ttt["schema"] == "hepta.bounded_teacher.ttt_pair_tightening.v1"
         and ttt["arithmetic_complete"] is True and ttt["accepted"] is False
         and ttt["candidate_changed"] is False and ttt["original_training_trial_modified"] is False
         and ttt["input_index_sha256"] == ORIGINAL_INDEX_SHA
         and ttt["original_result_identity"] == index["files"]["result.json"]
         and ttt["original_source_priors"] == prior.ORIGINAL_PINS
         and ttt["work"]["completed_prompts"] == 16 and ttt["work"]["LP_calls"] == 464
         and ttt["work"]["new_CDF_calls"] == ttt["work"]["mesh_refinements"] == 0
         and ttt["grid"] == result["grid"] and ttt["eta"] == result["eta"]
         and ttt["finite_lambda_log_ratio_upper"] == str(prior.ALPHA)
         and ttt["domain_partition_upper_added_once"] == str(prior.TAIL)
         and ttt["normalization"] == result["normalization"],
         "completed same-target TTT provenance")
    need(len(result["prompt_summaries"]) == len(ttt["prompt_summaries"]) == 16,
         "both historical complete summaries")
    return index, result, ttt, names


def tighten_original(result_raw, prompt_raws, ttt_raw, index_raw, index_sha256, emit_prompt, deadline):
    """One fixed 18-input composition; no candidate search or new physical queries."""
    need(callable(emit_prompt), "bounded create-only artifact callback")
    index, result, ttt, names = authenticate(
        result_raw, prompt_raws, ttt_raw, index_raw, index_sha256)
    work = Composition(deadline)
    partitions, summaries = [], []
    for i, raw in enumerate(prompt_raws):
        work.check()
        record = prior.decode(raw, prior.PROMPT_LIMIT)
        expected = [prior.COORDINATES[i // 4], prior.COORDINATES[i % 4]]
        target = 2 * int(i // 4 >= 2) + int(i % 4 >= 2)
        original, previous = result["prompt_summaries"][i], ttt["prompt_summaries"][i]
        need(record["prompt"] == original["prompt"] == previous["prompt"] == expected
             and record["target"] == original["target"] == previous["target"] == target
             and original["index"] == previous["index"] == i and original["record_bytes"] == len(raw)
             and original["retained_partition"] == record["retained_partition"],
             "fixed prompt order, target and historical-summary identities")
        before = work.lp_calls
        retained, report = work.prompt(record, previous)
        need(work.lp_calls - before == 38, "fixed per-prompt38 LP closure")
        report["original_identity"] = index["files"][names[i]]
        report["previous_TTT_result_identity"] = index["files"]["ttt_result.json"]
        report["index"] = i
        emit_prompt(i, prior.encoded(report))
        work.check()
        partitions.append(retained)
        summaries.append({"index": i, "prompt": expected, "target": target,
                          "old_one_dimensional": report["old_one_dimensional"],
                          "new_one_dimensional": report["new_one_dimensional"],
                          "reused_TTT": report["reused_TTT"],
                          "previous_TTT_retained": previous["new_retained"],
                          "new_retained": packed(retained)})
    need(work.lp_calls == LP_LIMIT, "complete16/608 LP closure")
    retained = meet(total(partitions) / 16, bound(result["retained_mixture"]),
                    bound(ttt["retained_mixture"]))
    full = meet(from_bounds(Fraction(retained.lo), Fraction(retained.hi) + prior.TAIL),
                bound(result["full_pi_infinity_mixture"]), bound(ttt["full_pi_infinity_mixture"]))
    finite = meet(from_bounds((1 - prior.ALPHA) * Fraction(retained.lo),
                             (Fraction(retained.hi) + prior.TAIL) / (1 - prior.ALPHA)),
                  bound(result["finite_lambda_500_mixture"]), bound(ttt["finite_lambda_500_mixture"]))
    verdict = ("strict_ideal_gain" if finite.hi < 1 else
               "strict_ideal_loss_for_this_candidate" if finite.lo > 1 else "inconclusive")
    previous_finite = bound(ttt["finite_lambda_500_mixture"])
    improved = finite.lo > previous_finite.lo or finite.hi < previous_finite.hi
    ce_gain = -ln(finite) / scalar(ETA) if finite.lo > 0 else None
    answer = {
        "schema": "hepta.bounded_teacher.one_dimensional_tightening.v1",
        "arithmetic_complete": True, "verdict": verdict, "accepted": False,
        "original_training_trial_modified": False, "statistical_acceptance": False,
        "candidate_changed": False, "ideal_real_constants_only": True,
        "F64_sampler_error_verified": False, "input_index_sha256": index_sha256,
        "original_result_identity": index["files"]["result.json"],
        "previous_TTT_result_identity": index["files"]["ttt_result.json"],
        "original_source_priors": prior.ORIGINAL_PINS, "TTT_source_prior": TTT_SOURCE_BLOB,
        "source_identity_requires_external_runner": True,
        "grid": "original_heldout16_only", "eta": str(ETA),
        "original_retained_mixture": result["retained_mixture"],
        "previous_TTT_retained_mixture": ttt["retained_mixture"],
        "retained_mixture": packed(retained), "full_pi_infinity_mixture": packed(full),
        "previous_TTT_finite_lambda_500_mixture": ttt["finite_lambda_500_mixture"],
        "finite_lambda_500_mixture": packed(finite),
        "finite_lambda_500_CE_gain": packed(ce_gain) if ce_gain is not None else None,
        "domain_partition_upper_added_once": str(prior.TAIL),
        "finite_lambda_log_ratio_upper": str(prior.ALPHA),
        "strict_width_reduction": improved, "no_improvement": not improved,
        "prompt_summaries": summaries,
        "work": {"completed_prompts": 16, "LP_calls": work.lp_calls,
                 "one_dimensional_atoms": 1024, "terminal_pairs": 512,
                 "shared_operators": 64, "new_CDF_calls": 0,
                 "new_physical_rows": 0, "mesh_refinements": 0,
                 "actor_calls": 0, "RNG_calls": 0, "previous_TTT_LP_rerun": False,
                 "exp_re_evaluated": True},
        "normalization": result["normalization"],
        "limitations": ["Fixed candidate only; not the full85 Bellman relaxation",
                        "Original0D and previously enclosed TTT reused",
                        "All intersections refer to the same original retained target",
                        "No CDF/mesh/actor/RNG; directed exp/ln and rational LP are evaluated",
                        "One original global tail and one finite-lambda transfer",
                        "No training, natural-quality or statistical acceptance claim"],
    }
    prior.encoded(answer)
    work.check()
    return answer
