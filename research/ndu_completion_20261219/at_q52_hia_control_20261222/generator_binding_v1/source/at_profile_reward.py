"""One certified common cost factor after complete, exact keep/omit word checks.

No model call; no new per-leaf exp and no new log. Physical controller/loading
fees remain unknown. Old leaf rewards and original artifacts are not changed.
"""
from canonical_reward_math import (PROFILE as REWARD_PROFILE, D, FEE_NUMERATOR,
    FEE_DENOMINATOR, Account, need, new_work, ratio_record, interval_record, ceil_div)
from canonical_reward_compare import compare_contexts, new_compare_work, moment
from shared_ti_catalog import original_mean
from shared_ti_score import source_scores
from at_profile_control import PROFILES, MODES

GRID = 1 << 160


def new_record():
    return dict(schema="hepta.fixed-at-profile.reward-work.v1", completed=False,
        first_error=None, arithmetic=None, common_factor=None, leaf_rows=0,
        positive_rows=0, factor_products_reserved=0, factor_products_returned=0,
        columns=[], comparisons=[], new_model_calls=0, new_log_calls=0,
        new_exp_calls_started=0, new_exp_calls_returned=0,
        physical_controller_cost=None, loading_and_residency_cost=None,
        decoder_cost=None, full_physical_feasibility=None, optimality_claim=None)


def digest(value):
    need(type(value) is str and len(value) == 64
         and all(c in "0123456789abcdef" for c in value), "fixed_at_sha256")
    return value


