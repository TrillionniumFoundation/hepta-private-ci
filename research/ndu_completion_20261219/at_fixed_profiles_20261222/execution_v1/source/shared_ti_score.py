"""Exact old reward formula on new shared-prefix images; scores never enter the selector."""
from canonical_reward_math import (PROFILE as REWARD_PROFILE, D, FEE_NUMERATOR, FEE_DENOMINATOR,
    Account, need, new_work, target_record, pixel_numerator, ratio_record, interval_record, ceil_div)
from canonical_reward_fold import leaf_spec
from canonical_reward_compare import compare_contexts, new_compare_work, moment
from shared_ti_state import PROFILE, TABLES, suffix_choice
from shared_ti_catalog import original_mean


def new_score_work():
    return dict(schema="hepta.shared-TI.score-work.v1", completed=False, first_error=None,
                context_work=None, alternative_scores=[], columns=[],
                target_used_only_after_generation=True, new_model_calls=0, new_log_calls=0)


def source_scores(group, previous):
    need(previous["schema"] == "hepta.canonical-reward.context.v1"
         and previous["profile"] == REWARD_PROFILE and previous["policy"] == "mean600"
         and previous["index"] == group["index"] and previous["identity"] == group["identity"]
         and previous["probability_normalized"] is True and previous["positive_leaves"] == 320
         and previous["known_linear_path_budget_pass"] is True
         and previous["mass_denominator_hex"] == hex(D), "authenticated_old_mean_scores")
    need(len(previous["leaves"]) == 320, "all_old_mean_leaf_scores")
    for k, row in enumerate(previous["leaves"]):
        leaf = group["law"]["leaves"][k]
        route, token, _, _, _ = leaf_spec(k)
        need(row["leaf_index"] == k and row["numerator_hex"] == leaf["numerator_hex"]
             and row["score_evaluated"] is True and row["correct"] == (token == previous["label"])
             and row["observed_linear_mac"] == (14496 if route in ("TI", "IT") else
                 6080 if route == "STOP" else 9568 if route == "T" else 11296),
             "old_score_complete_leaf_join")
        moment(row["exponential160"])
    return previous["leaves"]


