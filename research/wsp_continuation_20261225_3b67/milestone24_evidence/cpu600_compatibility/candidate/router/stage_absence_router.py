"""Normal reservation retirement; original science history stays unknown."""
import copy
import uuid
import hepta_compute_base as base
from stage_failure_evidence import PINS, SOURCE_ABIS, canonical, digest, ContinuationError
from stage_absence_contract import SCHEMA, HEX, verify_observation
import stage_phase_receipts as phases
import stage_cpu600_failure_v2 as cpu600


def need(ok, code):
    if not ok:
        raise base.RouterError(code)


def cpu600_call(function, *args):
    try:
        return function(*args)
    except ContinuationError as exc:
        raise base.RouterError(exc.code) from None


def receipt_schema(record):
    intent = record.get("intent", {})
    return (cpu600.RETIREMENT_SCHEMA if cpu600.is_selected(
        intent.get("colab_private_input_protocol")) else SCHEMA)


def original_request(record):
    need(type(record) is dict and record.get("provider") == "colab"
         and not record.get("adoption") and record.get("state") == "RECONCILIATION_REQUIRED"
         and record.get("adapter_job_id") and not record.get("outputs")
         and record.get("artifact_manifest") == {}, "PRIVATE_STAGE_ABSENCE_ORIGINAL_REQUEST_STATE")
    effects = record.get("effects")
    need(type(effects) is dict and set(effects) == {"allocate", "bind", "submit_local", "run"}
         and all(effects[k].get("status") == "confirmed" for k in ("allocate", "bind", "submit_local"))
         and effects["run"].get("status") == "unknown", "PRIVATE_STAGE_ABSENCE_ORIGINAL_EFFECTS")
    need(record.get("provision_key") == record.get("provider_request_id")
         and isinstance(record.get("provision_key"), str), "PRIVATE_STAGE_ABSENCE_PROVISION_IDENTITY")
    intent = record.get("intent", {})
    selected600 = cpu600.is_selected(intent.get("colab_private_input_protocol"))
    if selected600:
        expected_private = cpu600_call(cpu600.router_private_contract, record)
    else:
        need(intent.get("accelerator") == "cpu" and type(intent.get("timeout")) is int
             and intent["timeout"] == 60 and intent.get("private_input_manifest_sha256")
             and intent.get("colab_private_input_protocol", {}).get("protocol_sha256")
                 == PINS["colab_private_protocol.py"], "PRIVATE_STAGE_ABSENCE_ORIGINAL_PRIVATE_INTENT")
        expected_private = base.colab_private.router_contract(record)
    execution = record.get("private_input_execution")
    need(type(execution) is dict and execution.get("job_id") == record["adapter_job_id"]
         and execution.get("private_inputs") == expected_private,
         "PRIVATE_STAGE_ABSENCE_PRIVATE_CONTRACT_BINDING")
    receipts = record.get("receipts", {})
    allocation, bound = receipts.get("allocate", {}), receipts.get("bind", {})
    need(base.task_owned_colab_allocation(record, allocation)
         and allocation.get("endpoint") == execution.get("endpoint")
         and base.task_owned_colab_allocation(record, bound)
         and bound.get("phase") == "bound" and bound.get("owned_kernel") is True
         and type(bound.get("kernel_submit_attempts")) is int and bound["kernel_submit_attempts"] == 1
         and bound.get("kernel_id") == execution.get("kernel_id")
         and bound.get("endpoint") == execution.get("endpoint"), "PRIVATE_STAGE_ABSENCE_ORIGINAL_OWNERSHIP")
    if selected600:
        need(cpu600._same(bound.get("resource_contract"), cpu600.RESOURCE_CONTRACT)
             and bound.get("bound_resource_contract_sha256") == cpu600.RESOURCE_CONTRACT["sha256"],
             "PRIVATE_STAGE_ABSENCE_CPU600_BOUND_PROFILE")
    observed = receipts.get("observation", {})
    need(observed.get("state") == "unknown" and type(observed.get("submit_attempts")) is int
         and observed["submit_attempts"] == 1 and observed.get("cloud_execution_stopped") is False
         and all(observed.get(k) == execution.get(k) for k in (
             "job_id", "endpoint", "kernel_id", "session_id", "payload_sha256", "code_sha256")),
         "PRIVATE_STAGE_ABSENCE_ORIGINAL_OBSERVATION")
    return execution, bound


