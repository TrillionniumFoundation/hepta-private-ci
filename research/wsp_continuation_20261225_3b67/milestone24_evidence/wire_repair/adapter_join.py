"""Join recorded machine thresholds to the complete original exact graph.

Threshold/rank proofs are inherited from the pinned completed arithmetic run.
This module checks their wire consistency and graph/support identity; it does not
recompute thresholds, invoke RN, or establish NumPy candidate equivalence.
"""
from collections import Counter
from fractions import Fraction as F

import adapter_io as aio
import antichain_exact as ae
from source_graph import need

ROW_KEYS = {"world", "physical_id", "tick", "legal", "legal_q", "parent_action",
            "terminal_action", "terminal_word", "fee_aliases", "canonical_u4_record",
            "hidden_word_identity", "threshold_word", "threshold_word_hex",
            "components", "whole_domain_rank_lock"}
LOCK_KEYS = {"whole_domain_continuation_order_proved", "parameter_first_word",
             "parameter_last_word", "old_action", "legal_q", "component_error_bound",
             "comparisons", "RN_operations_executed", "model_calls",
             "parameter_writes", "quality_evaluated", "scope"}
COMPARISON_KEYS = {"other", "strict_required", "exact_center_margin", "pair_error_bound",
                   "uniform_margin_pass", "componentwise_dominance_pass", "proof_basis", "proved"}


def inherited_rank(record, old, legal_q, maximum, counts):
    lock = record["whole_domain_rank_lock"]
    if old in (0, 4, 5):
        need(type(lock) is dict and set(lock) == {"whole_domain_continuation_order_proved", "proof_basis"}
             and lock["whole_domain_continuation_order_proved"] is True
             and lock["proof_basis"] == "already_terminal_and_all_Q_nonincreasing",
             "ORIGINAL_TERMINAL_MONOTONICITY_RECORD")
        return True
    need(type(lock) is dict and set(lock) == LOCK_KEYS
         and type(lock["whole_domain_continuation_order_proved"]) is bool
         and type(lock["parameter_first_word"]) is int and lock["parameter_first_word"] == 0
         and type(lock["parameter_last_word"]) is int and lock["parameter_last_word"] == maximum
         and type(lock["old_action"]) is int and lock["old_action"] == old
         and type(lock["legal_q"]) is list and all(type(a) is int for a in lock["legal_q"])
         and lock["legal_q"] == legal_q
         and lock["scope"] == "specified two-RN program on supplied fixed u and bias words",
         "INHERITED_RANK_SCOPE")
    for name in ("RN_operations_executed", "model_calls", "parameter_writes"):
        need(type(lock[name]) is int and lock[name] == 0, "RANK_RECORD_ZERO_CALLS")
    need(lock["quality_evaluated"] is False, "RANK_IS_NOT_QUALITY")
    error = aio.rational_object(lock["component_error_bound"])
    need(error > 0, "POSITIVE_RECORDED_RANK_BOUND")
    comparisons = lock["comparisons"]
    others = [a for a in legal_q if a != old]
    need(type(comparisons) is list and len(comparisons) == len(others), "ALL_LEGAL_Q_COMPARISONS")
    decisions = []
    for item, other in zip(comparisons, others):
        need(type(item) is dict and set(item) == COMPARISON_KEYS
             and type(item["other"]) is int and item["other"] == other, "RANK_COMPARISON_AXIS")
        for name in ("strict_required", "uniform_margin_pass", "componentwise_dominance_pass", "proved"):
            need(type(item[name]) is bool, "RANK_BOOLEAN_TYPE")
        strict = other < old
        need(item["strict_required"] is strict, "LOW_INDEX_RANK_TIE_DIRECTION")
        margin = aio.rational_object(item["exact_center_margin"])
        pair = aio.rational_object(item["pair_error_bound"])
        need(pair == 2 * error, "RANK_PAIR_BOUND")
        robust = margin > pair if strict else margin >= pair
        mono = item["componentwise_dominance_pass"]
        need(item["uniform_margin_pass"] is robust and not (mono and strict), "RANK_SUFFICIENT_TEST_FORM")
        proved = robust or mono
        basis = "uniform_rounding_margin" if robust else "componentwise_monotonicity" if mono else "not_proved"
        need(item["proved"] is proved and item["proof_basis"] == basis, "RANK_BASIS_AND_FLAG")
        decisions.append(proved)
        counts["inherited_rank_comparison_formats_verified"] += 1
    proved = all(decisions)
    need(lock["whole_domain_continuation_order_proved"] is proved, "COMPLETE_RECORDED_RANK_FLAG")
    counts["inherited_rank_rows_verified"] += 1
    return proved


