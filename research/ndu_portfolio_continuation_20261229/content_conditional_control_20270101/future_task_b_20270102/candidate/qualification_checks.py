"""Finite synthetic law/graph controls; deliberately no successful native result."""
import copy
from dataclasses import replace
from fractions import Fraction

from shared_capture_conditional_selector_v1.conditional_graph import FrozenGroup
from shared_capture_conditional_selector_v1.return_contract import canonical
from shared_future_portfolio_v1.future_bank import TRAIN_CAPTURES, fresh_work
from shared_future_portfolio_v1.future_catalog import all_plans
from shared_future_portfolio_v1.future_graph import encode_group
from shared_future_portfolio_v1.future_law import FutureCellEstimator, SCALE, UnsupportedCondition
from shared_future_portfolio_v1.future_native_contract import validate_descriptor
from shared_future_portfolio_v1.future_pairing import pair_full_scores
from shared_future_portfolio_v1.future_selector import FutureSelector
from qualification_fixtures import (MODEL, COLLECTOR, SCORER, CONTRACT, SOURCE,
    identity, make_bank, query, native_descriptor, loss_numbers, features)

CAPS = dict(bank_validations_attempted=32, row_validations_attempted=1024,
    loss_words_attempted=16384, condition_attempts=32, terminal_calls_attempted=256,
    terminal_atoms_attempted=4096, graph_attempts=64, catalog_builds=256)
EXPECTED_CHECKS = 73


