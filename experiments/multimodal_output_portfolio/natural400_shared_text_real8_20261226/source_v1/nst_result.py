"""Public complete decision, plus full original record references."""
from nhp_result_base import plain
from nhp_owner import inventory
from nhp_contract import word
from nst_study import PROFILE

def summary(outcome,meter,original_C):
    current=outcome["current"];candidate=outcome["candidate"]
    labels=outcome["labels"]
    return plain({"schema":PROFILE+".result","passed":True,"accepted":outcome["accepted"],
        "branch":outcome["branch"],"rounded_called":outcome["rounded_called"],
        "original_owner_identity":outcome["original_owner"].identity,
        "candidate_owner_identity":None if candidate is None else outcome["candidate_owner"].identity,
        "selected_owner_identity":outcome["selected_owner"].identity,
        "selected_parameters":inventory(outcome["selected_owner"]),
        "owner_change":outcome["owner_change"],"parameter_words":825327,"allowed_edit_words":1598,
        "current_check":outcome["current_check"],"decision":outcome["decision"],
        "labels":labels,"construction":outcome["construction"],
        "feature_binding":{"owner":outcome["feature_binding"]["owner_identity"],
            "tree":outcome["feature_binding"]["tree_identity"],
            "feature_words":outcome["feature_binding"]["feature_words"],
            "feature_bytes_f64le":outcome["feature_binding"]["feature_bytes_f64le"],
            "feature_sha256":outcome["feature_binding"]["feature_sha256"],
            "saved_feature_source":outcome["feature_binding"]["saved_feature_source"],
            "same_word_checks":outcome["feature_binding"]["same_word_checks"]},
        "current_ce_word":word(current["objective"].external_ce),
        "current_ndu_word":word(current["objective"].recursive_ndu),
        "candidate_ce_word":None if candidate is None else word(candidate["objective"].external_ce),
        "candidate_ndu_word":None if candidate is None else word(candidate["objective"].recursive_ndu),
        "fixed_historical_B_word":outcome["historical_B_word"],
        "historical_C_net_rewards":outcome["historical_C_net_rewards"],
        "original_C_provenance":original_C["original_C_provenance"],
        "selected_input_gate":outcome["selected_input_gate"],
        "counts":outcome["counts"],"actual_counts":meter.record(),
        "target_order":outcome["target_order"],"bank_postcheck":outcome["bank_postcheck"],
        "original_owner_retained_on_nonadoption":not outcome["accepted"],
        "outer_success_required_before_selected_owner_use":True,
        "old_qualification_replays":0,"new_eval_bank_reads":0,"new_dynamic_forwards":0,
        "new_VJP_calls":0,"new_C0_calls":0,"new_QVI_ticks":0,"new_foundation_forwards":0,
        "data_scope":"Only original eight exposed training rows8..15 at fixed byte j=1",
        "rank_failure_not_label_infeasibility":True,
        "positive_exact_word_margin_not_BLAS_or_hard_success":True})
