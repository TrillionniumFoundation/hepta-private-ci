"""Consume the already completed necessary outer; no backup, DP, or value parsing."""
from io_support import need, parse_unique, checked_file
from provenance_binding import same_pin, REQUIRED_ROLES
from catalog_binding import CASE, N, WORLD_SHA, R3_SHA, DOMAIN as INNER_DOMAIN, LAWS

OUTER_KEY = "wsp601614-old33-319-necessary-outer-20261221-v1"
OUTER_DOMAIN = "b0f6b993bcf1fceecbc3a998ea7d91e96f289f5d0086c2ebb2109036f65386bb"
OUTER_LAWS = {"independent": "52918f347b972cdbdddeed6c64e9996f48e03eaf5b98dd2de263d3e5f7901c82",
              "learned": "672b91161a139fd46905f6ee38740a4e3ba4c42c3fd952817e9cba77cb33a739"}
ADDITIONAL = ("original49_manifest", "outer_handoff", "outer_necessary_actions", "outer_entry",
              "outer_input_binding", "outer_output_manifest", "outer_process", "outer_protocol",
              "outer_result", "outer_state_page_index")
HANDOFF_ROLES = {"necessary_actions": "outer_necessary_actions", "outer_entry": "outer_entry",
                 "outer_input_binding": "outer_input_binding", "outer_output_manifest": "outer_output_manifest",
                 "outer_process": "outer_process", "outer_protocol": "outer_protocol",
                 "outer_result": "outer_result", "outer_state_page_index": "outer_state_page_index",
                 "original_world": "world_gzip", "previous_common_safe_actions": "catalog_common",
                 "original_R3_values_independent": "catalog_reference_values_independent",
                 "original_R3_values_learned": "catalog_reference_values_learned"}
OUTPUTS = {"NECESSARY_ACTION_SETS.json": "outer_necessary_actions",
           "INPUT_DOMAIN_BINDING.json": "outer_input_binding", "RESULT.json": "outer_result",
           "STATE_PAGE_INDEX.json": "outer_state_page_index"}
UPSTREAM_INPUTS = {"old33_08_train_07_WORLD_RAW.json.gz": "world_gzip",
    "reference_r3_ACTIONS.u8": "catalog_reference_actions",
    "reference_r3_independent_VALUES.json.gz": "catalog_reference_values_independent",
    "reference_r3_learned_VALUES.json.gz": "catalog_reference_values_learned",
    "CATALOG_COMMON_SAFE_ACTIONS.json": "catalog_common",
    "CATALOG_BASELINE_INDEPENDENT.json": "catalog_baseline_independent",
    "CATALOG_BASELINE_LEARNED.json": "catalog_baseline_learned",
    "CATALOG_INPUT_DOMAIN_BINDING.json": "catalog_input_domain",
    "CATALOG_OUTPUT_MANIFEST.json": "catalog_manifest", "CATALOG_RESULT.json": "catalog_result",
    "CATALOG_PROCESS_RECEIPT.json": "catalog_process", "CATALOG_ENTRY_RECEIPT.json": "catalog_entry"}