def original_receipt_source_family(scope, failure, private):
    """Choose only a whole source family already admitted by this release.

    The normal manager separately verifies the actual original job and files.
    Its retained proof cannot introduce arbitrary pins or mix source families.
    """
    need(type(failure) is dict and type(failure.get("binding")) is dict,
         "PRIVATE_STAGE_ABSENCE_SOURCE_FAMILY")
    if cpu600.is_selected(private):
        return cpu600_call(cpu600.receipt_source_pins, scope, failure, private)
    binding = failure["binding"]
    matched = []
    for pins in SOURCE_ABIS.values():
        capture = {"schema": phases.SCHEMA,
                   "adapter_source_sha256": pins["hepta_colab.py"],
                   "sink_source_sha256": pins["stage_phase_receipts.py"]}
        if (binding.get("capture_policy") == capture
                and scope.get("runner_sha256") == binding.get("runner_sha256") == pins["remote_runner.py"]
                and private.get("protocol_sha256") == binding.get("private_protocol_sha256")
                    == pins["colab_private_protocol.py"]):
            matched.append(pins)
    need(len(matched) == 1, "PRIVATE_STAGE_ABSENCE_SOURCE_FAMILY")
    return dict(matched[0])


def validate_receipt(record, response):
    execution, bound = original_request(record)
    schema = receipt_schema(record)
    need(type(response) is dict and set(response) == {
        "schema", "status", "key", "job_id", "retirement", "scientific_ledger_row_changed",
        "scientific_terminal_receipt_created", "remote_mutation_performed", "original_request_must_not_be_replayed"}
        and response["schema"] == schema and response["status"] == "RETIRED_PRE_SCIENCE_REMOTE_ABSENT"
        and response["key"] == record["provision_key"] and response["job_id"] == record["adapter_job_id"]
        and response["original_request_must_not_be_replayed"] is True
        and all(response[k] is False for k in (
            "scientific_ledger_row_changed", "scientific_terminal_receipt_created", "remote_mutation_performed")),
        "PRIVATE_STAGE_ABSENCE_MANAGER_RESPONSE")
    proof = response["retirement"]
    required = {"schema", "scope", "scope_sha256", "at", "original_manager_record_sha256",
                "original_manager_phase", "original_scientific_state", "source_bound_failure",
                "original_worker", "original_registered_release_resolution", "observations",
                "current_original_endpoint_absent", "atomic_provider_snapshot", "future_absence_proven",
                "historical_upload_partial_effects", "scientific_terminal_receipt_created",
                "scientific_success_claimed", "scientific_ledger_row_changed", "remote_mutation_performed",
                "original_request_must_not_be_replayed", "new_allocation_authority"}
    need(type(proof) is dict and set(proof) == required and proof["schema"] == schema,
         "PRIVATE_STAGE_ABSENCE_PROOF_SCHEMA")
    scope = proof["scope"]
    need(type(scope) is dict, "PRIVATE_STAGE_ABSENCE_SCOPE")
    try:
        need(str(uuid.UUID(scope.get("notebook_hash"))) == scope.get("notebook_hash"),
             "PRIVATE_STAGE_ABSENCE_NOTEBOOK_IDENTITY")
    except (ValueError, TypeError, AttributeError):
        raise base.RouterError("PRIVATE_STAGE_ABSENCE_NOTEBOOK_IDENTITY") from None
    private = execution["private_inputs"]
    pins = original_receipt_source_family(scope, proof["source_bound_failure"], private)
    expected = {"provision_key": record["provision_key"], "job_id": record["adapter_job_id"],
                "account_identity_sha256": record["account_identity_sha256"],
                "notebook_hash": scope["notebook_hash"], "endpoint": execution["endpoint"],
                "kernel_id": execution["kernel_id"], "session_id": execution["session_id"],
                "profile_sha256": bound["profile_hash"], "payload_sha256": execution["payload_sha256"],
                "code_sha256": record["intent"]["source_sha256"], "runner_sha256": pins["remote_runner.py"],
                "requested_spec": bound["actual_spec"], "private_contract_sha256": digest(canonical(private)),
                "router_binding": private["router_binding"],
                "original_phase_sha256": scope.get("original_phase_sha256")}
    need(scope == expected and execution["code_sha256"] == expected["code_sha256"]
         and proof["scope_sha256"] == digest(canonical(expected))
         and isinstance(scope["original_phase_sha256"], str) and HEX.fullmatch(scope["original_phase_sha256"])
         and isinstance(proof["original_manager_record_sha256"], str)
         and HEX.fullmatch(proof["original_manager_record_sha256"]), "PRIVATE_STAGE_ABSENCE_SCOPE_BINDING")
    need(proof["original_manager_phase"] == "bound" and proof["original_scientific_state"] == "unknown"
         and proof["current_original_endpoint_absent"] is True
         and proof["original_request_must_not_be_replayed"] is True
         and proof["historical_upload_partial_effects"] == "unchanged_unknown"
         and all(proof[k] is False for k in (
             "atomic_provider_snapshot", "future_absence_proven", "scientific_terminal_receipt_created",
             "scientific_success_claimed", "scientific_ledger_row_changed", "remote_mutation_performed",
             "new_allocation_authority")), "PRIVATE_STAGE_ABSENCE_SEMANTIC_CLAIMS")
    failure = proof["source_bound_failure"]
    binding = {"identity": {k: execution[k] for k in ("job_id", "endpoint", "kernel_id", "session_id")},
               **{k: expected[k] for k in ("payload_sha256", "profile_sha256", "code_sha256", "runner_sha256",
                                           "private_contract_sha256")},
               "private_protocol_sha256": pins.get("colab_private_cpu600.py", pins["colab_private_protocol.py"]),
               "capture_policy": {"schema": phases.SCHEMA, "adapter_source_sha256": pins["hepta_colab.py"],
                                  "sink_source_sha256": pins["stage_phase_receipts.py"]}}
    if schema == cpu600.RETIREMENT_SCHEMA:
        cpu600_call(cpu600.validate_public_failure, failure, binding)
        need(failure["phase_sha256"] == scope["original_phase_sha256"],
             "PRIVATE_STAGE_ABSENCE_SOURCE_BOUND_FAILURE")
    else:
        need(type(failure) is dict and set(failure) == {
            "schema", "binding", "phase_bytes", "phase_sha256", "phase_records", "last_record_sha256",
            "failure_phase", "failure", "scientific_wrapper_not_reached_by_original_invocation", "partial_upload_absence_inferred"}
            and failure["schema"] == "hepta-colab-source-bound-pre-science-failure-v1"
            and failure["binding"] == binding and failure["phase_sha256"] == scope["original_phase_sha256"]
            and type(failure["phase_bytes"]) is int and 0 < failure["phase_bytes"] <= phases.MAX_BYTES
            and type(failure["phase_records"]) is int and 24 <= failure["phase_records"] <= 128
            and failure["phase_records"] % 2 == 0 and failure["failure_phase"] == "first_archive_put"
            and isinstance(failure["last_record_sha256"], str) and HEX.fullmatch(failure["last_record_sha256"])
            and failure["scientific_wrapper_not_reached_by_original_invocation"] is True
            and failure["partial_upload_absence_inferred"] is False, "PRIVATE_STAGE_ABSENCE_SOURCE_BOUND_FAILURE")
        # Count parity is only a necessary shape check: the normal manager has
        # already checked the complete canonical chain and exact 24 + (4 or 2)*
        # retirement observation language. No phase log is inferred from this count.
    worker = proof["original_worker"]
    need(type(worker) is dict and type(worker.get("original_pid")) is int and worker["original_pid"] > 0
         and isinstance(worker.get("original_start_ticks"), str) and worker["original_start_ticks"].isdigit()
         and worker.get("observation") in {"PID_ABSENT_THIS_READ", "PID_REUSED_DIFFERENT_START_TICKS"},
         "PRIVATE_STAGE_ABSENCE_ORIGINAL_WORKER")
    release = proof["original_registered_release_resolution"]
    need(type(release) is dict and release.get("job_id") == expected["job_id"]
         and release.get("original_runner_sha256") == expected["runner_sha256"]
         and release.get("account_auth_protocol_sdk_identity_preserved") is True
         and release.get("registry_or_job_state_written") is False
         and release.get("original_runner_only_read_never_imported_or_executed") is True,
         "PRIVATE_STAGE_ABSENCE_ORIGINAL_RELEASE")
    observations = proof["observations"]
    need(type(observations) is list and len(observations) == 2, "PRIVATE_STAGE_ABSENCE_OBSERVATION_COUNT")
    try:
        _, first = verify_observation(observations[0], scope, proof["at"], maximum_age=300)
        start, second = verify_observation(observations[1], scope, proof["at"], maximum_age=60)
        need(start >= first and 2 <= (second-first).total_seconds() <= 300,
             "PRIVATE_STAGE_ABSENCE_OBSERVATION_ORDER")
    except ContinuationError as exc:
        raise base.RouterError(exc.code) from None
    # A retained receipt describes its historical time. New allocation still
    # requires its separate, fresh normal resource evaluation.
    return proof


