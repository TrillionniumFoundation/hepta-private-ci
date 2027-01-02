"""Read-only actual 027 JNI journal checker, never a receipt producer.

The v1 producer has no serialized bank epoch, graph handle, or Java call-bracket
timestamps. We derive a single-session bank scope and check native times against
independently recorded owner-event windows, without inventing missing fields.
"""
import htp316_receipt_contract as c

need = c.need
_FIELDS = set("""schema operation success code stage session_id call_sequence phase task_id
worker_generation app_uid owner_pid owner_tid caller_pid caller_tid started_boottime_ns
finished_boottime_ns started_monotonic_ns finished_monotonic_ns retired cleanup_known
owner_thread app_uid_verified authority_granted business_state_committed cpu_dense_fallback
runtime_binding_sha256 model_sha256 phone_head_sha256 task_deadline_elapsed_ms
task_deadline_boottime_ns open_deadline_monotonic_ns open_deadline_elapsed_ms
open_deadline_boottime_ns event_sequence event_deadline_monotonic_ns event_deadline_elapsed_ms
event_deadline_boottime_ns active_event next_slot weight_index slot raw_receipt_fresh
raw_receipt output_accepted output_elements dense_invocations dense_results_accepted
dense_events_completed hardware_execute_receipts positive_3004_events affine_checks_completed
affine_positive_3004_events backend sdk_build artifact_pins_verified hardware_precision_observed
hardware_fp32_math_claimed nested_profile_times_summed cleanup""".split())
_RAW_FIELDS = set("""slot requested_profile tensor_bits math_bits graph_nodes graph_tensors
output_elements finite_output_elements math_contract_documented hardware_precision_observed
output_payload_finite execute_rc profile_rc started_ns returned_ns admission_ns finished_ns
profile_events positive_3004_count positive_3004_us profile_complete output_accepted
output_discarded retired deadline_expired hardware_execute_observed""".split())
_CLEANUP_FIELDS = set("""bank_closed control_destroyed runtime_closed environment_released
pending backend_failure_recorded cleanup_failure_recorded backend_failure_stage cleanup_failure_stage""".split())
_HOLDER_FIELDS = set("""schema task_id worker_generation runtime_binding_sha256 backend jni_sha256
artifact_manifest_sha256 owner_uid owner_pid owner_tid allocation_attempted allocation_returned_no_owner
open_attempted open_validated retired retire_validated retirement_error close_attempted close_in_flight
last_close_cleanup_pending cleanup_known closed opaque_handle_retained actual_dense_results_accepted
actual_numeric_events_completed actual_positive_3004_events native_receipts_published open_receipt_sha256
last_receipt_sha256 retire_receipt_sha256 close_receipt_sha256 hardware_precision_observed
deadline_guarantees_call_return cpu_dense_fallback grants_action_authority business_state_committed""".split())
_FLAGS = set("""success retired cleanup_known owner_thread app_uid_verified authority_granted
business_state_committed cpu_dense_fallback active_event raw_receipt_fresh output_accepted
artifact_pins_verified hardware_precision_observed hardware_fp32_math_claimed nested_profile_times_summed""".split())
_INTEGERS = _FIELDS - _FLAGS - set("""schema operation stage phase task_id worker_generation
runtime_binding_sha256 model_sha256 phone_head_sha256 raw_receipt backend sdk_build cleanup""".split())


def expected_journal_names(forwards):
    need(c.integer(forwards) and 0 <= forwards <= c.MAX_FORWARDS, "BOUNDED_JOURNAL_EVENT_COUNT")
    names = ["HTP-000000000001-open.json"]
    sequence = 2
    for _ in range(forwards):
        names.append("HTP-%012d-begin_event.json" % sequence)
        sequence += 1
        for _ in range(11):
            names.append("HTP-%012d-dense.json" % sequence)
            sequence += 1
    names.extend(["HTP-%012d-retire.json" % sequence, "HTP-%012d-close.json" % (sequence + 1)])
    return names