def evaluate(study, old_groups, old_scores, *, study_sha256, source_freeze_sha256,
             record, deadline):
    account = None
    try:
        need(type(record) is dict and record == new_record(), "fresh_fixed_at_reward")
        digest(study_sha256)
        digest(source_freeze_sha256)
        need(study["schema"] == "hepta.fixed-at-profile.study.v1" and study["passed"] is True
             and study["completed"] is True and study["first_error"] is None
             and study["mismatch_count"] == 0 and len(study["groups"]) == 4,
             "actual_full_at_word_equivalence_before_reward")
        need(len(old_groups) == len(old_scores) == 2, "fixed_at_two_original_scores")
        record["arithmetic"] = new_work()
        account = Account(record["arithmetic"], deadline)
        def original_admission():
            for index, identity in ((0, 1059), (1, 205)):
                original_mean(old_groups[index])
                source_scores(old_groups[index], old_scores[index])
                need(old_groups[index]["index"] == old_scores[index]["index"] == index
                     and old_groups[index]["identity"] == old_scores[index]["identity"] == identity,
                     "fixed_at_original_reward_identity")
        account.block("admit_two_original_laws_and_scores",
            dict(record_units=20000, integer_expression_units_reserved=262144), original_admission)
        try:
            factor = account.exponential(-5 * 288 * FEE_NUMERATOR, FEE_DENOMINATOR)
        finally:
            record["new_exp_calls_started"] = record["arithmetic"]["reward_moment_exp_started"]
            record["new_exp_calls_returned"] = record["arithmetic"]["reward_moment_exp_returned"]
        need(0 < factor.lo <= factor.hi < GRID, "strict_negative_cost_shift_factor")
        record["common_factor"] = dict(argument_numerator_hex=hex(-1440 * FEE_NUMERATOR),
            argument_denominator_hex=hex(FEE_DENOMINATOR),
            exponential160=interval_record(factor.lo, factor.hi),
            interval_source_blob="e602cbbee55e7abc69d06f7057bfe49cd2abddd1",
            account_source_blob="1b926e1f14bbcb2d86b2a1bdf468bc0bcb640aaa",
            uses_host_exp=False, original_payoff_modified=False,
            new_reward_increment="288 * original fixed linear-MAC fee on T/TI only")
        by_mode = {mode: [] for mode in MODES}
        for group in study["groups"]:
            index, identity, mode = group["index"], group["identity"], group["mode"]
            need(index in (0, 1) and identity == (1059, 205)[index] and mode in MODES
                 and group["profile"] == PROFILES[mode] and group["complete"] is True
                 and group["law_verified"] is True and len(group["leaves"]) == 320
                 and group["total_numerator_hex"] == hex(D), "fixed_at_actual_law")
            old = old_scores[index]
            pixel_den = int(old["pixel_denominator_hex"], 16)
            argument_den = int(old["argument_denominator_hex"], 16)
            need(argument_den == FEE_DENOMINATOR * pixel_den, "same_original_argument_denominator")
            def fold():
                sums, output = [0] * 6, []
                for k, (leaf, prior) in enumerate(zip(group["leaves"], old["leaves"])):
                    record["leaf_rows"] += 1
                    need(record["leaf_rows"] <= 1280 and leaf["leaf_index"] == prior["leaf_index"] == k,
                         "fixed_at_1280_leaf_slots")
                    n = int(leaf["numerator_hex"], 16)
                    need(0 <= n <= D, "fixed_at_leaf_mass")
                    row = dict(leaf_index=k, numerator_hex=hex(n), score_evaluated=n > 0,
                        observed_linear_mac=None, argument_numerator_hex=None, exponential160=None)
                    output.append(row)
                    if n == 0:
                        need(leaf["output_evaluated"] is False and leaf["image_hex"] is None,
                             "fixed_at_zero_support_not_executed")
                        continue
                    record["positive_rows"] += 1
                    need(record["positive_rows"] <= 1080 and leaf["output_evaluated"] is True
                         and tuple(leaf["image_hex"]) == tuple(old_groups[index]["law"]["leaves"][k]["image_hex"]),
                         "fixed_at_saved_score_word_reuse")
                    p, q = int(prior["pixel_numerator_hex"], 16), int(prior["quality_numerator_hex"], 16)
                    original_cost = prior["observed_linear_mac"]
                    cut = 288 if mode == "omit_at" and leaf["route"] in ("T", "TI") else 0
                    cost = leaf["observed_linear_mac"]
                    need(cost == original_cost - cut and 0 <= cost <= 14496,
                         "fixed_at_actual_cost_shift")
                    old_argument = int(prior["argument_numerator_hex"], 16)
                    need(old_argument == -5 * (FEE_DENOMINATOR * q
                                              - FEE_NUMERATOR * original_cost * pixel_den),
                         "fixed_at_original_reward_argument")
                    argument = account.integer(old_argument - 5 * FEE_NUMERATOR * cut * pixel_den)
                    lo, hi = moment(prior["exponential160"])
                    if cut:
                        need(record["factor_products_reserved"] < 300, "fixed_at_factor_product_cap")
                        record["factor_products_reserved"] += 1
                        lo = account.integer(lo * factor.lo) // GRID
                        hi = ceil_div(account.integer(hi * factor.hi), GRID)
                        record["factor_products_returned"] += 1
                    for column, value in enumerate((1, p, q, cost, lo, hi)):
                        sums[column] = account.integer(sums[column] + n * value)
                    row.update(observed_linear_mac=cost, original_linear_mac=original_cost,
                        pixel_numerator_hex=hex(p), quality_numerator_hex=hex(q),
                        argument_numerator_hex=hex(argument), exponential160=interval_record(lo, hi),
                        common_factor_applied=bool(cut))
                need(sums[0] == D, "fixed_at_score_mass_one")
                den = account.integer(D * pixel_den)
                binding = dict(old["binding"], law_sha256=study_sha256)
                return dict(schema="hepta.canonical-reward.context.v1", profile=REWARD_PROFILE,
                    policy=mode, generation_profile=PROFILES[mode], index=index, identity=identity,
                    label=old["label"], binding=binding, positive_leaves=270, leaves=output,
                    binding_semantics="original authenticated context/source identity retained; new generation source is separate",
                    generation_source_freeze_sha256=source_freeze_sha256,
                    original_law_sha256=old["binding"]["law_sha256"],
                    expectations=dict(pixel=ratio_record(sums[1], den),
                        quality=ratio_record(sums[2], den), negative_quality=ratio_record(-sums[2], den),
                        raw_linear_mac=ratio_record(sums[3], D),
                        normalized_linear_mac=ratio_record(sums[3], 18000 * D),
                        net_linear_reward=ratio_record(FEE_DENOMINATOR * sums[2]
                            - FEE_NUMERATOR * pixel_den * sums[3], FEE_DENOMINATOR * den)),
                    reward_moment160=interval_record(sums[4] // D, ceil_div(sums[5], D)),
                    mass_denominator_hex=hex(D), pixel_denominator_hex=hex(pixel_den),
                    argument_denominator_hex=hex(argument_den), probability_normalized=True,
                    known_linear_path_budget_pass=True, known_linear_expected_budget_pass=True,
                    maximum_observed_path_linear_mac=14496, physical_budget_pass=None,
                    physical_cost=None, original_costs_buffer_unchanged=True,
                    optimality_claim=None)
            result = account.block("fold_verified_fixed_at_law",
                dict(record_units=320, integer_expression_units_reserved=327680), fold)
            record["columns"].append(result)
            by_mode[mode].append(result)
        need(record["leaf_rows"] == 1280 and record["positive_rows"] == 1080
             and record["factor_products_reserved"] == record["factor_products_returned"] == 300,
             "all_fixed_at_reward_work")
        for mode in MODES:
            rows = sorted(by_mode[mode], key=lambda r: r["index"])
            need(len(rows) == 2, "two_fixed_at_column_contexts")
            comparison = dict(mode=mode, work=new_compare_work(), result=None, error=None)
            record["comparisons"].append(comparison)
            try:
                comparison["result"] = compare_contexts(old_scores, rows, (1059, 205),
                    work=comparison["work"], deadline=deadline)
            except BaseException as error:
                comparison["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
                raise
        need(record["arithmetic"]["reward_moment_exp_started"]
             == record["arithmetic"]["reward_moment_exp_returned"] == 1
             and record["arithmetic"]["attempted"] == record["arithmetic"]["returned"],
             "one_new_certified_factor_no_per_leaf_exp")
        record["arithmetic"]["completed"] = True
        record["completed"] = True
        return record
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        if account is not None and record["arithmetic"]["first_error"] is None:
            record["arithmetic"]["first_error"] = dict(record["first_error"])
        raise
