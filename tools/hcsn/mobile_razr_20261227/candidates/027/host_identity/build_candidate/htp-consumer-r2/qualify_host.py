#!/usr/bin/env python3
"""Small targeted HOST fixtures. No phone, QNN, HTP or Notes task was run."""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import re
import sys
import types


def record(path):
    raw = path.read_bytes()
    return {"path": str(path.resolve()), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def module(path, name):
    raw = path.read_bytes()
    value = types.ModuleType(name)
    value.__file__ = str(path.resolve())
    sys.modules[name] = value
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def fixture(c):
    """Hand-authored protocol specimen, explicitly HOST_FIXTURE_ONLY."""
    installed = c.Deployment(*(hashlib.sha256(("HOST_ONLY_" + name).encode()).hexdigest()
                               for name in ("apk", "jni", "manifest")), 10481, "org.trillionnium.hepta")
    binding = {"task_id": "1" * 32, "runtime_generation": "3" * 32, "runtime_config_sha256": "4" * 64,
               "owner_sha256": "5" * 64, "display_id": 1039, "generation": "66666666-6666-4666-8666-666666666666",
               "original_work_deadline": 5000}
    runtime = {"schema": c.BINDING_SCHEMA, "task_id": binding["task_id"], "worker_generation": "2" * 32,
               "runtime_generation": binding["runtime_generation"], "runtime_config_sha256": binding["runtime_config_sha256"],
               "owner_sha256": binding["owner_sha256"], "display_lease_sha256": c.display_lease_sha(binding),
               "display_id": 1039, "background_generation": binding["generation"], "target_package": c.PACKAGE,
               "original_task_deadline_elapsed_ms": 5000, "model_profile": c.PROFILE, "stem_sha256": c.STEM_SHA,
               "phone_head_sha256": c.HEAD_SHA, "backend": c.BACKEND, "sdk_build": c.SDK_BUILD,
               "apk_sha256": installed.apk_sha256, "jni_sha256": installed.jni_sha256,
               "artifact_manifest_sha256": installed.artifact_manifest_sha256, "process_name": installed.process_name,
               "app_uid": installed.app_uid, "owner_pid": 24001, "owner_tid": 24009, "owner_thread_id": 91,
               "grants_action_authority": False, "cleanup_authority": False}
    runtime_raw = wire(runtime)
    runtime_sha = c.sha(runtime_raw)
    calls = []
    positive = 0
    accepted = completed = 0
    def add(operation, start_ms, slot=-1):
        nonlocal positive, accepted, completed
        sequence = len(calls) + 1
        raw_fresh = operation in ("open", "dense")
        final = operation == "close"
        closing = operation in ("retire", "close")
        start, end = start_ms * 1000000, (start_ms + 1) * 1000000
        if operation == "dense":
            accepted += 1; positive += 1
            if slot == 10: completed += 1
        elements = 64 if 0 <= slot < 9 else 28
        q = None
        if raw_fresh:
            q = {"slot": 11 if operation == "open" else slot, "requested_profile": 3232,
                 "tensor_bits": 32, "math_bits": 32, "graph_nodes": 1, "graph_tensors": 4,
                 "output_elements": 32 if operation == "open" else elements,
                 "finite_output_elements": 32 if operation == "open" else elements,
                 "math_contract_documented": True, "hardware_precision_observed": False,
                 "output_payload_finite": True, "execute_rc": 0, "profile_rc": 0,
                 "started_ns": start + 100, "returned_ns": start + 200,
                 "admission_ns": start + 300, "finished_ns": start + 400,
                 "profile_events": 1, "positive_3004_count": 1, "positive_3004_us": [7],
                 "profile_complete": True, "output_accepted": True, "output_discarded": False,
                 "retired": False, "deadline_expired": False, "hardware_execute_observed": True}
        row = {"schema": c.NATIVE_SCHEMA, "operation": operation, "success": True, "code": 0,
               "stage": {"open": "open_affine_ready", "begin_event": "original_event_bound", "dense": "dense_admitted",
                         "retire": "retirement_established", "close": "owned_cleanup_completed"}[operation],
               "session_id": 1, "call_sequence": sequence, "phase": "closed" if final else "open",
               "task_id": runtime["task_id"], "worker_generation": runtime["worker_generation"],
               "app_uid": 10481, "owner_pid": 24001, "owner_tid": 24009, "caller_pid": 24001,
               "caller_tid": 24010 if operation == "retire" else 24009,
               "started_boottime_ns": start, "finished_boottime_ns": end,
               "started_monotonic_ns": start, "finished_monotonic_ns": end,
               "retired": closing, "cleanup_known": final, "owner_thread": operation != "retire",
               "app_uid_verified": True, "authority_granted": False, "business_state_committed": False,
               "cpu_dense_fallback": False, "runtime_binding_sha256": runtime_sha,
               "model_sha256": c.STEM_SHA, "phone_head_sha256": c.HEAD_SHA,
               "task_deadline_elapsed_ms": 5000, "task_deadline_boottime_ns": 5000000000,
               "open_deadline_monotonic_ns": 1300000000, "open_deadline_elapsed_ms": 1300,
               "open_deadline_boottime_ns": 1300000000,
               "event_sequence": 0 if operation == "open" else 1,
               "event_deadline_monotonic_ns": 0 if operation == "open" else 2500000000,
               "event_deadline_elapsed_ms": 0 if operation == "open" else 2500,
               "event_deadline_boottime_ns": 0 if operation == "open" else 2500000000,
               "active_event": operation == "begin_event" or (operation == "dense" and slot < 10),
               "next_slot": slot + 1 if operation == "dense" else 11 if closing else 0,
               "weight_index": slot * 2 if operation == "dense" else -1, "slot": slot,
               "raw_receipt_fresh": raw_fresh, "raw_receipt": q,
               "output_accepted": operation == "dense", "output_elements": elements if operation == "dense" else 0,
               "dense_invocations": accepted, "dense_results_accepted": accepted, "dense_events_completed": completed,
               "hardware_execute_receipts": accepted, "positive_3004_events": positive,
               "affine_checks_completed": 1, "affine_positive_3004_events": 1,
               "backend": c.BACKEND, "sdk_build": c.SDK_BUILD, "artifact_pins_verified": True,
               "hardware_precision_observed": False, "hardware_fp32_math_claimed": False,
               "nested_profile_times_summed": False,
               "cleanup": {"bank_closed": final, "control_destroyed": final, "runtime_closed": final,
                           "environment_released": final, "pending": not final, "backend_failure_recorded": False,
                           "cleanup_failure_recorded": False, "backend_failure_stage": "", "cleanup_failure_stage": ""}}
        calls.append(row)
    add("open", 1000); add("begin_event", 1100)
    for slot in range(11): add("dense", 1102 + slot * 2, slot)
    add("retire", 1131); add("close", 1133)
    files = {"HTP-%012d-%s.json" % (row["call_sequence"], row["operation"]): wire(row) for row in calls}
    raws = list(files.values())
    def holder(closed):
        return {"schema": c.HOLDER_SCHEMA, "task_id": runtime["task_id"], "worker_generation": runtime["worker_generation"],
                "runtime_binding_sha256": runtime_sha, "backend": c.BACKEND, "jni_sha256": installed.jni_sha256,
                "artifact_manifest_sha256": installed.artifact_manifest_sha256, "owner_uid": 10481, "owner_pid": 24001,
                "owner_tid": 24009, "allocation_attempted": True, "allocation_returned_no_owner": False,
                "open_attempted": True, "open_validated": not closed, "retired": closed, "retire_validated": closed,
                "retirement_error": None, "close_attempted": closed, "close_in_flight": False,
                "last_close_cleanup_pending": False, "cleanup_known": closed, "closed": closed,
                "opaque_handle_retained": not closed, "actual_dense_results_accepted": 11 if closed else 0,
                "actual_numeric_events_completed": 1 if closed else 0, "actual_positive_3004_events": 11 if closed else 0,
                "native_receipts_published": 15 if closed else 1, "open_receipt_sha256": c.sha(raws[0]),
                "last_receipt_sha256": c.sha(raws[-1] if closed else raws[0]),
                "retire_receipt_sha256": c.sha(raws[-2]) if closed else None,
                "close_receipt_sha256": c.sha(raws[-1]) if closed else None,
                "hardware_precision_observed": False, "deadline_guarantees_call_return": False,
                "cpu_dense_fallback": False, "grants_action_authority": False, "business_state_committed": False}
    ready = {"request_deadline_elapsed_ms": 1300, "ready_elapsed_ms": 1002, "actual_htp_holder": holder(False)}
    clean = {"ended_elapsed_ms": 1135, "actual_htp_holder": holder(True)}
    for item in (ready, clean): item["actual_dense_driver"] = wire(item["actual_htp_holder"]).decode()
    windows = [{"kind": "candidate_uncommitted", "round_id": "11111111-1111-1111-1111-111111111111",
                "candidate_id": "22222222-2222-2222-2222-222222222222", "lower_elapsed_ms": 1100,
                "upper_elapsed_ms": 1130, "deadline_elapsed_ms": 2500}]
    return {"scope": "HOST_FIXTURE_ONLY", "actual_phone_data": False, "runtime_raw": runtime_raw,
            "runtime": runtime, "runtime_sha": runtime_sha, "binding": binding, "installed": installed,
            "files": files, "ready": ready, "clean": clean, "windows": windows}


def qualify(base, root, output):
    source_paths = [base / name for name in ("htp316_receipt_contract.py", "htp316_native_journal.py", "ordinary_htp316_note_workflow.py")]
    before = [record(path) for path in source_paths]
    c = module(source_paths[0], "htp316_receipt_contract")
    native = module(source_paths[1], "htp316_native_journal")
    workflow = module(source_paths[2], "ordinary_htp316_note_workflow")
    old_c_raw = (base / "original_gpu_contract.py").read_bytes()
    old_w_raw = (base / "original_gpu_workflow.py").read_bytes()
    assert hashlib.sha256(old_c_raw).hexdigest() == "c0c338cc38bf85e2e5ae621e9dacf8796f3c80959dfecc3c2e9cab4236b3015d"
    assert hashlib.sha256(old_w_raw).hexdigest() == "772386a3bb34acf281b7ecfd7704a6aabdf6a6d15464e2534fa5f93f8c942863"
    results = []
    def passed(name, detail): results.append({"name": name, "passed": True, "detail": detail})
    def reject(name, call):
        try: call()
        except (ValueError, TypeError, KeyError) as error:
            passed(name, {"rejected": type(error).__name__, "reason": str(error)})
        else: raise AssertionError("accepted negative fixture: " + name)
    value = fixture(c)
    serializable = dict(value)
    serializable["runtime_raw"] = value["runtime_raw"].decode()
    serializable["files"] = {key: raw.decode() for key, raw in value["files"].items()}
    (output / "HOST-FIXTURE.json").write_text(json.dumps(serializable, indent=2, sort_keys=True) + "\n")
    def run(v):
        return native.validate_journal(v["files"], v["runtime"], v["runtime_sha"], v["installed"],
                                       v["ready"], v["clean"], v["windows"])
    check = run(value)
    assert check["content_consistent"] and check["business_success_proven"] is False
    assert check["accepted_dense_receipts_checked"] == 11 and check["actual_receipt_files_checked"] == 15
    passed("host_native_specimen_content_only", check)
    paths = {"bridge": root / "native/source/htpa_bridge.c",
             "holder": root / "java/source/org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpDense.java",
             "adapter": root / "java/source/org/trillionnium/hepta/local/HcsnLocalInferenceAdapter.java"}
    fixed_producers = {"holder": "7f9f788702f470b4c2f416cad4d9372c603ea50161544876f82fe8683bf2e278",
                       "adapter": "1b97dcede494f01f3631d712d218ece4852a7f1c4f91020fa8bec686c2ae8f20"}
    for name, expected in fixed_producers.items():
        assert hashlib.sha256(paths[name].read_bytes()).hexdigest() == expected
    bridge = paths["bridge"].read_text()
    assert hashlib.sha256(bridge.encode()).hexdigest() == "ed3db9d870190103b41ceec246607a588e5c3599b169671215f1ed28d77c15da"
    raw_segment = bridge[bridge.index("static void raw_json("):bridge.index("/* Called with registry_lock")]
    segment = bridge[bridge.index("static void serialize("):bridge.index("static Call acquire(")]
    keys = lambda text: set(re.findall(r'\\"([a-zA-Z0-9_]+)\\":', text))
    assert keys(raw_segment) == native._RAW_FIELDS
    assert keys(segment) - native._CLEANUP_FIELDS == native._FIELDS
    holder = paths["holder"].read_text(); holder = holder[holder.index("@Override public String diagnostics()"):]
    assert set(re.findall(r'\.put\("([a-zA-Z0-9_]+)"', holder)) == native._HOLDER_FIELDS
    adapter = paths["adapter"].read_text()
    segment = adapter[adapter.index('JSONObject bindingIdentity='):adapter.index('byte[] bindingBytes=')]
    assert set(re.findall(r'\.put\("([a-zA-Z0-9_]+)"', segment)) == c._BINDING_FIELDS
    passed("fieldsets_match_actual_fixed_producers", {name: record(path) for name, path in paths.items()})

    def functions(raw):
        text = raw.decode(); lines = text.splitlines(keepends=True)
        return {n.name: "".join(lines[n.lineno - 1:n.end_lineno]) for n in ast.parse(text).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    reuse = json.loads((base / "SOURCE-REUSE.json").read_text())
    old_fn, new_fn = functions(old_w_raw), functions(source_paths[2].read_bytes())
    for item in reuse["workflow_verbatim_functions"]:
        name = item["name"]
        assert old_fn[name] == new_fn[name]
    old_cf, new_cf = functions(old_c_raw), functions(source_paths[0].read_bytes())
    for item in reuse["contract_verbatim_extracts"]:
        name = item["name"]
        if name not in old_cf: continue
        if name in reuse["contract_comment_only_adaptations"]:
            assert ast.dump(ast.parse(old_cf[name])) == ast.dump(ast.parse(new_cf[name]))
        else: assert old_cf[name] == new_cf[name]
    for name in ("_CANDIDATE_FIELDS", "_SELECTED_FIELDS", "_EFFECT_FIELDS", "_TRACE_EVENT_FIELDS"):
        node = next(n for n in ast.parse(old_w_raw).body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == name for t in n.targets))
        assert ast.literal_eval(node.value) == getattr(workflow, name)
    passed("original_numeric_and_saved_reopened_logic_retained", {"verbatim_workflow_functions": len(reuse["workflow_verbatim_functions"]),
                                                               "exact_numeric_effect_fieldsets": True, "gpu_snapshots_unmodified": True})
    parsed, rt_sha = c.runtime_binding(value["runtime_raw"], value["binding"], "2" * 32, value["installed"])
    assert parsed == value["runtime"] and rt_sha == value["runtime_sha"]
    passed("runtime_binding_uses_independent_deployment_pins", {"scope": "HOST_FIXTURE_ONLY", "actual_installation_verified": False})
    wrong_kind_binding = dict(value["binding"], generation="6" * 32)
    wrong_kind_runtime = dict(value["runtime"], background_generation="6" * 32,
                              display_lease_sha256=c.display_lease_sha(wrong_kind_binding))
    reject("background_generation_requires_uuid_even_when_fields_match", lambda: c.runtime_binding(
        wire(wrong_kind_runtime), wrong_kind_binding, "2" * 32, value["installed"]))
    state = {"controller_evidence_route": c.ROUTE, "selection_mode": "general", "expected_profile": c.PROFILE,
             "expected_compute": "npu", "target_package": c.PACKAGE, "target_user": 10}
    assert c.selected(state)
    for change in ({"controller_evidence_route": None}, {"expected_compute": "gpu"}, {"expected_compute": "cpu"},
                   {"expected_profile": "hepta-leased-stem-gles31-f64-state316-notally"},
                   {"expected_profile": "hepta-hcsn-old-npu-state64"}):
        assert not c.selected(dict(state, **change))
    passed("explicit_route_rejects_old_gpu_old_npu_and_cpu", {"rejected_variants": 5})

    def changed_receipt(name, field, new_value, nested=None):
        mutated = copy.deepcopy(value)
        item = json.loads(mutated["files"][name])
        target = item if nested is None else item[nested]
        target[field] = new_value
        mutated["files"][name] = wire(item)
        return mutated
    dense_name = "HTP-000000000003-dense.json"
    reject("shell_r4_uid_cannot_be_app_receipt", lambda: run(changed_receipt(dense_name, "app_uid", 2000)))
    reject("foreign_runtime_binding_rejected", lambda: run(changed_receipt(dense_name, "runtime_binding_sha256", "a" * 64)))
    reject("missing_real_hardware_execution_rejected", lambda: run(changed_receipt(dense_name, "hardware_execute_observed", False, "raw_receipt")))
    reject("replayed_or_gapped_call_sequence_rejected", lambda: run(changed_receipt(dense_name, "call_sequence", 2)))
    reject("float_counter_cannot_pass_as_integer", lambda: run(changed_receipt(dense_name, "dense_results_accepted", 1.0)))
    reject("foreign_native_owner_thread_rejected", lambda: run(changed_receipt(dense_name, "caller_tid", 24010)))
    reject("cpu_fallback_flag_rejected", lambda: run(changed_receipt(dense_name, "cpu_dense_fallback", True)))
    reject("unknown_cleanup_not_success", lambda: run(changed_receipt("HTP-000000000015-close.json", "cleanup_known", False)))
    bad_window = copy.deepcopy(value); bad_window["windows"][0]["lower_elapsed_ms"] = 1101
    reject("native_calls_cannot_precede_owner_window", lambda: run(bad_window))
    native_only = {"model_profile": c.PROFILE, "notally_tool_workflow": {"schema": workflow.WORKFLOW_SCHEMA}}
    reject("native_only_data_is_not_saved_reopened_business_success", lambda: workflow.validate({}, state, {}, {}, native_only, {}))
    wrong_pin = value["installed"]._replace(jni_sha256="f" * 64)
    reject("self_reported_artifact_identity_cannot_replace_deployment", lambda: c.runtime_binding(value["runtime_raw"], value["binding"], "2" * 32, wrong_pin))
    workflow._deployment = value["installed"]
    cleanup_state = {"general_task_id": "1" * 32, "instruction": "HOST_FIXTURE_ONLY",
                     "instruction_sha256": c.text_sha("HOST_FIXTURE_ONLY"),
                     "start_settings": {"files": {"runtime": {"sha256": "4" * 64}}}}
    cleanup_identity = {"generation": "66666666-6666-4666-8666-666666666666", "display_id": 1039,
                        "target": {"package": c.PACKAGE, "user": 10, "uid": 1010421, "wire_bytes_sha256": "b" * 64}}
    cleanup_journal = {"authorization_sha256": "c" * 64, "expires_elapsed_ms": 35000}
    cleanup_owner = {"runtime_generation": "3" * 32, "runtime_config_sha256": "4" * 64}
    cleanup_terminal = {"runtime_generation": "3" * 32}
    cleanup_binding = {"task_id": "1" * 32, "generation": "66666666-6666-4666-8666-666666666666",
        "owner_sha256": cleanup_state["instruction_sha256"], "target_sha256": "b" * 64,
        "authorization_sha256": "c" * 64, "owner_uid": 10481, "target_user": 10,
        "target_uid": 1010421, "target_package": c.PACKAGE, "display_id": 1039,
        "runtime_generation": "3" * 32, "runtime_config_sha256": "4" * 64,
        "original_work_deadline": 5000, "serialized_binding_grants_authority": False}
    def cleanup_check(binding):
        return workflow.validate_cleanup_binding(binding, cleanup_identity, cleanup_owner, cleanup_terminal, cleanup_state, cleanup_journal)
    assert cleanup_check(cleanup_binding) is None
    passed("cleanup_only_uses_same_independent_controller_anchors", {"scope": "HOST_FIXTURE_ONLY"})
    for field in ("owner_sha256", "target_sha256", "runtime_config_sha256"):
        changed = dict(cleanup_binding, **{field: "f" * 64})
        reject("cleanup_only_rejects_foreign_" + field, lambda changed=changed: cleanup_check(changed))
    after = [record(path) for path in source_paths]
    assert before == after
    report = {"schema": "hepta.htp316.host-qualification.v1", "scope": "HOST_FIXTURE_ONLY",
              "passed": len(results), "total": len(results), "cases": results, "source_before": before,
              "source_after": after, "fixture": record(output / "HOST-FIXTURE.json"),
              "phone_operations": 0, "native_or_qnn_execution": False, "actual_business_validation_run": False,
              "actual_phone_data": False, "business_success_proven": False, "original_gpu_consumers_modified": False}
    (output / "RESULT.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"scope": report["scope"], "passed": report["passed"], "total": report["total"],
                      "actual_phone_data": False, "business_success_proven": False}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    qualify(Path(__file__).resolve().parent, args.root.resolve(), args.output.resolve())
