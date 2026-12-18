"""Joint 1D/TTT enclosure from immutable coarse data; no new CDF or trajectory."""
from fractions import Fraction
from joint_prompt_codec import pack as encode_prompt

from strict_intervals import scalar, from_bounds, exp, ln
from partition_rows import ETA, BINS, total, packed
from bounded_policy_partition_plan import grouped_terms
import tighten_ttt_pairs as prior
import tighten_one_dimensional as one
from joint_subtree_rows import (
    CachedRow, ExactWords, STEP_TAIL, GAP_TAIL, leaf, branch, tree_bounds, digest,
)

ONE_RESULT_BLOB = "c167844c050677db3869d9619444c66ca0f4b477"
ONE_SOURCE_BLOB = "bc7f19c30515e258c3d303e44c212796d2f3d3d5"
ONE_INDEX_BLOB = "85d80f3f21d736a8d1481ac8fb8f31b9c30e9510"
LP_LIMIT = 448
JOINT_V4_RESULT_BLOB = "aaadc264ff29db3c7cdcaa5dd7656433e76dde7c"
JOINT_V4_SOURCE_BLOB = "d353649039662459b09c1b76c643ef5d926926de"
JOINT_V4_INDEX_BLOB = "e4bc4bff71080471953ccda467009932ab7c0b1d"
need, bound, meet = prior.need, prior.bound, prior.meet