def validate_retired(record):
    saved = record.get("pre_science_absence_retirement")
    need(record.get("state") == base.RETIRED_REMOTE_ABSENT and type(saved) is dict
         and set(saved) == {"schema", "at", "original_router_record", "manager_receipt",
                            "original_request_must_not_be_replayed", "scientific_state_unchanged"}
         and saved["schema"] == receipt_schema(saved.get("original_router_record", {}))
         and saved["original_request_must_not_be_replayed"] is True
         and saved["scientific_state_unchanged"] == "unknown", "PRIVATE_STAGE_ABSENCE_RETAINED_ENVELOPE")
    previous = saved["original_router_record"]
    validate_receipt(previous, saved["manager_receipt"])
    allowed = {"state", "lease_until", "updated_at", "events"}
    need(set(record) == set(previous) | {"pre_science_absence_retirement"}
         and all(record[k] == previous[k] for k in previous if k not in allowed)
         and record["lease_until"] == 0, "PRIVATE_STAGE_ABSENCE_ORIGINAL_RECORD_CHANGED")
    events, prior_events = record.get("events", []), previous.get("events", [])
    need(type(events) is list and len(events) == len(prior_events) + 1
         and events[:-1] == prior_events and events[-1].get("event") == "private_stage_reservation_retired_remote_absent"
         and events[-1].get("scientific_state_unchanged") == "unknown", "PRIVATE_STAGE_ABSENCE_RETAINED_EVENT")
    return record


def retire(router, request_id):
    with router.store.request_lock(request_id):
        record = router.store.get(request_id)
        if record.get("state") == base.RETIRED_REMOTE_ABSENT:
            return validate_retired(record)
        original_request(record)
        with router.store.account_lock(record["provider"], record["account"]):
            previous = copy.deepcopy(record)
            response = router.call(record, ["manage", "stage-retire-absent", "--key", record["provision_key"],
                                          "--job-id", record["adapter_job_id"]], timeout=240)
            validate_receipt(previous, response)
            record["pre_science_absence_retirement"] = {
                "schema": receipt_schema(previous), "at": base.now(), "original_router_record": previous,
                "manager_receipt": copy.deepcopy(response), "original_request_must_not_be_replayed": True,
                "scientific_state_unchanged": "unknown"}
            record["state"] = base.RETIRED_REMOTE_ABSENT
            record["lease_until"] = 0
            router.store.save(record, {"event": "private_stage_reservation_retired_remote_absent",
                                      "scientific_state_unchanged": "unknown"})
            return validate_retired(router.store.get(request_id))