def run_checks(result):
    work, checks = fresh_work(), []
    result.update(work=work, checks=checks, work_caps=CAPS,
        successful_native_results_used=0, scoring_calls=0, native_calls=0,
        inverse_roots=0, model_calls=0, tensor_calls=0, owner_calls=0,
        fixture_receipts_are_synthetic=True, actual_qualification_inferred_from_metadata=False)

    def check(name, value):
        checks.append(dict(name=name, passed=bool(value)))
        if not value:
            raise AssertionError(name)

    def reject(name, function, error_type=ValueError):
        try:
            function()
        except error_type as error:
            checks.append(dict(name=name, passed=True, error_type=type(error).__name__,
                               error=str(error)))
        else:
            raise AssertionError("expected refusal: "+name)

    def estimator(bank):
        return FutureCellEstimator(bank, MODEL, COLLECTOR, SCORER, CONTRACT, work)

    bank, pairs = make_bank(work)
    est = estimator(bank)
    check("exact_21_train_order", tuple(r.capture_id for r in est.rows) == TRAIN_CAPTURES)
    check("raw_ten_loss_words_preserved", all(
        tuple(row.loss_words[j]) == (bank["rows"][i]["loss_bits"][mode]["image_mse"],
            *bank["rows"][i]["loss_bits"][mode]["video_frame_mse"])
        for i,row in enumerate(est.rows) for j,mode in enumerate(("learned","persistence"))))
    law = est.condition(query())
    check("same_cell_whole_capture_exclusion",
          law.capture_ids == TRAIN_CAPTURES[9:15] and len(law.rows) == 6)
    report, witness = law.report(), law.private_witness()
    check("public_report_has_no_loss_atoms", b'"loss_bits"' not in canonical(report)
          and report["image_point_estimate_used"] is False)
    check("private_witness_is_bounded_not_full_bank_authentication",
          len(canonical(witness)) <= 65536 and len(witness["rows"]) == 6 and
          witness["full_training_bank_reauthentication_claimed"] is False)
    plans = all_plans()
    for plan in plans:
        expected = []
        for row in law.rows:
            index = TRAIN_CAPTURES.index(row.capture_id)
            image = (Fraction(1) if plan["image_mode"] == "absent" else
                     Fraction.from_float(loss_numbers(index,plan["image_mode"])[0]))
            videos = ([] if plan["video_mode"] == "absent" else
                      loss_numbers(index,plan["video_mode"])[1:1+plan["video"]])
            loss = image/2 + sum((Fraction.from_float(x) for x in videos),Fraction())/8
            loss += Fraction(4-plan["video"],8)
            exact = -SCALE*loss
            expected.append(exact.numerator//exact.denominator)
        check("paired_terminal:"+plan["key"],
              law.terminal_ticks(plan["image_mode"],plan["video_mode"],plan["video"]) == tuple(expected))
    reject("singleton_cell_empty_after_exclusion", lambda: est.condition(query(0)), UnsupportedCondition)
    reject("query_past_association", lambda: est.condition(
        replace(query(),past_rgb_sha256=identity("wrong-past"))))
    reject("query_feature_association", lambda: est.condition(replace(query(),features=features(9))))
    reject("query_model_association", lambda: est.condition(
        replace(query(),model_family_generation=identity("wrong-model"))))

    def bad_bank(name, change):
        modified = copy.deepcopy(bank)
        change(modified)
        reject(name, lambda: estimator(modified))

    bad_bank("legacy_bank_schema", lambda b: b.update(schema="hepta.shared-capture-training-bank.v1"))
    bad_bank("missing_train_capture", lambda b: b["rows"].pop())
    bad_bank("duplicate_train_capture", lambda b: b["rows"].__setitem__(20,copy.deepcopy(b["rows"][19])))
    bad_bank("heldout_row_forbidden", lambda b: b["rows"][0].update(split="validation"))
    for name,word in (("nan_loss","7ff8000000000000"),("infinite_loss","7ff0000000000000"),
                      ("negative_loss","8000000000000001"),("loss_over_one","3ff0000000000001")):
        bad_bank(name, lambda b,w=word: b["rows"][0]["loss_bits"]["learned"].update(image_mse=w))
    bad_bank("missing_mode", lambda b: b["rows"][0]["loss_bits"].pop("persistence"))
    bad_bank("bool_integer_feature", lambda b: b["rows"][0]["features"].update(last_rgb_sum=False))
    bad_bank("wrong_score_rule", lambda b: b.update(score_rule_digest=identity("old-score")))

    def bad_pair(name, change):
        meta,scores,bindings = copy.deepcopy(pairs[8])
        change(meta,scores,bindings)
        reject(name, lambda: pair_full_scores(meta,scores,bindings,MODEL,work))

    bad_pair("image_targets_frame3", lambda m,s,b: s["learned"].update(image_target_frame=3))
    bad_pair("different_future_capture", lambda m,s,b:
             s["persistence"]["future_identity"].update(sha256=identity("another-future")))
    bad_pair("different_execution_capture", lambda m,s,b:
             b["persistence"].update(capture_id=TRAIN_CAPTURES[9]))
    bad_pair("inconsistent_score_terminal", lambda m,s,b:
             s["learned"].update(terminal_before_any_integer_quantization={"numerator":"0","denominator":"1"}))
    bad_pair("partial_full_output", lambda m,s,b: s["learned"]["output_identity"].update(bytes=3136))
    for name,word,ticks in (("downward_noninteger_floor","3fb999999999999a",-5500000001),
                            ("positive_subnormal_not_dropped","0000000000000001",-5000000001)):
        changed = copy.deepcopy(bank)
        changed["rows"][9]["loss_bits"]["learned"]["image_mse"] = word
        altered = estimator(changed).condition(query())
        check(name, altered.terminal_ticks("learned","absent",0)[0] == ticks)
    descriptor = native_descriptor()
    old_scope = copy.deepcopy(descriptor)
    old_scope["maximum_groups"] = 3
    reject("old_three_call_scope", lambda: validate_descriptor(old_scope))

    selectors = []
    def prepared():
        selector = FutureSelector(est,SOURCE,descriptor)
        paid = query(objective=selector.objective_digest)
        groups = selector.prepare(paid)
        selectors.append(selector)
        return selector,paid,groups

    selector,paid,groups = prepared()
    check("six_fixed_partitions_cover_all_27",
          len(groups) == 6 and [len(g.plan_keys) for g in groups] == [5,5,5,5,5,2]
          and tuple(k for g in groups for k in g.plan_keys) == tuple(p["key"] for p in plans)
          and all(type(g) is FrozenGroup for g in groups))
    check("paired_graph_all_nodes_actions_outcomes",
          sum(len(g.layers) for g in groups) == 357 and
          sum(sum(map(len,g.actions)) for g in groups) == 216 and
          sum(sum(len(law_) for edges in g.actions for _,law_ in edges) for g in groups) == 351)
    check("distinct_fourth_bind_and_inputs", len({g.bindings[3] for g in groups}) == 6
          and len({g.input_sha256 for g in groups}) == 6)
    reject("graph_wrong_catalog_partition", lambda: encode_group(paid,selector.law,
        list(reversed(plans[:5])),source_generation=SOURCE,group_index=0,group_count=6,work=work))
    wide = copy.deepcopy(bank)
    for row in wide["rows"]:
        row["features"] = features(8)
    wide_law = estimator(wide).condition(query(external=True))
    wide_group = encode_group(query(external=True),wide_law,plans[:5],
                              source_generation=SOURCE,group_index=0,group_count=6,work=work)
    check("maximum_21_capture_105_leaf_width",
          len(wide_law.rows) == 21 and wide_group.layers.count(8) == 105 and
          max(wide_group.layers.count(k) for k in range(9)) == 105)
    reject("cannot_finish_missing_native_groups", selector.finish)
    check("missing_groups_poison_whole_selection", selector.phase == "POISONED")
    selector,paid,groups = prepared()
    reject("native_group_reordering", lambda: selector.accept_group(1,b"bad\n",{}))
    check("reordering_poison_whole_selection", selector.phase == "POISONED")
    selector,paid,groups = prepared()
    reject("malformed_native_raw", lambda: selector.accept_group(0,b"bad\n",{}))
    check("malformed_raw_poison_whole_selection", selector.phase == "POISONED")
    selector,paid,groups = prepared()
    reject("external_native_failure", lambda: selector.fail_group(0,
        {"schema":"synthetic-failure","partial_work":None}),RuntimeError)
    check("external_failure_poison_no_zero_cost_fabrication",
          selector.phase == "POISONED" and selector.trace[-1]["failed_or_unreported_native_work"] is None)
    selector,paid,groups = prepared()
    paid.features["last_rgb_sum"] += 1
    reject("query_mutation_after_prepare", lambda: selector.accept_group(0,b"bad\n",{}))
    check("mutated_query_poison_whole_selection", selector.phase == "POISONED")
    check("no_successful_native_result_or_numeric_selection",
          all(not s.values for s in selectors) and all(s.phase == "POISONED" for s in selectors))
    rho,lam,beta = (Fraction.from_float(x) for x in (.02,.005,.1))
    check("actual_fixed_profile_monotone_invariant_box", 4*beta < 1 and 4*(rho-lam) > Fraction(1,32))
    check("bounded_semantic_work", all(work[k] <= cap for k,cap in CAPS.items())
          and len(checks)+1 == EXPECTED_CHECKS)
    result.update(synthetic_cases=len(checks), paired_terminal_cases=27,
        normalization_table_built_once_on_module_import=True,
        exact_original_media_read=False, complete_true_conditioning_claim=False,
        successful_finish_path_awaits_authenticated_native_qualification=True)
    return result