def score_catalog(catalog, original, previous, target_hex, label, *, catalog_sha256, work, deadline):
    account = None
    try:
        need(type(work) is dict and work == new_score_work(), "fresh_shared_score_work")
        need(catalog["schema"] == "hepta.shared-TI.catalog.v1" and catalog["profile"] == PROFILE
             and catalog["index"] == original["index"] and catalog["identity"] == original["identity"]
             and len(catalog["cells"]) == 10, "shared_catalog_score_identity")
        need(type(catalog_sha256) is str and len(catalog_sha256) == 64
             and all(c in "0123456789abcdef" for c in catalog_sha256), "whole_catalog_artifact_sha256")
        work["context_work"] = new_work()
        account = Account(work["context_work"], deadline)
        def admit():
            original_mean(original)
            return source_scores(original, previous)
        old = account.block("admit_authenticated_original",
            dict(record_units=20000, integer_expression_units_reserved=131072), admit)
        binding = previous["binding"]
        clean, weights, pixel_den = account.block("same_original_target_label",
            dict(word_decodes=64, input_hash_bytes=520, integer_expression_units_reserved=4096),
            lambda: target_record(target_hex, label, binding, original, account))
        need(label == previous["label"] and hex(pixel_den) == previous["pixel_denominator_hex"],
             "same_exact_pixel_normalizer")
        argument_den = account.integer(FEE_DENOMINATOR * pixel_den)
        alternatives = {}
        for j, cell in enumerate(catalog["cells"]):
            need(cell["token"] == j, "complete_visible_token_cells")
            same = old[110 + j]
            need(tuple(cell["images"]["mean600"]) == tuple(original["law"]["leaves"][110 + j]["image_hex"]),
                 "exact_original_mean_control")
            for i in range(10):
                other = old[110 + 10 * i + j]
                need(all(other[k] == same[k] for k in
                         ("pixel_numerator_hex", "quality_numerator_hex", "exponential160",
                          "argument_numerator_hex", "observed_linear_mac")),
                     "shared_terminal_score_independent_of_initial_token")
            for source in ("initial_baseline", "full_root600"):
                def exact_score():
                    p = pixel_numerator(cell["images"][source], clean, weights, pixel_den, account)
                    q = pixel_den - p if j == label else 0
                    argument = account.integer(-5 * (FEE_DENOMINATOR * q
                                           - FEE_NUMERATOR * 14496 * pixel_den))
                    return p, q, argument
                p, q, a = account.block("score_actual_alternative",
                    dict(word_decodes=64, pixel_terms=64, integer_expression_units_reserved=8192), exact_score)
                e = account.exponential(a, argument_den)
                row = dict(token=j, source=source, pixel_numerator_hex=hex(p),
                    quality_numerator_hex=hex(q), observed_linear_mac=14496,
                    exponential160=interval_record(e.lo, e.hi), argument_numerator_hex=hex(a))
                alternatives[(j, source)] = row
                work["alternative_scores"].append(row)
        columns = []
        for number, table in enumerate(TABLES):
            def fold():
                sums = [0] * 6
                for k, prior in enumerate(old):
                    row = prior
                    if 110 <= k < 210:
                        j = (k - 110) % 10
                        source = suffix_choice(table, j)
                        if source != "mean600":
                            row = alternatives[(j, source)]
                    n = int(prior["numerator_hex"], 16)
                    p, q, cost = (int(row["pixel_numerator_hex"], 16),
                                  int(row["quality_numerator_hex"], 16), row["observed_linear_mac"])
                    lo, hi = moment(row["exponential160"])
                    for t, v in enumerate((1, p, q, cost, lo, hi)):
                        sums[t] = account.integer(sums[t] + n * v)
                need(sums[0] == D, "shared_column_probability_one")
                den = account.integer(D * pixel_den)
                result = dict(schema="hepta.canonical-reward.context.v1", profile=REWARD_PROFILE,
                    policy="shared_TI_" + str(number), index=original["index"], identity=original["identity"],
                    binding=dict(binding, law_sha256=catalog_sha256), label=label, positive_leaves=320,
                    canonical_prefix_law_sha256=binding["law_sha256"],
                    shared_profile=PROFILE, suffix_table=table,
                    expectations=dict(pixel=ratio_record(sums[1], den), quality=ratio_record(sums[2], den),
                        negative_quality=ratio_record(-sums[2], den),
                        raw_linear_mac=ratio_record(sums[3], D),
                        normalized_linear_mac=ratio_record(sums[3], 18000 * D),
                        net_linear_reward=ratio_record(FEE_DENOMINATOR * sums[2]
                            - FEE_NUMERATOR * pixel_den * sums[3], FEE_DENOMINATOR * den)),
                    reward_moment160=interval_record(sums[4] // D, ceil_div(sums[5], D)),
                    known_linear_path_budget_pass=True, known_linear_expected_budget_pass=True,
                    maximum_observed_path_linear_mac=14496, probability_normalized=True,
                    mass_denominator_hex=hex(D), pixel_denominator_hex=hex(pixel_den),
                    no_new_root_coin=True, total_physical_cost=None, physical_budget_pass=None,
                    reused_prefix_probabilities=True, exact_old_scorer_word_equivalence=None)
                if table == ("mean600", "mean600"):
                    need(result["expectations"] == previous["expectations"]
                         and result["reward_moment160"] == previous["reward_moment160"],
                         "old_mean_control_exact_full_fold")
                return result
            column = account.block("fold_complete_shared_column",
                dict(record_units=320, integer_expression_units_reserved=327680), fold)
            columns.append(column)
            work["columns"].append(dict(index=number, completed=True, table=table))
        need(work["context_work"]["attempted"] == work["context_work"]["returned"]
             and work["context_work"]["reward_moment_exp_returned"] == 20,
             "twenty_new_reward_exponentials_once")
        work["context_work"]["completed"] = True
        work["completed"] = True
        return columns
    except BaseException as error:
        if account is not None and work["context_work"]["first_error"] is None:
            work["context_work"]["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def compare_all(original_baseline, original_mean, two_catalog_scores, *, records, deadline):
    need(type(records) is list and not records and len(two_catalog_scores) == 2
         and all(len(rows) == 9 for rows in two_catalog_scores), "fixed_two_context_nine_columns")
    for column, table in enumerate(TABLES):
        candidates = [two_catalog_scores[i][column] for i in range(2)]
        for comparator, baseline in (("initial_baseline", original_baseline), ("mean600", original_mean)):
            row = dict(column=column, table=table, comparator=comparator,
                       work=new_compare_work(), result=None, error=None)
            records.append(row)
            if comparator == "mean600" and table == ("mean600", "mean600"):
                row["result"] = dict(exact_correlated_control=True, all_differences_zero=True,
                                     same_mu_moment_ratio="1/1", CE_gain="0/1")
                row["work"] = None
                continue
            try:
                row["result"] = compare_contexts(baseline, candidates, (1059, 205),
                                                 work=row["work"], deadline=deadline)
            except BaseException as error:
                row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
                raise
    return records
