"""Sixteen fixed boundary cases; synthetic dictionaries are not neural outputs."""
import copy
from single_path_support import CAPS, need
from single_law_graph import MASS_DENOMINATOR
from holdout_at_nodes import observed_fixed
from holdout_at_reward import anchor_choice, ARMS
from at_profile_control import counts_for_refined_token, PROFILES, REMOVED
from holdout_at_budget import new_book, begin_context, validate_resume, OUTPUT_NAMESPACE
from holdout_at_study import group_boundary
from holdout_at_restore import restore_complete_prefix
from holdout_at_storage import pack_audit, write_verified
from canonical_reward_math import PROFILE, ratio_record, interval_record
from canonical_reward_compare import compare_contexts, new_compare_work

NAMES = ("kept_node_is_diagnostic", "omitted_node_has_no_fake_actor",
    "repeated_context_word_rejected", "fixed_table_is_not_soft_probability",
    "old_zero_leaf_anchors_in_keep", "zero_union_has_no_fake_output",
    "changed_output_word_rejected", "wrong_omit_cost_delta_rejected",
    "fixed_group_boundary", "partial_context_resume_rejected",
    "second_context_begin_rejected", "audit_reconstruction_is_lossless",
    "unverified_owner_write_rejected", "all512_same_mu_fold",
    "different_resume_namespace_rejected", "duplicate_factor_key_rejected")


def binding():
    return dict(output_namespace=OUTPUT_NAMESPACE, source_freeze_sha256="1"*64, cohort_sha256="2"*64,
        cohort_receipt_sha256="3"*64, input_plan_sha256="4"*64, numerical_epoch_sha256="5"*64,
        mean_parameters={str(i): "6"*64 for i in range(18)},
        mean_buffers={k: dict(bytes=n, sha256="7"*64) for k, n in
                      (("costs", 2560), ("mean", 768), ("scale", 768))})


def fixed_node(mode):
    words = ("0x0.0p+0",) * 90
    compiler = dict(integer_boundary_count=2, integer_divisions=2, ratio_conversions=2,
                    largest_weight_bits=1, total_weight_bits=2)
    diagnostic = (dict(probability_hex=("0x1.0000000000000p-1", "0x0.0p+0", "0x1.0000000000000p-1"),
        counts=(1 << 51, 0, 1 << 51), compiler_work=compiler,
        used_for_fixed_decision=False, original_table_unmodified=True) if mode == "keep_at" else None)
    row = dict(completed=True, name="at/0/0", provenance=PROFILES[mode],
        probability_hex=None, compiler_work=None, counts=counts_for_refined_token(0),
        selected=0, ticket=0, network_observation=diagnostic)
    feature = dict(name="at", feature_hex=words + ("0x0.0p+0",)*6) if mode == "keep_at" else None
    return row, feature, words


def anchor_fixture():
    groups = [dict(law=dict(leaves=[dict(image_hex=None, call_index=None, output_evaluated=False,
                                         leaf_index=k) for k in range(320)])) for _ in ARMS]
    rows = [[(0, None) for _ in range(320)] for _ in ARMS]
    k = 10
    keep = {name: REMOVED.get(name, 0) for name in CAPS}
    keep.update(linear_mac=9568, predicates=23, copy=110)
    omit = {name: keep[name] - REMOVED.get(name, 0) for name in CAPS}
    for j, operations in ((1, keep), (2, omit)):
        groups[j]["law"]["leaves"][k].update(image_hex=("0x0.0p+0",)*64,
                                            call_index=0, output_evaluated=True)
        rows[j][k] = (MASS_DENOMINATOR, operations)
    return groups, rows