def raw_execution(value, outer, slot, rows, deadline):
    need(type(value) is dict and set(value) == _RAW_FIELDS, "EXACT_FRESH_RAW_FIELDS")
    expected = {"slot": slot, "requested_profile": 3232, "tensor_bits": 32, "math_bits": 32,
                "graph_nodes": 1, "graph_tensors": 4, "output_elements": rows, "finite_output_elements": rows,
                "math_contract_documented": True, "hardware_precision_observed": False,
                "output_payload_finite": True, "execute_rc": 0, "profile_rc": 0,
                "profile_complete": True, "output_accepted": True, "output_discarded": False,
                "retired": False, "deadline_expired": False, "hardware_execute_observed": True}
    c.equal_fields(value, expected, "ACTUAL_ACCEPTED_HTP_RAW_EXECUTION")
    times = [value.get(key) for key in ("started_ns", "returned_ns", "admission_ns", "finished_ns")]
    need(all(c.integer(x) and 0 < x < 2**63 for x in times), "RAW_NATIVE_CLOCK_TYPES")
    need(outer["started_boottime_ns"] <= times[0] <= times[1] <= times[2] <= times[3]
         <= outer["finished_boottime_ns"] and times[3] < deadline, "RAW_WITHIN_CALL_AND_ORIGINAL_DEADLINE")
    count, events, durations = value.get("positive_3004_count"), value.get("profile_events"), value.get("positive_3004_us")
    need(c.integer(count) and c.integer(events) and 0 < count <= 128 and count <= events <= 512,
         "COMPLETE_POSITIVE_BASIC_HTP_PROFILE")
    need(type(durations) is list and len(durations) == count
         and all(c.integer(x) and 0 < x < 2**63 for x in durations), "ACTUAL_POSITIVE_3004_VALUES")
    return count


def _common(row, sequence, runtime, runtime_sha, session, operation):
    need(type(row) is dict and set(row) == _FIELDS, "EXACT_NATIVE_RECEIPT_FIELDS")
    for key in _FLAGS:
        need(type(row[key]) is bool, "NATIVE_BOOLEAN_" + key)
    for key in _INTEGERS:
        need(c.integer(row[key]) and -(2**63) <= row[key] < 2**63, "NATIVE_INTEGER_" + key)
    for key in _FIELDS - _FLAGS - _INTEGERS - {"raw_receipt", "cleanup"}:
        need(type(row[key]) is str, "NATIVE_TEXT_" + key)
    expected = {"schema": c.NATIVE_SCHEMA, "operation": operation, "success": True, "code": 0,
                "session_id": session, "call_sequence": sequence, "task_id": runtime["task_id"],
                "worker_generation": runtime["worker_generation"], "runtime_binding_sha256": runtime_sha,
                "model_sha256": c.STEM_SHA, "phone_head_sha256": c.HEAD_SHA,
                "app_uid": runtime["app_uid"], "owner_pid": runtime["owner_pid"], "owner_tid": runtime["owner_tid"],
                "caller_pid": runtime["owner_pid"], "app_uid_verified": True,
                "task_deadline_elapsed_ms": runtime["original_task_deadline_elapsed_ms"],
                "task_deadline_boottime_ns": runtime["original_task_deadline_elapsed_ms"] * 1000000,
                "backend": c.BACKEND, "sdk_build": c.SDK_BUILD, "artifact_pins_verified": True,
                "authority_granted": False, "business_state_committed": False, "cpu_dense_fallback": False,
                "hardware_precision_observed": False, "hardware_fp32_math_claimed": False,
                "nested_profile_times_summed": False}
    c.equal_fields(row, expected, "SAME_APP_NATIVE_SESSION_AND_MODEL")
    need(session > 0 and runtime["app_uid"] >= 10000 and row["caller_tid"] > 0, "APP_SESSION_NOT_SHELL")
    owner = row["caller_tid"] == runtime["owner_tid"]
    need(row["owner_thread"] is owner and (owner if operation != "retire" else not owner),
         "ORIGINAL_OWNER_OR_DISTINCT_RETIRE_WORKER")
    need(0 < row["started_boottime_ns"] <= row["finished_boottime_ns"]
         and 0 < row["started_monotonic_ns"] <= row["finished_monotonic_ns"], "NATIVE_CALL_CLOCK_ORDER")
    for prefix in ("open", "event"):
        elapsed = row[prefix + "_deadline_elapsed_ms"]
        need(0 <= elapsed <= runtime["original_task_deadline_elapsed_ms"]
             and row[prefix + "_deadline_boottime_ns"] == elapsed * 1000000
             and row[prefix + "_deadline_monotonic_ns"] >= 0, "FIXED_NATIVE_CLOCK_DOMAINS")
    cleanup = row["cleanup"]
    need(type(cleanup) is dict and set(cleanup) == _CLEANUP_FIELDS, "EXACT_CLEANUP_FIELDS")
    c.equal_fields(cleanup, {"bank_closed": operation == "close", "control_destroyed": operation == "close",
                            "runtime_closed": operation == "close", "environment_released": operation == "close",
                            "pending": operation != "close", "backend_failure_recorded": False,
                            "cleanup_failure_recorded": False, "backend_failure_stage": "", "cleanup_failure_stage": ""},
                   "ACTUAL_SUCCESSFUL_CLEANUP_STATE")
    closing = operation in ("retire", "close")
    c.equal_fields(row, {"phase": "closed" if operation == "close" else "open",
                        "retired": closing, "cleanup_known": operation == "close"}, "NATIVE_PHASE_AND_LIFETIME")
    if not closing:
        prefix = "open" if operation == "open" else "event"
        need(row["finished_boottime_ns"] < row[prefix + "_deadline_boottime_ns"]
             and row["finished_monotonic_ns"] < row[prefix + "_deadline_monotonic_ns"],
             "ACCEPTED_NATIVE_OUTPUT_WITHIN_ORIGINAL_CLOCKS")