class Composition(one.Composition):
    def __init__(self, deadline):
        super().__init__(deadline)
        self.tree_leaves = self.tree_nodes = 0
        self.image_exp_calls = self.additional_image_exp = self.count_tail_rows = self.count_tail_intervals = 0
        need(9 * STEP_TAIL == prior.TAIL, "original rational domain-tail identity")

    def row(self, *args):
        raise ValueError("old independent flat-row path is not this joint composition")

    def tree(self, node):
        self.check()
        need(self.lp_calls < LP_LIMIT, "fixed448 tree-optimization cap")
        self.lp_calls += 1
        value, report = tree_bounds(node, self.exact_words)
        self.tree_leaves += report["leaves"]
        self.tree_nodes += report["nodes"]
        return value, report

    def weights_for(self, group):
        a = group["coefficients"]
        return [a["zero"]] + [
            a["plus_target"] * self.weights["plus_target"][n]
            + a["plus_wrong"] * self.weights["plus_wrong"][n] for n in range(7)]

    def old_count(self, group, row):
        return total(group["coefficients"][name] * bound(row["weighted_marginals"][name])
                     for name in one.WEIGHT_NAMES)

    def ttt_factors(self, record):
        target, terms = record["target"], grouped_terms(record["target"])
        first = {"numerator": "E" if target == 0 else 1, "denominator": {"E_plus": 4}}
        second = [first, {"numerator": 1, "denominator": {"E_plus": 4}}]
        third = [({"numerator": 1, "denominator": {"integer": 4}} if target == 3 else
                  {"numerator": "E" if target == 0 else 1, "denominator": {"E_plus": 3}}),
                 {"numerator": 1, "denominator": {"E_plus": 3}}]
        found = set()
        for term in terms:
            if term["continuous_dimension"] != 2:
                continue
            flags = term["latest_count_groups_in_refinement_order"]
            need(flags not in found and term["actions"] == ("TEXT",) * 3
                 and term["termination"] == "budget_forced"
                 and term["fee_exponential_argument"] == "63/1000"
                 and term["policy_factors"] == [first, second[flags[0]], third[flags[1]]],
                 "unchanged TTT legal actions, overwrite and paid fees")
            kernels = term["kernels"]
            need(len(kernels) == 3 and kernels[0]["output_gap_upper"] == 15
                 and kernels[1]["output_gap_upper"] == 29
                 and kernels[0]["input_gap"] == "initial" and kernels[1]["input_gap"] == 1
                 and kernels[2]["input_gap"] == 2, "original retained TTT chain")
            found.add(flags)
        need(found == {(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)},
             "all eight TTT atoms")
        p1 = (self.e3 if target == 0 else scalar(1)) / (self.e3 + 4)
        b = (p1, 1 / (self.e3 + 4))
        d = ((scalar(Fraction(1, 4)) if target == 3 else
              (self.e3 if target == 0 else scalar(1)) / (self.e3 + 3)),
             1 / (self.e3 + 3))
        a = exp(scalar(Fraction(63, 1000))) * p1
        return (a * b[0], a * b[1]), d

    def prompt(self, record, previous, ttt_summary, joint_v4_summary):
        self.exact_words = ExactWords()
        role = "plus_target" if record["target"] == 0 else "plus_wrong"
        originals = record["gap_rows"]
        need(len(originals) == 9, "same nine original input bins")
        rows = []
        for i, (row, (left, right)) in enumerate(zip(originals, BINS)):
            need(row["gap"] == packed(from_bounds(left, right)), "original input-bin identity")
            rows.append(CachedRow(row, full=i < 8, count_tails=True))
        initial = CachedRow(record["initial_row"], full=False)
        self.image_exp_calls += sum(len(row.images) for row in rows + [initial])
        self.additional_image_exp += sum(row.additional_image_exp for row in rows + [initial])
        self.count_tail_rows += sum(bool(row.count_tails) for row in rows)
        self.count_tail_intervals += sum(len(row.count_tails) for row in rows)
        need(initial.gap.hi < Fraction(101, 250), "initial conditional-tail domain")
        groups, ledger = self.groups(record)
        weights = {key: self.weights_for(group) for key, group in groups.items()}
        k, d = self.ttt_factors(record)
        terminal, terminal_reports = [], []
        for i, row in enumerate(rows):
            value, audit = self.tree(row.count_tree([scalar(1)] + self.weights[role]))
            old = bound(originals[i]["weighted_marginals"]["zero"]) + bound(
                originals[i]["weighted_marginals"][role])
            value = meet(value, old)
            if role == "plus_target":
                value = meet(value, from_bounds(0, 1))
            terminal.append(value)
            terminal_reports.append({"input_bin": i, "tree": audit,
                                     "old_separate": packed(old), "intersection": packed(value)})
        children, inner_reports = {}, []
        for rho in (0, 1):
            values = []
            for i, row in enumerate(rows):
                if i < 8:
                    constants = [x + y for x, y in zip(weights[rho, 15], weights[rho, 29])]
                    value, audit = self.tree(row.continued_tree(
                        constants, [k[rho] * d[0], k[rho] * d[1]], terminal))
                    old_inside = total(d[s] * (
                        bound(record["shared_inner_TTT"][str((s, "zero"))][i])
                        + bound(record["shared_inner_TTT"][str((s, role))][i])) for s in (0, 1))
                    old = (self.old_count(groups[rho, 15], originals[i])
                           + self.old_count(groups[rho, 29], originals[i])
                           + k[rho] * old_inside)
                else:
                    value, audit = self.tree(row.count_tree(weights[rho, 29]))
                    old = self.old_count(groups[rho, 29], originals[i])
                value = meet(value, old)
                values.append(value)
                inner_reports.append({"first_flag": rho, "input_bin": i, "tree": audit,
                                      "old_separate": packed(old), "intersection": packed(value)})
            children[rho] = values
        initial_record = record["initial_row"]
        flag_nodes = []
        for rho in (0, 1):
            small = initial_record["bin_probabilities"][str((rho, 15))]
            large = initial_record["bin_probabilities"][str((rho, 29))]
            need(len(small) == 8 and len(large) == 9 and large[:8] == small,
                 "identical original nested output bins")
            leaves = [leaf("flag%d_bin%d" % (rho, j), bound(p), value)
                      for j, (p, value) in enumerate(zip(large, children[rho]))]
            prefix = branch("flag%d_prefix15" % rho,
                bound(initial_record["retained_group_mass"][str((rho, 15))]), leaves[:8])
            flag_nodes.append(branch("flag%d_all29" % rho,
                bound(initial_record["retained_group_mass"][str((rho, 29))]), (prefix, leaves[8])))
        mass = meet(from_bounds(1 - STEP_TAIL, 1), from_bounds(0, Fraction(initial.mass.hi)))
        proposed, outer = self.tree(branch("all_flags", mass, flag_nodes))
        components = record["components_by_dimension"]
        need(previous["old_one_dimensional"] == components["1"]
             and previous["reused_TTT"] == ttt_summary["new_TTT"]
             and ttt_summary["old_TTT"] == components["2"]
             and ttt_summary["old_retained"] == record["retained_partition"],
             "historical component identities")
        old_joint = bound(previous["new_one_dimensional"]) + bound(previous["reused_TTT"])
        joint = meet(proposed, old_joint, bound(components["1"]) + bound(components["2"]),
                     bound(joint_v4_summary["new_joint"]))
        retained = meet(bound(components["0"]) + joint, bound(previous["new_retained"]),
                        bound(ttt_summary["new_retained"]), bound(record["retained_partition"]),
                        bound(joint_v4_summary["new_retained"]))
        return retained, {
            "prompt": record["prompt"], "target": record["target"],
            "exact_words": self.exact_words.words, "exact_word_bytes": self.exact_words.bytes,
            "exact_encoding": "independent finite-decimal anchors; derived masses and objectives reconstructed exactly",
            "coefficient_ledger_sha256": digest(ledger),
            "coefficient_groups": [{"operator": list(key), "atom_indices": group["indices"],
                "coefficients": {name: packed(v) for name, v in group["coefficients"].items()}}
                for key, group in sorted(groups.items())],
            "TTT_first_two_coefficients": [packed(x) for x in k],
            "TTT_third_action_probabilities": [packed(x) for x in d],
            "cached_rows": [row.audit() for row in rows] + [initial.audit()],
            "terminal_rows": terminal_reports, "joint_children": inner_reports,
            "outer_tree": outer, "outer_retained_mass": packed(mass),
            "old_one_dimensional": previous["new_one_dimensional"],
            "old_TTT": previous["reused_TTT"], "previous_joint": packed(old_joint),
            "proposed_joint": packed(proposed), "new_joint": packed(joint),
            "zero_dimension_unchanged": components["0"],
            "previous_retained": previous["new_retained"], "new_retained": packed(retained),
            "joint_v4_previous_joint": joint_v4_summary["new_joint"],
            "joint_v4_previous_retained": joint_v4_summary["new_retained"],
            "conditional_step_tail": str(STEP_TAIL), "conditional_gap_tail": str(GAP_TAIL),
            "LP_calls": 28, "new_CDF_calls": 0, "new_mesh": False,
        }