def bind_outer(protocol, blobs, inner, masks, counters):
    pins = protocol["inputs"]
    need(set(pins) == set(REQUIRED_ROLES) | set(ADDITIONAL) and len(pins) == 59,
         "complete new59 input namespace")
    for role in ADDITIONAL:
        blobs[role] = checked_file(pins[role])
        counters["data_files_pinned"] += 1
        counters["data_bytes_pinned"] += len(blobs[role])
    obj = lambda role: parse_unique(blobs[role])
    original49 = obj("original49_manifest")
    need(original49["input_roles"] == 49 and original49["total_uncompressed_bytes"] == 3542128
         and set(original49["roles"]) == set(REQUIRED_ROLES), "original unchanged49 manifest")
    for role in REQUIRED_ROLES:
        same_pin(original49["roles"][role], pins[role], "original49 " + role)
    need(sum(pins[r]["bytes"] for r in REQUIRED_ROLES) == 3542128
         and sum(p["bytes"] for p in pins.values()) == 3645400, "frozen exact input byte accounting")
    h, result, entry, process = (obj(r) for r in ("outer_handoff", "outer_result", "outer_entry", "outer_process"))
    manifest, binding, original_protocol = (obj(r) for r in ("outer_output_manifest", "outer_input_binding", "outer_protocol"))
    index, actions = obj("outer_state_page_index"), obj("outer_necessary_actions")
    need(h["schema"] == "hepta.necessary-action-outer.qualified-private-handoff.v1"
         and h["actual_qualification_passed"] is True and h["scientific_key"] == OUTER_KEY
         and h["case_id"] == CASE and h["states"] == N and h["root"] == 0
         and h["domain_kind"] == "fixed_law_all_legal_action_floor_necessary_outer"
         and h["domain_digest"] == OUTER_DOMAIN and h["world_sha256"] == WORLD_SHA
         and h["source_law_identities"] == LAWS and h["outer_law_identities"] == OUTER_LAWS
         and h["prior_inner_members"] == 403 and h["retained_members"] == 406
         and h["all_state_R3_floor_necessary_envelope_only"] is True
         and h["nonempty_does_not_prove_common_policy_or_checkpoint"] is True,
         "actual qualified outer and its limited necessity scope")
    need(set(h["roles"]) == set(HANDOFF_ROLES), "complete outer handoff roles")
    for name, role in HANDOFF_ROLES.items():
        same_pin(h["roles"][name], pins[role], "outer handoff " + name)
    for value in (result, entry, process, original_protocol):
        need(value["scientific_key"] == OUTER_KEY, "one completed outer execution")
    need(process["overall_passed"] is True and process["worker_passed"] is True
         and process["child_returncode"] == 0 and process["entry_exit_code"] == 0
         and process["child_timeout"] is False and process["unknown_launch_outcome"] is False
         and process["launch_error"] is None and process["Popen_attempts"] == 1
         and process["source_and_input_ending_readback"] is True
         and process["entry_ending_guards_passed"] is True, "original independent outer parent terminal")
    need(entry["worker_started"] is True and entry["worker_completed"] is True
         and entry["worker_passed"] is True and entry["ending_guards_passed"] is True
         and entry["exit_code"] == 0 and entry["error"] is None
         and entry["audit"]["denial_count"] == 0 and entry["audit"]["denials"] == []
         and entry["profile_before"] == entry["profile_after"], "original outer entry end guards")
    need(process["protocol_sha256"] == entry["protocol_sha256"] == pins["outer_protocol"]["sha256"],
         "actual outer protocol identity")
    need(result["worker_passed"] is True and result["complete_full_graph"] is True
         and result["completed_state_records"] == result["states"] == result["states_with_upper"] == N
         and result["case_id"] == CASE and result["root"] == 0 and result["domain_digest"] == OUTER_DOMAIN
         and result["invariant_failure_count"] == 0 and result["first_empty_state"] is None
         and result["status"] == "NECESSARY_OUTER_COMPLETE_WITH_BASELINE_AND_INNER_RETAINED"
         and result["known_reference_feasible_from_completed_originals"] is True
         and result["head_Actor_native_model_calls"] == result["parameter_queries"] == 0
         and result["policy_BFS_calls"] == result["original_evaluate_calls"] == 0,
         "complete previous outer result, not new floor work")
    counts = result["budget"]["counts"]
    need(counts["retained_actions"] == 406 and counts["prior_safe_members_validated"] == 403
         and counts["state_records_completed"] == N, "original completed outer counts")
    mm = {r["path"]: r for r in manifest["files"]}
    need(len(mm) == len(manifest["files"]) == 15, "unique complete prior outer output namespace")
    for name, role in OUTPUTS.items():
        same_pin(mm[name], pins[role], "outer completed manifest " + name)
    need(index["rows"] == N and index["complete_full_graph"] is True
         and index["direction"] == "strict_reverse_topological"
         and index["every_completed_state_contains_all_laws_and_all_original_legal_actions"] is True
         and index["pages"] == result["state_pages"] and len(index["pages"]) == 10,
         "stored complete page index without reopening value arithmetic")
    need([r["state"] for r in index["state_locations"]] == list(range(N-1, -1, -1)),
         "all319 original completed state record locations")
    for page in index["pages"]:
        same_pin(mm[page["pin"]["path"]], page["pin"], "outer page identity")
    need(binding["domain_digest"] == OUTER_DOMAIN and binding["source_catalog_domain_digest"] == INNER_DOMAIN
         and binding["world_sha256"] == WORLD_SHA and binding["source_law_identities"] == LAWS
         and binding["floors"] == "ORIGINAL_FULL_R3_VALUES"
         and binding["initial_actions"] == "ALL_TRUE_ORIGINAL_MASK_ENTRIES"
         and binding["qualified_inner_used_as_A0"] is False
         and binding["qualified_reference"]["original_R3_model_label"] == R3_SHA,
         "outer uses original R3 floor and all legal actions")
    for name, role in UPSTREAM_INPUTS.items():
        same_pin(binding["inputs"][name], pins[role], "outer original input " + name)
        same_pin(original_protocol["inputs"][name], pins[role], "outer frozen input " + name)
    need(actions["qualified"] is True and actions["case_id"] == CASE and actions["states"] == N
         and actions["root"] == 0 and actions["domain_digest"] == OUTER_DOMAIN
         and actions["world_sha256"] == WORLD_SHA and actions["source_law_identities"] == LAWS
         and actions["outer_law_identities"] == OUTER_LAWS
         and actions["actions_are_sufficiently_safe"] is False
         and actions["new_policy_or_candidate_selected"] is False
         and actions["nonempty_proves_common_policy_feasibility"] is False
         and actions["parameter_family_or_Actor_qualified"] is False,
         "full fixed necessary action sets, not a sufficient safe set")
    for law in LAWS:
        same_pin(actions["floor_input_pins"]["reference_r3_" + law + "_VALUES.json.gz"],
                 pins["catalog_reference_values_" + law], "outer original R3 floor")
    need(len(actions["rows"]) == len(inner) == len(masks) == N, "complete state axes")
    outer, extras = [], []
    for s, row in enumerate(actions["rows"]):
        allowed = row["actions"]
        need(row["state"] == s and type(allowed) is list and allowed
             and allowed == sorted(set(allowed)) and all(type(a) is int and 0 <= a < 6
             and (masks[s] & (1 << a)) for a in allowed) and set(inner[s]) <= set(allowed),
             "outer legality, row order, and full inner containment")
        outer.append(tuple(allowed))
        extras.extend({"state": s, "action": a} for a in allowed if a not in inner[s])
        counters["outer_saved_action_set_rows_bound"] += 1
        counters["outer_saved_members_bound"] += len(allowed)
    need(sum(map(len, inner)) == 403 and sum(map(len, outer)) == 406
         and extras == [{"state": 24, "action": 1}, {"state": 33, "action": 1}, {"state": 37, "action": 1}]
         and sorted(h["extra_members"], key=lambda r: (r["state"], r["action"])) == extras,
         "actual fixed403 versus406 members; no new choice")
    return outer, {"key": OUTER_KEY, "domain_digest": OUTER_DOMAIN, "source_catalog_domain_digest": INNER_DOMAIN,
        "input_roles": 59, "input_bytes": 3645400, "inner_members": 403, "outer_members": 406,
        "extra_members": extras, "source_law_identities": LAWS, "outer_law_identities": OUTER_LAWS,
        "complete319_saved_action_sets_bound": True, "outer_value_pages_recomputed": False,
        "outer_value_page_bodies_reread": False, "original_whole_qualification_inherited_from_pinned_completed_chain": True,
        "R3_floor_replaced_with_e6": False, "new_backup_or_DP_or_BFS": 0,
        "outer_nonempty_implies_value_feasibility": False}
