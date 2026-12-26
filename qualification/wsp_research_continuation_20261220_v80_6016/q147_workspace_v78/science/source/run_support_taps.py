"""SOURCE_ONLY worker body. No CLI, no import-time feature work, no executable request."""
from tap_exact import Exact, need, pack
from observable_taps import TAP_NAMES, prepare_public, evaluate_taps
from bind_support_taps import Bound, read_exact, strict_json, identity
from support_tap_response import compute_responses

def weight_from_original(obj, exact):
    value = obj["weight"]
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
         "same original exact weight schema")
    tokens = [value["numerator_hex"], value["denominator_hex"]]
    need(all(type(x) is str and x.startswith("0x") and 2 < len(x) <= 2050
             and all(c in "0123456789abcdef" for c in x[2:]) for x in tokens),
         "bounded positive hexadecimal saved weight")
    numerator, denominator = (int(x, 16) for x in tokens)
    need(numerator > 0 and denominator > 0, "strict positive saved support")
    q = exact.make(numerator, denominator, "saved_positive_weight_decodes", cap=8192)
    need(q.numerator == numerator and q.denominator == denominator,
         "saved normalized weight unchanged by parsing")
    return q

def run(manifest_pin, selection_pin, emit, checkpoint, count):
    """Future controlled entry supplies pinned file identities and bounded sink.

    Exceptions propagate to that entry; there is no retry or result-dependent branch.
    count and the sink are caller-owned so any failure keeps their actual prefix.
    """
    checkpoint("manifest_binding", 0)
    manifest = strict_json(read_exact(manifest_pin["path"], manifest_pin))
    need(identity(manifest["selection"]) == identity(selection_pin)
         and manifest["selection"]["path"] == selection_pin["path"],
         "manifest binds the exact metadata selection bytes/path")
    selection = strict_json(read_exact(selection_pin["path"], selection_pin))
    bound = Bound(manifest, selection, checkpoint, count)
    emit("BOUND_INPUT_IDENTITIES.json", {
        "manifest": manifest_pin, "selection": selection_pin,
        "input_files": 236, "input_bytes": 2825968,
        "retained_original_source_files": 8,
        "saved_obstruction_status": bound.independent["status"],
        "existing_adjoint_gap_rank_or_normalization_recomputed": False,
        "support_rows": 99, "member_states": 129, "worlds": 61,
        "case_state_selection_was_fixed_before_feature_evaluation": True,
    })
    exact = Exact(checkpoint, count)
    weights = [weight_from_original(w, exact) for w in bound.weight_objects]
    legal_rows = {}
    for row in bound.rows:
        for member in row["all_bound_members"]:
            legal_rows.setdefault((member["ordinal"], member["state"]), []).append(
                (row["target_or_witness"], row["opponent"]))
    features = {}
    for ordinal, record in bound.worlds.items():
        checkpoint("selected_world", ordinal)
        world = bound.world(ordinal)
        public = prepare_public(world["public"], exact, count)
        emit("PUBLIC_WORDS_%03d.json" % ordinal, {
            "ordinal": ordinal, "case_id": record["case_id"],
            "complete_world": identity(bound.pin(record["input_role"])),
            "source_words_binary64_hex": public["source_words"],
            "conversion": "original JSON numeric token to F64, independent integer word decode",
            "original_task_or_Actor_functions_called": 0,
        })
        for state_index in record["selected_states"]:
            checkpoint("selected_state", [ordinal, state_index])
            state, mask = world["states"][state_index], world["masks"][state_index]
            for target, opponent in legal_rows[(ordinal, state_index)]:
                need(mask[target] and mask[opponent], "both saved comparison actions legal")
            values = evaluate_taps(public, state, exact, count)
            key = (ordinal, state_index)
            need(key not in features, "each original state evaluated only once")
            features[key] = values
            history = [{name: item[name] for name in
                        ("source_tick", "observation_tick", "observation")}
                       for item in state["history"]]
            emit("STATE_%03d_%05d.json" % (ordinal, state_index), {
                "ordinal": ordinal, "case_id": record["case_id"], "state": state_index,
                "complete_world": identity(bound.pin(record["input_role"])),
                "source_fields": {"tick": state["tick"], "history": history,
                                  "pending": state["pending"], "broken": state["broken"]},
                "source_public_word_object": "PUBLIC_WORDS_%03d.json" % ordinal,
                "original_mask": mask,
                "features": {name: pack(q) for name, q in zip(TAP_NAMES, values)},
                "feature_definition_does_not_consume_case_id_state_id_or_target": True,
            })
            count["complete_state_objects_written"] = count.get(
                "complete_state_objects_written", 0)+1
        del world
    need(count.get("world_gzip_decodes") == count.get("world_JSON_parses") == 61
         and count.get("world_uncompressed_bytes") == 15414744
         and count.get("public_F64_words") == 427
         and count.get("selected_states_evaluated") == 129
         and count.get("tap_values") == 645
         and count.get("saved_positive_weight_decodes") == 99,
         "all fixed original states and public words completed")
    responses = compute_responses(bound.rows, weights, features, exact, count, emit)
    need(count["named_exact_operations"] <= 10834, "source-derived complete-path operation bound")
    emit("FEATURE_RESPONSE_SUMMARY.json", responses)
    return responses
