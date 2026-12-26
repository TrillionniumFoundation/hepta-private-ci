"""Fixed-at observations for the original canonical positive-frontier collector.

No network, file, sampler or exponent call. A fixed decision table is never
reported as the original soft probabilities or their Q52 compiler output.
"""
from at_profile_control import MODES, PROFILES, counts_for_refined_token
from single_law_graph import check_words
from single_path_support import Q52, need


def compiler_record(value):
    need(type(value) is dict, "fixed_node_compiler_record")
    for name in ("integer_boundary_count", "integer_divisions", "ratio_conversions"):
        need(type(value[name]) is int and 0 <= value[name] <= 32, "fixed_node_compiler_count")
    for name, cap in (("largest_weight_bits", 1075), ("total_weight_bits", 1079)):
        need(type(value[name]) is int and 0 <= value[name] <= cap, "fixed_node_compiler_bits")
    return dict(value)


def observed_fixed(prefix, row, feature, context_words, previous, mode):
    need(mode in MODES and len(prefix) == 3 and prefix[1] == 1
         and all(type(v) is int for v in prefix)
         and 0 <= prefix[0] < 10 and 0 <= prefix[2] < 10, "fixed_at_full_prefix")
    name = "at/" + str(prefix[0]) + "/" + str(prefix[2])
    counts = counts_for_refined_token(prefix[2])
    need(row["completed"] is True and row["name"] == name
         and row["provenance"] == PROFILES[mode] and row["probability_hex"] is None
         and row["compiler_work"] is None and tuple(row["counts"]) == counts,
         "fixed_at_table_not_old_soft_law")
    selected, ticket = row["selected"], row["ticket"]
    need(type(selected) is int and selected in (0, 2) and counts[selected] > 0
         and type(ticket) is int and 0 <= ticket < Q52
         and sum(counts[:selected]) <= ticket < sum(counts[:selected + 1]),
         "fixed_at_observed_ticket_cell")
    context_words = check_words(context_words, 90)
    diagnostic = row["network_observation"]
    if mode == "keep_at":
        need(type(feature) is dict and feature["name"] == "at"
             and type(diagnostic) is dict
             and diagnostic["used_for_fixed_decision"] is False
             and diagnostic["original_table_unmodified"] is True, "kept_at_paid_observation")
        features = check_words(feature["feature_hex"], 96)
        need(features[:90] == context_words, "fixed_at_context_feature_join")
        soft_words = check_words(diagnostic["probability_hex"], 3)
        soft_counts = tuple(diagnostic["counts"])
        need(len(soft_counts) == 3
             and all(type(v) is int and 0 <= v <= Q52 for v in soft_counts)
             and sum(soft_counts) == Q52 and soft_counts[1] == 0,
             "kept_at_diagnostic_partition")
        diagnostic = dict(probability_hex=soft_words, counts=soft_counts,
            compiler_work=compiler_record(diagnostic["compiler_work"]),
            used_for_fixed_decision=False, original_table_unmodified=True)
    else:
        need(feature is None and diagnostic is None, "omitted_at_no_fictitious_forward")
        features = None
    record = dict(prefix=prefix, name=name, width=3, legal=(0, 2),
        probability_hex=None, counts=counts, actor="at", actor_feature_hex=features,
        compiler_work_first=None, generation_profile=PROFILES[mode],
        prefix_context_hex=context_words, network_observation=diagnostic, observations=1)
    if previous is not None:
        need({k: v for k, v in previous.items() if k != "observations"}
             == {k: v for k, v in record.items() if k != "observations"},
             "repeated_fixed_at_prefix_word_identity")
        previous["observations"] += 1
        return previous
    return record


def call_extension(child):
    control = child.get("at_control")
    if control is None:
        return None
    return {name: control[name] for name in (
        "requested_mode", "profile", "admitted", "reached", "completed",
        "admission_slots", "decision_slots", "selector_physical_cost",
        "external_ticket_cost", "original_costs_buffer_unchanged", "old_q52_receipt_reused")}


def check_three_nodes(groups):
    """The labels/IDs are not used to decide any action."""
    maps = [{tuple(row["prefix"]): row for row in group["law"]["nodes"]} for group in groups]
    need(set(maps[0]) == set(maps[1]) == set(maps[2]), "same_reached_internal_prefixes")
    comparisons = 0
    for prefix in sorted(maps[0]):
        old, keep, omit = [m[prefix] for m in maps]
        is_at = len(prefix) == 3 and prefix[1] == 1
        if not is_at:
            for key in ("name", "width", "legal", "probability_hex", "counts",
                        "actor", "actor_feature_hex", "compiler_work_first"):
                need(old[key] == keep[key] == omit[key], "unchanged_upstream_or_nonT_node:" + key)
        else:
            need(tuple(keep["counts"]) == tuple(omit["counts"])
                 == counts_for_refined_token(prefix[2]), "same_fixed_at_table")
            need(tuple(old["actor_feature_hex"][:90]) == tuple(keep["prefix_context_hex"])
                 == tuple(omit["prefix_context_hex"]), "actual_same_ctx_t_words")
            diagnostic = keep["network_observation"]
            need(tuple(old["probability_hex"]) == tuple(diagnostic["probability_hex"])
                 and tuple(old["counts"]) == tuple(diagnostic["counts"])
                 and old["compiler_work_first"] == diagnostic["compiler_work"]
                 and old["actor_feature_hex"] == keep["actor_feature_hex"]
                 and omit["actor_feature_hex"] is None and omit["network_observation"] is None,
                 "kept_original_at_and_actual_omission")
        comparisons += 1
    return dict(internal_nodes=comparisons, complete=True, exact_word_checks=True,
                label_or_id_gate=False, physical_cost=None)
