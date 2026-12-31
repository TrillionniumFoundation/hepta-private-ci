"""One fixed public-Arena sequence; all changed transitions still use original assemble."""
import sys
from handle_actual_common import (require, identity, canonical, call_api, compare,
    measure, parse_document, write_artifact)
from handle_actual_documents import state_shape, addition_projection, removal_projection

PLAN = (("forward", (0, 1, 2, 3, 2)), ("reverse", (3, 2, 1, 0)),
        ("withdrawal", (4, 1, 4)))
DUPLICATES = {("forward", 4), ("withdrawal", 1), ("withdrawal", 2)}
EXPECTED_API = {"open": 1, "admit_message": 5, "admit_state": 1, "apply": 12,
                "export": 10, "usage": 1, "close": 1}


def export(arena, handle, label, result):
    raw, row = call_api(result, "export", label,
                        lambda trace: arena.export_state_json(handle, trace=trace))
    require(type(raw) is bytes, "public export must return exact bytes")
    row["output_identity"] = identity(raw)
    return raw


def run_sequence(bundle, runtime, directory, result):
    require(len(bundle["message_bytes"]) == 5, "five unique message admissions")
    arena = None
    final_raw, checkpoints, states = {}, {}, {}
    result["transition_events"] = {}
    try:
        arena, _ = call_api(result, "open", "fixed_context",
                            lambda trace: runtime.open(bundle["context_bytes"], trace))
        messages = []
        for i, raw in enumerate(bundle["message_bytes"]):
            handle, _ = call_api(result, "admit_message", str(i),
                lambda trace, data=raw: arena.admit_message_json(data, trace=trace))
            messages.append(handle)
        initial, _ = call_api(result, "admit_state", "original_empty",
            lambda trace: arena.admit_state_json(bundle["initial_bytes"], trace=trace))
        initial_before = export(arena, initial, "initial_before", result)
        for branch, indices in PLAN:
            state = states["forward"] if branch == "withdrawal" else initial
            events = []
            result["transition_events"][branch] = events
            for offset, index in enumerate(indices):
                event = {"offset": offset, "message_index": index, "attempted": True,
                         "completed": False, "semantic_checks_completed": False}
                events.append(event)
                parent = state
                state, row = call_api(result, "apply", branch + ":" + str(offset),
                    lambda trace: arena.apply(parent, messages[index], trace=trace))
                event["completed"] = True
                duplicate = (branch, offset) in DUPLICATES
                legacy = row["trace"]["legacy_calls"]
                same = state is parent
                event.update(same_parent_handle=same, expected_duplicate=duplicate,
                             legacy_calls=len(legacy))
                require(same == duplicate, "fixed duplicate/new-State identity")
                if duplicate:
                    require(legacy == [] and row["trace"]["registry_committed"] is False,
                            "duplicate must have zero legacy reconstruction")
                else:
                    require(len(legacy) == 1 and legacy[0]["api"] == "assemble" and
                            legacy[0]["completed"] is True and
                            row["trace"]["registry_committed"] is True,
                            "changed transition must complete original assemble")
                event["semantic_checks_completed"] = True
                target = ("full" if (branch == "forward" and offset >= 3) or
                          (branch == "reverse" and offset == 3) else
                          "withdrawn" if branch == "withdrawal" else None)
                if target:
                    raw = export(arena, state, branch + ":" + str(offset), result)
                    checkpoints[(branch, offset)] = (target, raw)
                    event["state_identity"] = identity(raw)
            states[branch] = state
        initial_after = export(arena, initial, "initial_after", result)
        for branch in ("forward", "withdrawal"):
            final_raw[branch] = export(arena, states[branch], branch + "_final", result)

        labels = (("forward", 3), ("forward", 4), ("reverse", 3),
                  ("withdrawal", 0), ("withdrawal", 1), ("withdrawal", 2))
        for i, key in enumerate(labels):
            target, raw = checkpoints[key]
            def equal_state(t=target, data=raw, name=key):
                ok = (identity(data) == bundle["expected_identities"][t] and
                      data == bundle["expected"][t])
                if name in (("forward", 4), ("withdrawal", 2)):
                    final = final_raw[name[0]]
                    ok = ok and final == data and identity(final) == bundle["expected_identities"][t]
                return ok
            compare(result, "S" + str(i), "sealed_state_canonical_bytes_and_SHA", equal_state)
        compare(result, "C0", "canonical_State_bytes",
                lambda: checkpoints[("forward", 4)][1] == checkpoints[("reverse", 3)][1])
        compare(result, "C1", "initial_State_bytes",
                lambda: initial_before == initial_after == bundle["initial_bytes"])

        full = parse_document(final_raw["forward"], result, "exported_full", "export_observation")
        end = parse_document(final_raw["withdrawal"], result, "exported_withdrawn", "export_observation")
        state_shape(full, bundle["context"])
        state_shape(end, bundle["context"])
        for i in range(4):
            compare(result, "M" + str(i), "state_projection",
                lambda index=i: canonical(addition_projection(full, index)) ==
                                bundle["message_bytes"][index])
        compare(result, "M4", "state_projection",
                lambda: canonical(removal_projection(end)) == bundle["message_bytes"][4])
        usage, _ = call_api(result, "usage", "before_close", lambda trace: arena.usage(trace=trace))
        result["arena_usage"] = usage
        require(usage["states"] == 10 and usage["additions"] == 4 and usage["removals"] == 1 and
                usage["empty_registered"] is False, "observed retained-record counts")
        result["operation_sequence_completed"] = True
    finally:
        pending_error = sys.exc_info()[0] is not None
        if arena is not None:
            try:
                call_api(result, "close", "finally", lambda trace: arena.close(trace=trace))
            except BaseException as error:
                result["close_error"] = {"error_type": type(error).__name__, "error": str(error)}
                if not pending_error:
                    raise
    require(set(result["api_counts"]) == set(EXPECTED_API), "fixed API roster")
    for key, count in EXPECTED_API.items():
        require(result["api_counts"][key] == {"attempted": count, "completed": count},
                "fixed API count: " + key)
    require(len(result["comparisons"]) == 13 and
            all(x["completed"] and x["equal"] for x in result["comparisons"]),
            "thirteen named exact comparisons")
    result["all_exact_comparisons_passed"] = True
    result["final_states"] = {}
    for branch in ("forward", "withdrawal"):
        raw = final_raw[branch]
        artifact = write_artifact(directory, branch.upper() + "_STATE.private.json", raw, result)
        result["final_states"][branch] = {k: artifact[k] for k in ("bytes", "sha256")}
    rows = result["api_calls"]
    result["API_cost_by_family"] = {
        key: {"wall_seconds": sum(x["wall_seconds"] for x in rows if x["family"] == key),
              "cpu_seconds": sum(x["cpu_seconds"] for x in rows if x["family"] == key)}
        for key in EXPECTED_API}
    changes, duplicates = [], []
    for row in rows:
        if row["family"] != "apply":
            continue
        branch, number = row["label"].split(":")
        (duplicates if (branch, int(number)) in DUPLICATES else changes).append(row)
    result["apply_cost_by_semantics"] = {
        key: {"calls": len(values), "wall_seconds": sum(x["wall_seconds"] for x in values),
              "cpu_seconds": sum(x["cpu_seconds"] for x in values)}
        for key, values in (("changed_original_assemble", changes), ("same_parent_duplicate", duplicates))}
    result["historical_reference"] = {
        "prior_apply_cpu_seconds": 10.461276729, "prior_new_run": False,
        "scope": "one earlier strict-API run in its original environment; no repeated comparator; no binary-wire benefit included"}
    return result["final_states"]

