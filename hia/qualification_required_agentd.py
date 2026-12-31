"""Additional Agentd inventory obligations for the explicit 68-source successor.

This only admits compiled/selected identities. It does not execute tests or
transfer qualification from the standalone source revisions.
"""

SCHEMA = "hepta.integration68.required-agentd-cases.v3"
UNIT_BINARY = "codex-hepta-agentd"
CAPTURE_BINARY = "codex-hepta-agentd::native_retrieval_terminal_capture_durable"
ORIGINAL_CAPTURE = (CAPTURE_BINARY, "retrieval_v2_uses_real_started_owner_and_cold_query_without_replaying_v1")
PRODUCT_LOOP = (CAPTURE_BINARY, "candidate_loop::actual_retrieval_output_to_acknowledged_learning_and_next_candidate_without_replay")
EVALUATED_PRODUCT_LOOP = (CAPTURE_BINARY, "evaluated_candidate_loop::publicly_evaluated_ranker_reaches_context_output_learning_and_next_candidate")
MODEL_ORDER = (UNIT_BINARY, "cognitive_ranker::tests::loaded_model_preserves_negative_values_and_original_order_for_ties")
ACK_CLOCK_BOUNDARY = (UNIT_BINARY, "cognitive_context::core::tests::hnmf::acknowledgment::manual_monotonic_clock_preserves_the_original_one_second_ack_boundary")
CONTROL_SHUTDOWN = (UNIT_BINARY, "control::connection_shutdown_tests::shutdown_joins_an_admitted_connection_and_releases_its_state")
NATIVE_ORDER = tuple((UNIT_BINARY, "cognitive_ranker::learned_order_native::tests::" + name) for name in (
    "native_order_preserves_signed_extremes_and_stable_ties",
    "native_order_accepts_empty_and_maximum_original_profile",
    "native_order_rejects_excess_or_nonoriginal_indices",
    "native_reply_requires_exact_length_version_and_count",
    "native_reply_rejects_duplicates_and_full_width_out_of_range_indices",
))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identities(rows, label):
    require(isinstance(rows, list), label + " must be a complete identity list")
    require(all(isinstance(row, (list, tuple)) and len(row) == 2
                and all(isinstance(value, str) and value for value in row) for row in rows),
            label + " contains an invalid identity")
    found = set(map(tuple, rows))
    require(len(found) == len(rows), label + " contains duplicate identities")
    return found


def admit_successor_cases(plan, native):
    require(type(native) is bool, "native mode must be explicit")
    profiles = plan["profiles"]
    require(set(profiles) == {"production", "read-only", "qualification"},
            "the original three Agentd profiles are required")
    compiled, selected = {}, {}
    for name, profile in profiles.items():
        compiled[name] = identities(profile["compiled_test_ids"], name + " compiled")
        selected[name] = identities(profile["selected_test_ids"], name + " selected")
        require(selected[name] <= compiled[name], "selection contains an uncompiled identity")
    required = {ORIGINAL_CAPTURE, PRODUCT_LOOP, EVALUATED_PRODUCT_LOOP, MODEL_ORDER,
                ACK_CLOCK_BOUNDARY, CONTROL_SHUTDOWN}
    if native:
        required.update(NATIVE_ORDER)
    else:
        require(not set(NATIVE_ORDER).intersection(set.union(*compiled.values())),
                "native-only learned-order tests appeared in the default compilation")
    require(required <= selected["production"],
            "a required product-loop or learned-order case is absent from production")
    for name in ("read-only", "qualification"):
        require(not required.intersection(selected[name]),
                "a production-only successor case changed the original profile selection")
    return {
        "schema": SCHEMA,
        "native": native,
        "required_production_test_ids": [list(row) for row in sorted(required)],
        "original_capture_retained": True,
        "original_profile_filters_preserved": True,
        "current_dynamic_inventory_admitted": True,
        "behavioral_tests_executed_by_this_helper": False,
        "historical_qualification_transferred": False,
    }
