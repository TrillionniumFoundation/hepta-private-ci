"""Pure saved-TRAIN event sweep. No command line, filesystem, or model operations.

A future bounded launcher must authenticate source/binding/collection receipts
and authorize execution. This module always returns decision=None and emits no
parameter buffer, even when the specified two-RN continuation ranks are proved.
"""
from collections import Counter
from fractions import Fraction as F

import adapter_io as aio
import adapter_join as join
import antichain_exact as ae
import events
import saved
from source_graph import need

MAX_CUMULATIVE_WORLD_EVENT_ITEMS = 524288
MAX_CURVE_CELLS = 1387


def decode_pooled_baseline(raw, counts):
    record = aio.document(raw)
    need(type(record) is dict and set(record) == {"joint_pmf", "metrics", "eta_fixed_before_any_local_selection"}
         and record["eta_fixed_before_any_local_selection"] is True, "SAVED_POOLED_BASELINE_SCHEMA")
    pmf = ae.rows_pmf(record["joint_pmf"], ae.POOL_BITS, ae.MAX_POOL_ATOMS)
    expected = {"mean", "calls", "hinge", "eta", "risk", "J", "tail_mass_strict", "tail_mass_weak"}
    need(type(record["metrics"]) is dict and set(record["metrics"]) == expected, "SAVED_METRIC_FIELDS")
    metrics = {k: aio.rational_text(v, ae.POOL_BITS) for k, v in record["metrics"].items()}
    need(metrics["J"] == metrics["mean"] - metrics["risk"] / 4 - metrics["calls"] / 100
         and metrics["risk"] == metrics["eta"] + 20 * metrics["hinge"]
         and 0 <= metrics["tail_mass_strict"] <= F(1, 20) <= metrics["tail_mass_weak"] <= 1,
         "SAVED_METRIC_INTERNAL_IDENTITIES")
    counts["saved_pooled_baselines_decoded"] += 1
    return pmf, metrics


def validate_global_join(summary, rows, aliases, ticks, actions, thresholds, unique, unproved):
    need(rows == aliases == 1386 and tuple(ticks[i] for i in range(7)) == aio.EXPECTED_TICKS,
         "COMPLETE_1386_CAPTURED_POSITIVE_SUPPORT")
    ticks_record = summary["positive_rows_by_tick"]
    need(type(ticks_record) is list and len(ticks_record) == 7
         and all(type(x) is int for x in ticks_record), "STRICT_TICK_COUNT_TYPES")
    source_actions = summary.get("original_action_counts")
    need(type(source_actions) is dict and all(type(k) is str and type(v) is int for k, v in source_actions.items())
         and source_actions == {str(a): n for a, n in sorted(actions.items())}, "ALL_SAVED_ORIGINAL_ACTION_COUNTS")
    need(type(summary.get("positive_continuation_thresholds")) is int
         and summary["positive_continuation_thresholds"] == thresholds
         and type(summary.get("unique_positive_thresholds")) is int
         and summary["unique_positive_thresholds"] == len(unique), "ALL_THRESHOLD_COUNT_IDENTITIES")
    source_unproved = summary["unproved_rank_rows"]
    need(type(source_unproved) is list
         and all(type(r) is dict and set(r) == {"world", "physical_id"}
                 and type(r["world"]) is str and type(r["physical_id"]) is int for r in source_unproved)
         and source_unproved == unproved
         and summary["all_old_support_continuation_ranks_proved"] is (not unproved),
         "GLOBAL_RANK_PROOF_IS_COMPLETE_OR_PROJECTED")