def _holder(value, runtime, runtime_sha, installed, closed, forwards, positive, raws):
    need(type(value) is dict and set(value) == _HOLDER_FIELDS, "EXACT_JAVA_HOLDER_FIELDS")
    expected = {"schema": c.HOLDER_SCHEMA, "task_id": runtime["task_id"],
                "worker_generation": runtime["worker_generation"], "runtime_binding_sha256": runtime_sha,
                "backend": c.BACKEND, "jni_sha256": installed.jni_sha256,
                "artifact_manifest_sha256": installed.artifact_manifest_sha256,
                "owner_uid": runtime["app_uid"], "owner_pid": runtime["owner_pid"], "owner_tid": runtime["owner_tid"],
                "allocation_attempted": True, "allocation_returned_no_owner": False, "open_attempted": True,
                "open_validated": not closed, "retired": closed, "retire_validated": closed,
                "retirement_error": None, "close_attempted": closed, "close_in_flight": False,
                "last_close_cleanup_pending": False, "cleanup_known": closed, "closed": closed,
                "opaque_handle_retained": not closed, "actual_dense_results_accepted": forwards * 11,
                "actual_numeric_events_completed": forwards, "actual_positive_3004_events": positive,
                "native_receipts_published": len(expected_journal_names(forwards)) if closed else 1,
                "open_receipt_sha256": c.sha(raws[0]), "last_receipt_sha256": c.sha(raws[-1]) if closed else c.sha(raws[0]),
                "retire_receipt_sha256": c.sha(raws[-2]) if closed else None,
                "close_receipt_sha256": c.sha(raws[-1]) if closed else None,
                "hardware_precision_observed": False, "deadline_guarantees_call_return": False,
                "cpu_dense_fallback": False, "grants_action_authority": False, "business_state_committed": False}
    c.equal_fields(value, expected, "ACTUAL_JAVA_HOLDER_MATCHES_NATIVE_BYTES")


