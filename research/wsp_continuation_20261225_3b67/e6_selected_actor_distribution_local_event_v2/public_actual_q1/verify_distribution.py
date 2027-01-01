"""Independent forward-flow check of one already selected full-Actor policy.

The caller authenticates all original source, input and terminal receipts before
calling this pure component. No model, threshold search or policy selection is
performed here. The actual Actor action records, not parameter thresholds,
determine every override used by the independent graph traversal.
"""
from collections import Counter
from fractions import Fraction as F

import adapter_io as aio
import antichain_exact as ae
from source_graph import need

WORLDS = tuple(f"{i:04}" for i in range(128))
MAXIMUM = 1026 << 52
ACTOR_KEYS = {
    "world", "physical_id", "tick", "legal", "parent_action", "candidate_action",
    "event_predicted_action", "threshold_word", "parameter_word", "state_identity",
    "public_identity", "parent4_actual_f64le_hex", "candidate4_actual_f64le_hex",
    "candidate4_reference_f64le_hex", "parent_q6_f64le_hex", "candidate_q6_f64le_hex",
    "four_word_parent_and_candidate_gates", "six_action_tie_and_mask_gates",
    "actual_continuation_prefix_preserved", "hidden_not_separately_extracted",
    "decision", "adoption_authorized",
}


def world_event_pmfs(records, parameter_word, counts):
    """Sum retained signed events; validate the complete original wire stream."""
    need(type(parameter_word) is int and 0 <= parameter_word <= MAXIMUM,
         "FIXED_SELECTED_PARAMETER_WORD")
    result = {}
    current_world, last_word, remaining = None, -1, 0
    current, batch_mass, previous_atom = {}, F(), None
    endpoint_word = None
    total_items = 0

    def end_batch():
        if endpoint_word is None:
            return
        need(remaining == 0, "COMPLETE_EVENT_TERM_COUNT")
        expected = F(1) if endpoint_word == 0 else F(-1) if endpoint_word == MAXIMUM + 1 else F()
        need(batch_mass == expected, "ORIGINAL_EVENT_BATCH_MASS")

    for row in records:
        need(type(row) is dict and row.get("world") in WORLDS,
             "EVENT_WORLD_IDENTITY")
        world = row["world"]
        if row.get("kind") == "endpoint":
            end_batch()
            need(set(row) == {"kind", "world", "parameter_word", "parameter_word_hex", "term_count"},
                 "EXACT_WORLD_EVENT_ENDPOINT_SCHEMA")
            word, terms = row["parameter_word"], row["term_count"]
            need(type(word) is int and 0 <= word <= MAXIMUM + 1
                 and row["parameter_word_hex"] == f"{word:016x}"
                 and type(terms) is int and 0 <= terms <= 65536,
                 "BOUNDED_EVENT_ENDPOINT")
            if world != current_world:
                if current_world is not None:
                    need(last_word == MAXIMUM + 1, "WORLD_EVENT_FINAL_SENTINEL")
                    result[current_world] = ae.checked_pmf(current)
                need(world == WORLDS[len(result)] and word == 0,
                     "ORDERED_COMPLETE_WORLD_EVENT_AXIS")
                current_world, current, last_word = world, {}, -1
            need(word > last_word, "STRICT_EVENT_PARAMETER_ORDER")
            last_word = endpoint_word = word
            remaining, batch_mass, previous_atom = terms, F(), None
            counts["retained_world_event_endpoints_validated"] += 1
        else:
            need(row.get("kind") == "delta" and set(row) == {
                "kind", "world", "parameter_word", "reward", "calls", "mass_change"},
                 "EXACT_WORLD_EVENT_DELTA_SCHEMA")
            need(world == current_world and remaining > 0
                 and type(row["parameter_word"]) is int and row["parameter_word"] == endpoint_word,
                 "EVENT_DELTA_BELONGS_TO_CURRENT_BATCH")
            reward = aio.rational_object(row["reward"], ae.LOCAL_BITS)
            mass = aio.rational_object(row["mass_change"], ae.LOCAL_BITS)
            calls = row["calls"]
            need(-3 <= reward <= 1 and type(calls) is int and 1 <= calls <= 7
                 and mass != 0 and -1 <= mass <= 1, "EVENT_DELTA_DOMAIN")
            atom = reward, calls
            need(previous_atom is None or previous_atom < atom, "SORTED_UNIQUE_EVENT_ATOMS")
            previous_atom = atom
            batch_mass = ae.bounded(batch_mass + mass)
            if endpoint_word <= parameter_word:
                ae.accumulate(current, atom, mass, counts, "retained_event_selected")
            remaining -= 1
            total_items += 1
            need(total_items <= 524288, "ORIGINAL_WORLD_EVENT_ITEM_CAP")
            counts["retained_world_event_terms_validated"] += 1
    end_batch()
    need(current_world == WORLDS[-1] and last_word == MAXIMUM + 1,
         "COMPLETE_128_WORLD_EVENT_END")
    result[current_world] = ae.checked_pmf(current)
    need(tuple(result) == WORLDS, "EXACT_128_EVENT_DISTRIBUTIONS")
    return result