def run(inputs, binding_raw, origins_raw, counts, state):
    """Return full curve and signed events; do not materialize executable weights.

    counts and state are caller-owned mutable ledgers for any failing prefix.
    All input bytes used after verification come from one immutable snapshot.
    """
    need(type(counts) is Counter and type(state) is dict and not counts and not state,
         "FRESH_CALLER_FAILURE_LEDGERS")
    state.update(phase="same_byte_input_validation", world=None, completed_worlds=0,
                 result_available=False, decision=None)
    raw, binding, origins = aio.verify_inputs(inputs, binding_raw, origins_raw, counts)
    summary, row_manifest = aio.package_contract(raw, binding, origins, counts)
    maximum = summary["maximum_parameter_word"]
    expected_pool, expected_metrics = decode_pooled_baseline(raw["POOLED_BASELINE.json"], counts)
    pool, world_events, world_records = {}, [], []
    rows_total = aliases_total = threshold_total = event_items = 0
    ticks, actions, unique, unproved = Counter(), Counter(), set(), []
    for world in aio.WORLDS:
        state.update(phase="restore_graph_and_join", world=world)
        graph = aio.graph_from_three(raw[f"worlds/{world}.json.gz"],
                                    raw[f"worlds/{world}.fees.json"],
                                    raw[f"actions/{world}.e6_actions.npy"], counts)
        baseline, occupancy = saved.baseline(graph, raw[f"baseline/{world}.json"], world, counts)
        records = aio.row_records(raw[f"thresholds/{world}.jsonl.gz"],
                                 row_manifest[f"rows/{world}.jsonl.gz"], counts)
        attached = join.join_world(graph, occupancy, records, world, maximum, counts)
        rows_total += attached["positive_physical_rows"]
        aliases_total += attached["positive_augmented_nodes"]
        ticks.update(attached["by_tick"])
        actions.update(attached["actions"])
        threshold_total += len(attached["thresholds"])
        unique.update(attached["unique_positive_thresholds"])
        unproved.extend(attached["unproved"])
        state["phase"] = "ancestor_minimum_event_construction"
        completed = events.build_events(graph, baseline, occupancy, attached["thresholds"],
                                        attached["terminals"], maximum, counts)
        this_items = sum(len(menu) for menu in completed["events"].values())
        event_items += this_items
        need(event_items <= MAX_CUMULATIVE_WORLD_EVENT_ITEMS, "ALL_WORLD_EVENT_ITEM_STORAGE_CAP")
        # Discard temporary groups/interval lists after retaining exact signed events.
        world_events.append({"maximum_word": maximum, "events": completed["events"]})
        ae.add_equal_world(pool, baseline, len(aio.WORLDS), counts)
        world_records.append({"world": world, "physical_states": graph["n"],
            "complete_augmented_nodes": len(graph["keys"]),
            "positive_physical_rows": attached["positive_physical_rows"],
            "positive_augmented_nodes": attached["positive_augmented_nodes"],
            "continuation_threshold_assignments": len(attached["thresholds"]),
            "rank_unproved": attached["unproved"], "event_endpoints": len(completed["events"]),
            "net_event_items": this_items, "ancestor_groups": completed["ancestor_group_count"],
            "terminal_intervals": len(completed["intervals"]),
            "baseline_occupancy_and_root_PMF_verified": True})
        state["completed_worlds"] += 1
    state.update(phase="complete_pool_and_curve", world=None)
    validate_global_join(summary, rows_total, aliases_total, ticks, actions,
                         threshold_total, unique, unproved)
    need(pool == expected_pool, "EQUAL_128_WORLD_POOL_VS_ORIGINAL_SAVED_PMF")
    counts["pooled_baseline_exact_distribution_checks"] += 1
    pooled_events = events.pool_events(tuple(world_events), len(aio.WORLDS), maximum, counts)
    need(len(pooled_events) <= MAX_CURVE_CELLS + 1, "FIXED_GLOBAL_EVENT_ENDPOINT_CAP")
    curve = events.scan_events(pooled_events, maximum, expected_pool, counts, bits=ae.POOL_BITS)
    need(len(curve) == len(pooled_events) - 1 <= MAX_CURVE_CELLS, "ALL_CURVE_CELLS_RETAINED")
    need(all(curve[0][k] == expected_metrics[k] for k in ("mean", "risk", "calls", "J")),
         "EVENT_ZERO_METRICS_VS_ORIGINAL_SAVED_POOLED_METRICS")
    counts["pooled_baseline_saved_metric_checks"] += 1
    selection = join.select_research_interval(curve, maximum, not unproved, counts)
    need(selection["metrics"]["J"] >= expected_metrics["J"], "BASELINE_ZERO_IS_IN_RESEARCH_MENU")
    state["phase"] = "same_byte_inputs_after"
    for name in sorted(aio.INPUT_NAMES):
        need(aio.pin(raw[name]) == binding["files"][name], "SAME_BYTE_INPUT_AFTER:" + name)
        counts["same_byte_inputs_verified_after"] += 1
    need(aio.pin(origins_raw) == aio.ORIGINS_PIN and aio.canonical(aio.document(binding_raw)) == aio.canonical(binding),
         "IMMUTABLE_CONTROL_BYTES_AFTER")
    need(counts["complete_graphs_restored"] == counts["world_threshold_joins_completed"]
         == counts["event_graphs_completed"] == 128
         and counts["same_byte_inputs_verified_before"] == counts["same_byte_inputs_verified_after"] == 644,
         "COMPLETE_PREDECLARED_COMPONENT_WORK")
    result = {"schema": "hepta.e6.saved-train-event-adapter.result.v1",
        "arithmetic_passed": True, "worlds": 128, "physical_rows": rows_total,
        "positive_augmented_nodes": aliases_total,
        "parameter_last_word": maximum, "parameter_last_word_hex": f"{maximum:016x}",
        "curve_cells": len(curve), "all_intervals_retained": True,
        "scope": selection["scope"], "rank_unproved_rows": unproved,
        "baseline_metrics": expected_metrics, "research_selection": selection,
        "input_binding": aio.pin(binding_raw), "known_origins": aio.ORIGINS_PIN,
        "source_threshold_result": aio.pin(raw["THRESHOLD_RESULT.json"]),
        "provenance_references": binding["provenance_references"],
        "trusted_terminals_authenticated_by_component": False,
        "outer_source_and_filesystem_after_gate_required": True,
        "new_worlds": 0, "new_model_or_Actor_forwards": 0, "new_RN_or_threshold_calls": 0,
        "new_Core_calls": 0, "new_native_calls": 0, "new_fit_calls": 0, "TEST_queries": 0,
        "new_independent_root_forward_calls": 0, "new_suffix_DP_calls": 0,
        "event_derived_pooled_policy_intervals_evaluated": len(curve),
        "parameter_writes": 0, "executable_candidate": None,
        "actual_NumPy_candidate_equivalence": False, "quality_evaluated": False,
        "production_eligible": False, "adoption_authorized": False, "decision": None}
    state.update(phase="component_complete_pending_outer_after", result_available=True)
    return {"summary": result, "world_records": tuple(world_records), "world_events": tuple(world_events),
            "pooled_events": pooled_events, "curve": curve, "counts": dict(counts)}