def join_world(graph, occupancy, rows, world, maximum, counts):
    """Rows must cover every original positive augmented node, without substitution."""
    need(type(world) is str and len(world) == 4 and world.isascii() and world.isdecimal(),
         "WORLD_IDENTIFIER")
    need(type(maximum) is int and 0 < maximum < 1 << 63, "POSITIVE_FINITE_PARAMETER_DOMAIN")
    need(type(graph) is dict and type(graph.get("keys")) is tuple
         and type(occupancy) is tuple and len(occupancy) == len(graph["keys"])
         and all(type(x) is F and 0 <= x <= 1 for x in occupancy)
         and occupancy and occupancy[0] == 1, "BASELINE_OCCUPANCY_AXIS")
    by_physical = {}
    for k, mass in enumerate(occupancy):
        if mass:
            physical, _fee = graph["keys"][k]
            by_physical.setdefault(physical, []).append(k)
    need(type(rows) is list and len(rows) == len(by_physical) and 0 < len(rows) <= 5461,
         "COMPLETE_POSITIVE_PHYSICAL_ROWS")
    thresholds, terminals, unproved = {}, {}, []
    ticks, actions, unique = Counter(), Counter(), set()
    alias_count = 0
    for row, physical in zip(rows, sorted(by_physical)):
        need(type(row) is dict and set(row) == ROW_KEYS and row["world"] == world
             and type(row["physical_id"]) is int and row["physical_id"] == physical,
             "ORDERED_THRESHOLD_GRAPH_AXIS")
        tick = row["tick"]
        need(type(tick) is int and tick == graph["ticks"][physical], "ORIGINAL_PHYSICAL_TICK")
        legal_actions = row["legal"]
        legal = graph["masks"][physical]
        need(type(legal) is tuple and len(legal) == 6 and all(type(x) is bool for x in legal),
             "FULL_SIX_ACTION_GRAPH_MASK")
        need(type(legal_actions) is list
             and all(type(a) is int and 0 <= a < 6 for a in legal_actions)
             and legal_actions == sorted(set(legal_actions))
             and legal_actions == [a for a in range(6) if legal[a]],
             "EXACT_LEGAL_ACTION_INDEX_LIST")
        legal_q = row["legal_q"]
        need(type(legal_q) is list and all(type(a) is int for a in legal_q)
             and legal_q == [a for a in (1, 2, 3) if legal[a]], "COMPLETE_Q_MASK_PROJECTION")
        old, terminal = row["parent_action"], row["terminal_action"]
        need(type(old) is int and old == graph["actions"][physical] and 0 <= old <= 5 and legal[old],
             "ORIGINAL_CACHED_ACTION")
        need(type(terminal) is int and terminal in (0, 4, 5) and legal[terminal], "LEGAL_FIXED_TERMINAL")
        word = row["terminal_word"]
        need(type(word) is int and (word == 0 if terminal == 0 else 0 < word <= 0x3ff0000000000000),
             "RECORDED_TERMINAL_SCORE_WORD_DOMAIN")
        threshold = row["threshold_word"]
        need(type(threshold) is int and 0 <= threshold <= maximum
             and row["threshold_word_hex"] == f"{threshold:016x}", "THRESHOLD_WORD_AND_HEX")
        need((threshold > 0) if old in (1, 2, 3) else (threshold == 0 and terminal == old),
             "BASELINE_POLICY_AT_PARAMETER_ZERO")
        components = row["components"]
        need(type(components) is list and len(components) == len(legal_q), "THRESHOLD_COMPONENT_AXIS")
        component_words = []
        for piece in components:
            need(type(piece) is dict and type(piece.get("threshold_word")) is int
                 and 0 <= piece["threshold_word"] <= maximum
                 and type(piece.get("last_parameter_word")) is int and piece["last_parameter_word"] == maximum
                 and piece.get("threshold_predicate") is True
                 and type(piece.get("strict")) is bool and piece["strict"] is (terminal != 0),
                 "INHERITED_COMPONENT_ENDPOINT")
            prior = piece.get("prior_predicate_false")
            need(prior is True if piece["threshold_word"] else prior is None,
                 "INHERITED_COMPONENT_FIRST_WORD")
            component_words.append(piece["threshold_word"])
        need(threshold == max(component_words, default=0), "STATE_THRESHOLD_INTERSECTION")
        aio.check_pin(row["canonical_u4_record"])
        need(aio.check_pin(row["hidden_word_identity"])["bytes"] == 392, "ORIGINAL_HIDDEN49_IDENTITY")
        aliases = row["fee_aliases"]
        expected_ids = by_physical[physical]
        need(type(aliases) is list and len(aliases) == len(expected_ids), "ALL_POSITIVE_EXACT_FEE_ALIASES")
        for alias, k in zip(aliases, expected_ids):
            need(type(alias) is dict and set(alias) == {"augmented_id", "exact_fee", "original_occupancy"}
                 and type(alias["augmented_id"]) is int and alias["augmented_id"] == k,
                 "ORDERED_AUGMENTED_AXIS")
            fee = aio.rational_text(alias["exact_fee"])
            mass = aio.rational_text(alias["original_occupancy"])
            need(graph["keys"][k] == (physical, fee) and mass == occupancy[k] and mass > 0,
                 "EXACT_FEE_AND_ORIGINAL_OCCUPANCY_IDENTITY")
            if old in (1, 2, 3):
                thresholds[k], terminals[k] = threshold, terminal
            alias_count += 1
        if not inherited_rank(row, old, legal_q, maximum, counts):
            unproved.append({"world": world, "physical_id": physical})
        ticks[tick] += 1
        actions[old] += 1
        if old in (1, 2, 3):
            unique.add(threshold)
        counts["positive_physical_rows_joined"] += 1
        counts["positive_fee_aliases_joined"] += len(aliases)
    counts["world_threshold_joins_completed"] += 1
    return {"thresholds": thresholds, "terminals": terminals, "unproved": unproved,
            "positive_physical_rows": len(rows), "positive_augmented_nodes": alias_count,
            "by_tick": ticks, "actions": actions, "unique_positive_thresholds": unique}