def baseline_occupancy(graph, raw, world, counts):
    record = aio.document(raw)
    need(type(record) is dict and set(record) == {
        "world", "physical_states", "augmented_states", "root_joint_pmf", "positive_occupancy"}
         and record["world"] == world and record["physical_states"] == graph["n"]
         and record["augmented_states"] == len(graph["keys"]), "ORIGINAL_BASELINE_AXES")
    ae.rows_pmf(record["root_joint_pmf"])
    positive, previous = {}, -1
    for row in record["positive_occupancy"]:
        need(type(row) is list and len(row) == 2 and type(row[0]) is int
             and previous < row[0] < len(graph["keys"]), "ORDERED_BASELINE_OCCUPANCY")
        k, text = row
        mass = aio.rational_text(text)
        need(0 < mass <= 1, "POSITIVE_BASELINE_OCCUPANCY")
        positive[k] = mass
        previous = k
    need(positive.get(0) == 1, "BASELINE_ROOT_UNIT_MASS")
    counts["retained_baseline_supports_read"] += 1
    return positive


def actual_choices(graph, positive, rows, world, parameter_word, counts):
    by_physical = {}
    for k in positive:
        by_physical.setdefault(graph["keys"][k][0], []).append(k)
    need(type(rows) is list and len(rows) == len(by_physical) and rows,
         "ALL_ORIGINAL_POSITIVE_ACTOR_ROWS")
    choices = {}
    for physical, row in zip(sorted(by_physical), rows):
        need(type(row) is dict and set(row) == ACTOR_KEYS and row["world"] == world
             and type(row["physical_id"]) is int and row["physical_id"] == physical
             and type(row["tick"]) is int and row["tick"] == graph["ticks"][physical],
             "ORIGINAL_ACTOR_ROW_AXIS")
        legal = [a for a, yes in enumerate(graph["masks"][physical]) if yes]
        need(row["legal"] == legal and all(type(a) is int for a in row["legal"]),
             "FULL_ACTOR_LEGAL_ACTION_AXIS")
        old, new = row["parent_action"], row["candidate_action"]
        need(type(old) is int and old == graph["actions"][physical]
             and type(new) is int and new in legal and (new == old or new in (0, 4, 5))
             and row["event_predicted_action"] == new
             and type(row["parameter_word"]) is int and row["parameter_word"] == parameter_word,
             "ACTUAL_FULL_ACTOR_PREFIX_ACTION")
        need(row["four_word_parent_and_candidate_gates"] is True
             and row["six_action_tie_and_mask_gates"] is True
             and row["actual_continuation_prefix_preserved"] is True
             and row["decision"] is None and row["adoption_authorized"] is False,
             "COMPLETE_RESEARCH_ACTOR_RECORD")
        for k in by_physical[physical]:
            choices[k] = new
        counts["actual_Actor_action_rows_consumed"] += 1
        counts["actual_Actor_action_changes"] += int(old != new)
    return choices