def validate_journal(files, runtime, runtime_sha, installed, ready, clean, windows):
    """Check receipt content; the separate workflow must prove real Notes effects.

    Files map exact original private-journal names to raw bytes. Windows come
    from the validated owner trace and candidate/effect records. This function
    does not attest that supplied bytes originated on a physical phone.
    """
    installed = c.deployment(installed)
    need(type(windows) is list and 1 <= len(windows) <= c.MAX_FORWARDS, "BUSINESS_NUMERIC_EVENT_WINDOWS")
    names = expected_journal_names(len(windows))
    need(type(files) is dict and set(files) == set(names), "COMPLETE_EXACT_NATIVE_JOURNAL")
    raws = [files[name] for name in names]
    rows = [c.strict_json(raw, 65536) for raw in raws]
    session = rows[0].get("session_id")
    need(c.integer(session) and session > 0, "REAL_SESSION_ID")
    counters = {"dense_invocations": 0, "dense_results_accepted": 0, "dense_events_completed": 0,
                "hardware_execute_receipts": 0, "positive_3004_events": 0, "affine_checks_completed": 1}
    positive = 0
    open_deadlines = None
    event_deadlines = (0, 0, 0)
    event_sequence = 0
    previous_boot = previous_mono = 0
    index = 0

    def consume(operation):
        nonlocal index, previous_boot, previous_mono, open_deadlines
        row = rows[index]
        _common(row, index + 1, runtime, runtime_sha, session, operation)
        need(row["started_boottime_ns"] >= previous_boot and row["started_monotonic_ns"] >= previous_mono,
             "SEQUENTIAL_NATIVE_CALLS_WITHOUT_REPLAY")
        previous_boot, previous_mono = row["finished_boottime_ns"], row["finished_monotonic_ns"]
        actual_open = tuple(row["open_deadline_" + suffix] for suffix in ("monotonic_ns", "elapsed_ms", "boottime_ns"))
        if open_deadlines is None:
            open_deadlines = actual_open
        need(actual_open == open_deadlines, "IMMUTABLE_NATIVE_OPEN_DEADLINES")
        index += 1
        return row

    opened = consume("open")
    c.equal_fields(opened, {"stage": "open_affine_ready", "event_sequence": 0, "active_event": False,
                           "next_slot": 0, "weight_index": -1, "slot": -1, "raw_receipt_fresh": True,
                           "output_accepted": False, "output_elements": 0}, "SINGLE_AFFINE_OPEN")
    need(tuple(opened["event_deadline_" + s] for s in ("monotonic_ns", "elapsed_ms", "boottime_ns")) == (0, 0, 0),
         "OPEN_HAS_NO_BUSINESS_EVENT")
    affine_positive = raw_execution(opened["raw_receipt"], opened, 11, 32, opened["open_deadline_boottime_ns"])
    counters["affine_positive_3004_events"] = affine_positive
    c.equal_fields(opened, counters, "AFFINE_NOT_COUNTED_AS_BUSINESS")
    need(opened["open_deadline_elapsed_ms"] == ready["request_deadline_elapsed_ms"]
         and opened["finished_boottime_ns"] // 1000000 <= ready["ready_elapsed_ms"], "AFFINE_BEFORE_ACTUAL_READY")
    _holder(ready.get("actual_htp_holder"), runtime, runtime_sha, installed, False, 0, 0, raws[:1])
    need(c.strict_json(ready.get("actual_dense_driver", "").encode(), 65536) == ready["actual_htp_holder"],
         "READY_DENSE_DRIVER_IS_SAME_HOLDER")
    for window in windows:
        need(type(window) is dict and set(window) == {"kind", "round_id", "candidate_id", "lower_elapsed_ms", "upper_elapsed_ms", "deadline_elapsed_ms"},
             "EXACT_INDEPENDENT_EVENT_WINDOW")
        need(window["kind"] in ("candidate_uncommitted", "verified_effect_commit")
             and c.uuid(window["round_id"]) and c.uuid(window["candidate_id"]), "REAL_OWNER_WINDOW_IDENTITIES")
        lower, upper, deadline = (window[key] for key in ("lower_elapsed_ms", "upper_elapsed_ms", "deadline_elapsed_ms"))
        need(all(c.integer(x) and x >= 0 for x in (lower, upper, deadline))
             and ready["ready_elapsed_ms"] <= lower <= upper < deadline <= runtime["original_task_deadline_elapsed_ms"],
             "INDEPENDENT_OWNER_WINDOW_AND_DEADLINE")
        event_sequence += 1
        begin = consume("begin_event")
        event_deadlines = tuple(begin["event_deadline_" + s] for s in ("monotonic_ns", "elapsed_ms", "boottime_ns"))
        c.equal_fields(begin, {"stage": "original_event_bound", "event_sequence": event_sequence,
                              "event_deadline_elapsed_ms": deadline, "active_event": True, "next_slot": 0,
                              "weight_index": -1, "slot": -1, "raw_receipt_fresh": False,
                              "raw_receipt": None, "output_accepted": False, "output_elements": 0}, "ONE_BOUND_EVENT")
        c.equal_fields(begin, counters, "BEGIN_DOES_NOT_FABRICATE_DENSE_WORK")
        need(begin["started_boottime_ns"] // 1000000 >= lower, "EVENT_AFTER_INDEPENDENT_OWNER_BOUNDARY")
        for slot in range(11):
            row = consume("dense")
            output_rows = 64 if slot < 9 else 28
            c.equal_fields(row, {"stage": "dense_admitted", "event_sequence": event_sequence,
                                "slot": slot, "weight_index": slot * 2, "next_slot": slot + 1,
                                "active_event": slot < 10, "raw_receipt_fresh": True,
                                "output_accepted": True, "output_elements": output_rows}, "ACTUAL_ORDERED_DENSE_SLOT")
            need(tuple(row["event_deadline_" + s] for s in ("monotonic_ns", "elapsed_ms", "boottime_ns")) == event_deadlines,
                 "SAME_ORIGINAL_EVENT_CLOCKS")
            count = raw_execution(row["raw_receipt"], row, slot, output_rows, deadline * 1000000)
            positive += count
            for key in ("dense_invocations", "dense_results_accepted", "hardware_execute_receipts"):
                counters[key] += 1
            counters["positive_3004_events"] = positive
            if slot == 10:
                counters["dense_events_completed"] += 1
            c.equal_fields(row, counters, "ACTUAL_CUMULATIVE_DENSE_AND_PROFILE_COUNTS")
        need(row["finished_boottime_ns"] // 1000000 <= upper, "DENSE_FINISHED_BEFORE_OWNED_EVENT")
    for operation, stage in (("retire", "retirement_established"), ("close", "owned_cleanup_completed")):
        row = consume(operation)
        c.equal_fields(row, {"stage": stage, "event_sequence": event_sequence, "active_event": False,
                            "next_slot": 11, "weight_index": -1, "slot": -1, "raw_receipt_fresh": False,
                            "raw_receipt": None, "output_accepted": False, "output_elements": 0}, "RETIRE_AND_OWNER_CLOSE_WITHOUT_OUTPUT")
        c.equal_fields(row, counters, "CLEANUP_CANNOT_ADD_NUMERIC_WORK")
        need(tuple(row["event_deadline_" + s] for s in ("monotonic_ns", "elapsed_ms", "boottime_ns")) == event_deadlines,
             "CLEANUP_DOES_NOT_RENEW_EVENT_DEADLINE")
    need(index == len(rows) and rows[-2]["started_boottime_ns"] // 1000000 >= windows[-1]["upper_elapsed_ms"]
         and row["finished_boottime_ns"] // 1000000 <= clean["ended_elapsed_ms"], "COMPLETE_RETIRED_AND_CLOSED_JOURNAL")
    _holder(clean.get("actual_htp_holder"), runtime, runtime_sha, installed, True, len(windows), positive, raws)
    need(c.strict_json(clean.get("actual_dense_driver", "").encode(), 65536) == clean["actual_htp_holder"],
         "CLOSED_DENSE_DRIVER_IS_SAME_HOLDER")
    derived = c.identity("hepta.htp316.derived-session-bank-scope.v1", runtime_sha,
                         runtime["task_id"], runtime["worker_generation"], str(runtime["app_uid"]),
                         str(runtime["owner_pid"]), str(runtime["owner_tid"]), str(session), c.sha(raws[0]))
    return {"schema": "hepta.htp316.native-journal-content-check.v1", "content_consistent": True,
            "business_success_proven": False, "actual_receipt_files_checked": len(rows),
            "accepted_dense_receipts_checked": counters["dense_results_accepted"],
            "complete_numeric_events_checked": len(windows), "affine_receipts_checked": 1,
            "positive_3004_events_checked": positive, "affine_positive_3004_events_checked": affine_positive,
            "derived_session_bank_scope_sha256": derived, "explicit_bank_epoch_observed": False,
            "graph_handle_observed": False, "java_call_brackets_serialized": False,
            "hardware_precision_observed": False, "hardware_fp32_math_claimed": False,
            "native_counts_inferred_from_model_forwards": False, "cleanup_known": True,
            "cpu_dense_fallback": False, "proof_grants_authority": False}