def select_research_interval(curve, maximum, rank_proved, counts):
    """Keep all cells; select max J then earliest word, without adoption authority."""
    need(type(curve) is tuple and bool(curve) and len(curve) <= 1387
         and type(maximum) is int and 0 < maximum < 1 << 63
         and type(rank_proved) is bool, "COMPLETE_CURVE_SELECTION_DOMAIN")
    previous = 0
    chosen = None
    for row in curve:
        need(type(row) is dict and set(row) == {"word_start", "word_end_exclusive", "mean", "risk", "calls", "J", "atoms"},
             "EXACT_CURVE_RECORD_FIELDS")
        left, right = row["word_start"], row["word_end_exclusive"]
        need(type(left) is int and type(right) is int and left == previous < right <= maximum + 1,
             "UNBROKEN_HALF_OPEN_WORD_PARTITION")
        need(type(row["atoms"]) is int and 1 <= row["atoms"] <= 65536, "CURVE_SUPPORT_EXTENT")
        for name in ("mean", "risk", "calls", "J"):
            ae.bounded(row[name], ae.POOL_BITS)
        need(-3 <= row["mean"] <= 1 and -1 <= row["risk"] <= 3 and 1 <= row["calls"] <= 7
             and row["J"] == row["mean"] - row["risk"] / 4 - row["calls"] / 100,
             "CURVE_EXACT_METRIC_IDENTITY")
        if chosen is None or row["J"] > chosen["J"]:
            chosen = row
        previous = right
        counts["all_curve_intervals_considered"] += 1
    need(previous == maximum + 1, "FINAL_FINITE_PARAMETER_INCLUDED")
    return {"parameter_word": chosen["word_start"], "parameter_word_hex": f'{chosen["word_start"]:016x}',
            "interval_end_exclusive": chosen["word_end_exclusive"],
            "metrics": {name: chosen[name] for name in ("mean", "risk", "calls", "J")},
            "scope": "SPECIFIED_TWO_RN_FAMILY" if rank_proved else "PROJECTED_ONLY",
            "selection_rule": "maximum exact pooled TRAIN J; ties choose smallest parameter word",
            "radius_constrained": False, "executable_candidate": None, "parameter_bytes": None,
            "actual_NumPy_candidate_evaluated": False, "quality_evaluated": False,
            "production_eligible": False, "adoption_authorized": False, "decision": None}