def authenticate(result_raw, prompt_raws, ttt_raw, one_raw, joint_v4_raw, index_raw, index_sha256):
    need(type(index_sha256) is str and len(index_sha256) == 64
         and prior.identity(index_raw)["sha256"] == index_sha256, "trusted input-index SHA")
    index = prior.decode(index_raw, prior.REPORT_LIMIT)
    need(index["schema"] == "hepta.coarse-joint-subtree-count-tails.inputs.v1"
         and index["original_inventory_git_blob"] == "80955dc549b63dbb2815e045ecf37361a82a7ee6"
         and index["original_transport_git_blob"] == "fad3a81029b35e79b93d54991fefce78bcce9804"
         and index["original_17_input_index_git_blob"] == one.ORIGINAL_INDEX_BLOB
         and index["original_18_input_index_git_blob"] == ONE_INDEX_BLOB
         and index["previous_TTT_source_git_blob"] == one.TTT_SOURCE_BLOB
         and index["previous_one_dimensional_source_git_blob"] == ONE_SOURCE_BLOB
         and index["original_19_input_index_git_blob"] == JOINT_V4_INDEX_BLOB
         and index["previous_joint_v4_source_git_blob"] == JOINT_V4_SOURCE_BLOB, "fixed provenance")
    names = ["prompt_%02d.json" % i for i in range(16)]
    need(type(prompt_raws) is tuple and len(prompt_raws) == 16, "immutable complete16 prompts")
    raw = dict(zip(names, prompt_raws))
    raw.update({"result.json": result_raw, "ttt_result.json": ttt_raw,
                "one_dimensional_result.json": one_raw, "joint_v4_result.json": joint_v4_raw})
    need(set(index["files"]) == set(raw), "exact20 mathematical inputs")
    for name, data in raw.items():
        need(type(data) is bytes and prior.identity(data) == index["files"][name],
             "original input bytes changed: " + name)
    need(index["files"]["result.json"]["git_blob"] == prior.ORIGINAL_RESULT_BLOB
         and index["files"]["ttt_result.json"]["git_blob"] == one.TTT_RESULT_BLOB
         and index["files"]["one_dimensional_result.json"]["git_blob"] == ONE_RESULT_BLOB
         and index["files"]["joint_v4_result.json"]["git_blob"] == JOINT_V4_RESULT_BLOB,
         "four immutable actual result identities")
    results = [prior.decode(data, prior.REPORT_LIMIT) for data in (result_raw, ttt_raw, one_raw, joint_v4_raw)]
    expected = ("fixed_coarse_partition", "ttt_pair_tightening", "one_dimensional_tightening",
                "joint_subtree_tightening")
    for value, schema in zip(results, expected):
        need(value["schema"] == "hepta.bounded_teacher." + schema + ".v1"
             and value["arithmetic_complete"] is True and value["grid"] == "original_heldout16_only"
             and value["eta"] == str(ETA) and len(value["prompt_summaries"]) == 16
             and value["finite_lambda_log_ratio_upper"] == str(prior.ALPHA)
             and value["domain_partition_upper_added_once"] == str(prior.TAIL), "same completed target")
    original, ttt, previous, joint_v4 = results
    need(original["source_pins_declared_not_self_authenticated"] == prior.ORIGINAL_PINS
         and ttt["original_source_priors"] == previous["original_source_priors"] == prior.ORIGINAL_PINS
         and ttt["original_result_identity"] == previous["original_result_identity"] == index["files"]["result.json"]
         and previous["previous_TTT_result_identity"] == index["files"]["ttt_result.json"]
         and previous["TTT_source_prior"] == one.TTT_SOURCE_BLOB
         and previous["work"]["LP_calls"] == 608 and ttt["work"]["LP_calls"] == 464
         and previous["work"]["new_CDF_calls"] == ttt["work"]["new_CDF_calls"] == 0
         and previous["accepted"] is ttt["accepted"] is False
         and previous["normalization"] == ttt["normalization"] == original["normalization"],
         "historical source, work and normalization")
    need(joint_v4["original_source_priors"] == prior.ORIGINAL_PINS
         and joint_v4["one_dimensional_source_prior"] == ONE_SOURCE_BLOB
         and joint_v4["historical_result_identities"] == {name: index["files"][name] for name in
              ("result.json", "ttt_result.json", "one_dimensional_result.json")}
         and joint_v4["work"]["LP_calls"] == 448 and joint_v4["work"]["tree_nodes"] == 27216
         and joint_v4["work"]["new_CDF_calls"] == 0 and joint_v4["accepted"] is False
         and joint_v4["normalization"] == original["normalization"], "completed immutable joint v4")
    return index, results, names


