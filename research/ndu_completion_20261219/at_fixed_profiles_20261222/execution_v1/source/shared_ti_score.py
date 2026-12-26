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