def fold512(deadline):
    G = 1 << 160
    before, after = [], []
    for i in range(512):
        common = dict(schema="hepta.canonical-reward.context.v1", profile=PROFILE, index=i,
            identity=4000512+i, label=0, binding=dict(law_sha256="a"*64,
                canonical_freeze_sha256="b"*64, input_archive_sha256="c"*64,
                public_sha256="d"*64, target_sha256="e"*64, label_sha256="f"*64,
                index=i, identity=4000512+i), known_linear_path_budget_pass=True,
            known_linear_expected_budget_pass=True,
            expectations=dict(negative_quality=ratio_record(-1, 2), pixel=ratio_record(1, 4),
                normalized_linear_mac=ratio_record(1, 2), raw_linear_mac=ratio_record(9000, 1)))
        before.append(dict(common, reward_moment160=interval_record(G//2, G//2)))
        after.append(dict(common, reward_moment160=interval_record(G//4, G//4)))
    work = new_compare_work()
    result = compare_contexts(before, after, tuple(range(4000512, 4001024)), work=work, deadline=deadline)
    denominator = int(result["vertex_denominator_hex"], 16)
    need(len(result["vertices"]) == 512 and work["context_pairs_returned"] == work["vertices_returned"] == 512
         and work["integer_expression_units_reserved"] == 6295552
         and all(int(v["upper_numerators_hex"][0], 16) == -denominator//4 for v in result["vertices"])
         and result["all_local_four_hard_upper_bounds_nonpositive"], "synthetic_all512_exact_fold")
    return work


def run_cases(record, deadline):
    need(type(record) is dict and not record, "fresh_holdout_boundary_cases")
    record.update(schema="hepta.usps-next512.science-cases.v1", complete=False, first_error=None,
                  cases=[], comparison_work=None, model_calls=0, exp_calls=0, log_calls=0)
    def case(name, function, rejection=None):
        row = dict(name=name, expected_rejection=rejection, actual_error=None, passed=False)
        record["cases"].append(row)
        try:
            function()
            need(rejection is None, "missing_expected_rejection")
        except ValueError as error:
            row["actual_error"] = str(error)
            if rejection != str(error):
                raise
        row["passed"] = True
    try:
        def kept():
            row, feature, words = fixed_node("keep_at")
            actual = observed_fixed((0, 1, 0), row, feature, words, None, "keep_at")
            need(actual["probability_hex"] is None and actual["compiler_work_first"] is None
                 and actual["network_observation"]["used_for_fixed_decision"] is False,
                 "kept_diagnostic_scope")
        case(NAMES[0], kept)
        def omitted():
            row, feature, words = fixed_node("omit_at")
            actual = observed_fixed((0, 1, 0), row, feature, words, None, "omit_at")
            need(actual["actor_feature_hex"] is None and actual["network_observation"] is None,
                 "omitted_actual_scope")
        case(NAMES[1], omitted)
        def changed_context():
            row, feature, words = fixed_node("omit_at")
            old = observed_fixed((0, 1, 0), row, feature, words, None, "omit_at")
            observed_fixed((0, 1, 0), row, feature, ("0x1.0000000000000p+0",) + words[1:], old, "omit_at")
        case(NAMES[2], changed_context, "repeated_fixed_at_prefix_word_identity")
        def wrong_soft():
            row, feature, words = fixed_node("keep_at")
            row["probability_hex"] = row["network_observation"]["probability_hex"]
            observed_fixed((0, 1, 0), row, feature, words, None, "keep_at")
        case(NAMES[3], wrong_soft, "fixed_at_table_not_old_soft_law")
        def added_support():
            groups, rows = anchor_fixture()
            a = anchor_choice(10, groups, rows)
            need(a["anchor_arm"] == "keep_at" and not a["old_positive"]
                 and a["positive_arms"] == ["keep_at", "omit_at"], "new_leaf_has_actual_anchor")
        case(NAMES[4], added_support)
        def zero_support():
            groups, rows = anchor_fixture()
            need(anchor_choice(0, groups, rows) is None, "zero_union_none")
        case(NAMES[5], zero_support)

        def word_mismatch():
            groups, rows = anchor_fixture()
            groups[2]["law"]["leaves"][10]["image_hex"] = ("0x1.0000000000000p+0",)*64
            anchor_choice(10, groups, rows)
        case(NAMES[6], word_mismatch, "strict_actual_leaf_output_word_equality")
        def cost_mismatch():
            groups, rows = anchor_fixture()
            rows[2][10][1]["linear_mac"] += 1
            anchor_choice(10, groups, rows)
        case(NAMES[7], cost_mismatch, "actual_keep_omit_operation_delta:linear_mac")
        case(NAMES[8], lambda: need(group_boundary({"committed": 7}, 0) == 8, "group_end"))
        def partial_resume():
            b = binding()
            book = new_book(b)
            begin_context(book, 0, deadline)
            validate_resume(book, b)
        case(NAMES[9], partial_resume, "only_authenticated_complete_context_prefix")
        def repeated_begin():
            book = new_book(binding())
            begin_context(book, 0, deadline)
            begin_context(book, 0, deadline)
        case(NAMES[10], repeated_begin, "one_unrepeated_context_before_model")
        def lossless():
            groups, rows = anchor_fixture()
            anchors = [anchor_choice(k, groups, rows) for k in range(320)]
            reward = dict(complete=True, anchors=anchors)
            packed = pack_audit(groups, reward, [{"bytes": 1, "sha256": "a"*64}]*3, {})
            restored = []
            for item in packed["groups"]:
                group = copy.deepcopy(item["group"])
                for leaf in group["law"]["leaves"]:
                    k = leaf.pop("image_anchor")
                    leaf["image_hex"] = None if k is None else reward["anchors"][k]["image_hex"]
                restored.append(group)
            need(restored == groups, "all_actual_words_reconstructed")
        case(NAMES[11], lossless)
        case(NAMES[12], lambda: write_verified(lambda name, raw: {"bytes": 1, "sha256": "b"*64},
             "SCORE_0000.json", b"x", {"bytes": 1, "sha256": "a"*64}),
             "owner_complete_bytes_readback_receipt")
        def complete_fold():
            record["comparison_work"] = fold512(deadline)
        case(NAMES[13], complete_fold)
        def wrong_namespace():
            b = binding()
            b["output_namespace"] += "_other"
            new_book(b)
        case(NAMES[14], wrong_namespace, "one_create_only_context_namespace")
        case(NAMES[15], lambda: restore_complete_prefix(binding(), b'{"x":0,"x":0}\n', [], work={}),
             "canonical_original_factor_bytes")
        need(tuple(row["name"] for row in record["cases"]) == NAMES
             and all(row["passed"] for row in record["cases"])
             and sum(row["expected_rejection"] is not None for row in record["cases"]) == 9,
             "sixteen_fixed_case_receipts")
        record["complete"] = True
        return record
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