def tighten_original(result_raw, prompt_raws, ttt_raw, one_raw, joint_v4_raw, index_raw, index_sha256,
                     emit_prompt, deadline):
    need(callable(emit_prompt), "create-only bounded output callback")
    index, results, names = authenticate(
        result_raw, prompt_raws, ttt_raw, one_raw, joint_v4_raw, index_raw, index_sha256)
    original, ttt, previous, joint_v4 = results
    work, values, summaries = Composition(deadline), [], []
    for i, raw in enumerate(prompt_raws):
        work.check()
        record = prior.decode(raw, prior.PROMPT_LIMIT)
        expected = [prior.COORDINATES[i // 4], prior.COORDINATES[i % 4]]
        target = 2 * int(i // 4 >= 2) + int(i % 4 >= 2)
        histories = [r["prompt_summaries"][i] for r in results]
        need(record["prompt"] == expected and record["target"] == target
             and all(h["index"] == i and h["prompt"] == expected and h["target"] == target for h in histories)
             and histories[0]["record_bytes"] == len(raw)
             and histories[0]["retained_partition"] == record["retained_partition"], "fixed prompt history")
        before = work.lp_calls
        value, report = work.prompt(record, histories[2], histories[1], histories[3])
        need(work.lp_calls - before == 28, "per-prompt28 tree closure")
        report.update({"index": i, "original_identity": index["files"][names[i]]})
        emit_prompt(i, encode_prompt(report))
        work.check()
        values.append(value)
        summaries.append({"index": i, "prompt": expected, "target": target,
            "previous_joint": report["previous_joint"], "new_joint": report["new_joint"],
            "previous_retained": report["previous_retained"], "new_retained": packed(value),
            "joint_v4_previous_joint": report["joint_v4_previous_joint"],
            "joint_v4_previous_retained": report["joint_v4_previous_retained"]})
    need(work.lp_calls == LP_LIMIT and work.tree_leaves == 22176 and work.tree_nodes == 28080
         and work.image_exp_calls == 1120 and work.additional_image_exp == 32
         and work.count_tail_rows == 144 and work.count_tail_intervals == 288,
         "complete448 trees/two nested tails/explicit image work")
    retained = meet(total(values) / 16, *(bound(r["retained_mixture"]) for r in results))
    full = meet(from_bounds(Fraction(retained.lo), Fraction(retained.hi) + prior.TAIL),
                *(bound(r["full_pi_infinity_mixture"]) for r in results))
    finite = meet(from_bounds((1 - prior.ALPHA) * Fraction(retained.lo),
                             (Fraction(retained.hi) + prior.TAIL) / (1 - prior.ALPHA)),
                  *(bound(r["finite_lambda_500_mixture"]) for r in results))
    old = bound(joint_v4["finite_lambda_500_mixture"])
    improved = finite.lo > old.lo or finite.hi < old.hi
    answer = {
        "schema": "hepta.bounded_teacher.joint_subtree_count_tails.v1",
        "arithmetic_complete": True, "accepted": False, "statistical_acceptance": False,
        "candidate_changed": False, "original_training_trial_modified": False,
        "ideal_real_constants_only": True, "F64_sampler_error_verified": False,
        "verdict": ("strict_ideal_gain" if finite.hi < 1 else
                    "strict_ideal_loss_for_this_candidate" if finite.lo > 1 else "inconclusive"),
        "input_index_sha256": index_sha256, "source_identity_requires_external_runner": True,
        "original_source_priors": prior.ORIGINAL_PINS, "one_dimensional_source_prior": ONE_SOURCE_BLOB,
        "historical_result_identities": {name: index["files"][name] for name in
            ("result.json", "ttt_result.json", "one_dimensional_result.json", "joint_v4_result.json")},
        "joint_v4_source_prior": JOINT_V4_SOURCE_BLOB,
        "grid": "original_heldout16_only", "eta": str(ETA), "normalization": original["normalization"],
        "previous_retained_mixture": joint_v4["retained_mixture"],
        "retained_mixture": packed(retained), "full_pi_infinity_mixture": packed(full),
        "previous_finite_lambda_500_mixture": joint_v4["finite_lambda_500_mixture"],
        "finite_lambda_500_mixture": packed(finite),
        "finite_lambda_500_CE_gain": packed(-ln(finite) / scalar(ETA)) if finite.lo > 0 else None,
        "domain_partition_upper_added_once": str(prior.TAIL),
        "finite_lambda_log_ratio_upper": str(prior.ALPHA),
        "conditional_step_tail": str(STEP_TAIL), "conditional_gap_tail": str(GAP_TAIL),
        "strict_width_reduction": improved, "no_improvement": not improved, "prompt_summaries": summaries,
        "work": {"completed_prompts": 16, "LP_calls": work.lp_calls, "exact_extrema": 896,
                 "tree_leaves": work.tree_leaves, "tree_nodes": work.tree_nodes,
                 "cached_CDF_entries_read": 12208, "count_gap_cells_recomposed": 9216,
                 "cached_image_exp_evaluations": work.image_exp_calls,
                 "additional_count_tail_image_exp_evaluations": work.additional_image_exp,
                 "count_tail_rows": work.count_tail_rows, "count_tail_intervals": work.count_tail_intervals,
                 "new_CDF_calls": 0,
                 "new_physical_rows": 0, "mesh_refinements": 0, "actor_calls": 0, "RNG_calls": 0,
                 "TTT_full_gate_rerun": False, "exp_re_evaluated": True},
        "limitations": ["Fixed candidate, not shared85 Bellman optimization",
            "Each g-bin is enclosed; cross-bin nonlinear dependence remains relaxed",
            "Only count2..7 and count3..7 nested masses were added; not all joint dependencies",
            "Outside mass is retained; its all-count common cap is not imposed",
            "All primal masses use bound codes, conservation and only necessary independent anchors",
            "Historical intersections use the same original retained estimand",
            "One original global tail and one finite-lambda transfer",
            "No new CDF, sampler, training, statistical or natural-quality acceptance"],
    }
    prior.encoded(answer)
    work.check()
    return answer