def run(inputs, actor_rows, event_records, selected, counts, state, emit_world):
    """128 new root PMFs; no new model calls, fitting or choice of candidate."""
    expected = {f"worlds/{w}.{ext}" for w in WORLDS for ext in ("json.gz", "fees.json")}
    expected |= {f"actions/{w}.e6_actions.npy" for w in WORLDS}
    expected |= {f"baseline/{w}.json" for w in WORLDS}
    need(type(inputs) is dict and set(inputs) == expected
         and type(actor_rows) is dict and tuple(actor_rows) == WORLDS
         and type(counts) is Counter and not counts and type(state) is dict and not state,
         "FIXED_INPUT_SCOPE_AND_FRESH_COUNTERS")
    need(type(selected) is dict and type(selected["parameter_word"]) is int
         and type(selected["cell"]) is dict
         and selected["cell"]["word_start"] == selected["parameter_word"],
         "ONE_PRESELECTED_PARAMETER")
    parameter = selected["parameter_word"]
    state.update(phase="retained_event_reconstruction", completed_worlds=0, world=None)
    expected_pmfs = world_event_pmfs(event_records, parameter, counts)
    pool, world_reports = {}, []
    for world in WORLDS:
        state.update(phase="actual_action_forward", world=world)
        graph = aio.graph_from_three(inputs[f"worlds/{world}.json.gz"],
                                    inputs[f"worlds/{world}.fees.json"],
                                    inputs[f"actions/{world}.e6_actions.npy"], counts)
        positive = baseline_occupancy(graph, inputs[f"baseline/{world}.json"], world, counts)
        choices = actual_choices(graph, positive, actor_rows[world], world, parameter, counts)
        counts["independent_selected_root_forward_attempts"] += 1
        pmf, occupancy = ae.forward(graph, choices, counts, "actual_selected")
        counts["independent_selected_root_forward_returns"] += 1
        need(all(not mass or (k in positive and mass <= positive[k]) for k, mass in enumerate(occupancy)),
             "ACTUAL_PREFIX_OCCUPANCY_SUBMEASURE")
        need(pmf == expected_pmfs[world], "EXACT_ACTOR_ROOT_PMF_EQUALS_RETAINED_EVENTS")
        ae.add_equal_world(pool, pmf, 128, counts)
        record = {"world": world, "root_joint_pmf": ae.pmf_rows(pmf),
                  "event_distribution_equal": True, "prefix_occupancy_submeasure": True,
                  "positive_candidate_nodes": sum(mass > 0 for mass in occupancy)}
        emit_world(world, record)
        world_reports.append({k: v for k, v in record.items() if k != "root_joint_pmf"})
        state["completed_worlds"] += 1
    metrics = ae.tail_metrics(pool, counts, ae.POOL_BITS, ae.MAX_POOL_ATOMS)
    need(all(metrics[k] == selected["cell"][k] for k in ("mean", "risk", "calls", "J")),
         "EXACT_SELECTED_CURVE_METRICS_FROM_INDEPENDENT_ACTOR_FLOW")
    need(counts["independent_selected_root_forward_attempts"] == 128
         and counts["independent_selected_root_forward_returns"] == 128
         and counts["actual_Actor_action_rows_consumed"] == 1386,
         "FIXED_COMPLETE_CHECK_COUNTS")
    state.update(phase="completed_pending_outer_after", world=None)
    return {"schema": "hepta.e6.selected-actor-distribution.component.v1",
            "arithmetic_passed": True, "metrics": metrics, "pooled_joint_pmf": ae.pmf_rows(pool),
            "worlds": world_reports, "counts": dict(counts),
            "new_independent_root_forward_calls": 128, "new_model_calls": 0,
            "new_worlds": 0, "new_threshold_search_calls": 0, "new_fit_calls": 0,
            "new_TEST_queries": 0, "checkpoint_writes": 0, "decision": None,
            "production_eligible": False, "fresh_quality_evaluated": False}
