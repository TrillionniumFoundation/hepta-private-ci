#!/usr/bin/env python3
"""Targeted HOST checks for the 027 route. Never a phone or business fixture."""
import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import time
import types
import traceback
import zipfile


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def load(path, name):
    raw = path.read_bytes()
    value = types.ModuleType(name)
    value.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value, raw


def rejects(call, fragment):
    try:
        call()
    except (ValueError, RuntimeError) as error:
        assert fragment in str(error), (fragment, str(error))
        return type(error).__name__ + ": " + str(error)
    raise AssertionError("expected rejection: " + fragment)


def fake_pin(label):
    return pin(("HOST_FIXTURE_ONLY:" + label).encode())


def fixture_binding(support):
    p = fake_pin("not-an-apk")
    jni = fake_pin("not-a-jni")
    artifact = fake_pin("not-an-artifact-manifest")
    model = {"leased-stem-java-f64.bin": {"bytes": support.STEM[0], "sha256": support.STEM[1]},
             "phone-readout-edited.f32le": {"bytes": support.HEAD[0], "sha256": support.HEAD[1]}}
    payload = fake_pin("logical-payload-inventory")
    value = {"schema": support.BINDING_SCHEMA, "controller_protocol": support.PROTOCOL,
             "controller_evidence_route": support.ROUTE,
             "product": {"package": support.APP_PACKAGE, "version_code": support.VERSION_CODE,
                         "version_name": support.VERSION_NAME, "apk": p},
             "deployment": {"apk_sha256": p["sha256"], "jni_sha256": jni["sha256"],
                            "artifact_manifest_sha256": artifact["sha256"], "app_uid": support.APP_UID,
                            "process_name": support.APP_PACKAGE}, "model_payloads": model,
             "source_requirements": {"java_source_manifest": {"bytes": support.JAVA_SOURCE_MANIFEST[0], "sha256": support.JAVA_SOURCE_MANIFEST[1]},
                                     "proposal": {"bytes": support.PROPOSAL[0], "sha256": support.PROPOSAL[1]}},
             "build_evidence": {"unsigned_build_result": fake_pin("build-result"),
                                "unsigned_build_complete": fake_pin("build-complete"),
                                "native_build_complete": fake_pin("native-complete"),
                                "jni_qnn_payloads": fake_pin("jni-payloads"),
                                "signed_apk_payloads": payload, "unsigned_apk_payloads": payload,
                                "build_identity": fake_pin("build-identity"), "jni": jni, "artifact_manifest": artifact},
             "signature_verification": {"tool": fake_pin("not-an-apksigner"), "stdout": fake_pin("not-a-verification"),
                                        "stderr": pin(b""), "exit_code": 0, "timed_out": False,
                                        "apk_sha256": p["sha256"]},
             "installation_observed": False, "phone_execution_observed": False, "business_success_claimed": False}
    return value, hashlib.sha256(support.encoded(value)).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--packager", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    entry = Path(__file__).resolve(strict=True).parent
    root = args.preview.resolve(strict=True) / "controller"
    args.out.mkdir(parents=True, exist_ok=False)
    support, support_raw = load(entry / "htp316_controller_support.py", "htp_support_host_check")
    driver, driver_raw = load(root / "ordinary_task_driver027.py", "htp_driver_host_check")
    start, start_raw = load(root / "ordinary_start_refusal027.py", "htp_start_host_check")
    preparation, prep_raw = load(root / "ordinary_htp316_start_preparation.py", "htp_prep_host_check")
    route, route_raw = load(root / "htp316/htp316_route.py", "htp_route_host_check")
    contract, consumer = route.load_modules(root / "htp316")
    binder, binder_raw = load(entry / "bind_product027.py", "htp_binder_host_check")
    package, package_raw = binder.load_exact(args.packager.resolve(strict=True), binder.PACKAGER_PIN, "actual_packager_for_host_fixture")
    before = {"driver": pin(driver_raw), "start": pin(start_raw), "preparation": pin(prep_raw), "support": pin(support_raw),
              "route": pin(route_raw), "binder": pin(binder_raw), "packager": pin(package_raw)}
    checks = []
    def check(name, fn):
        began = time.monotonic_ns()
        detail = fn()
        checks.append({"name": name, "passed": True, "duration_ns": time.monotonic_ns() - began, "detail": detail})
    original_popen = subprocess.Popen
    process_attempts = []
    def no_process(*args, **kwargs):
        process_attempts.append("forbidden")
        raise AssertionError("HOST fixture cannot execute a subprocess or contact a phone")
    subprocess.Popen = no_process
    try:
        def unbound():
            calls = []
            def forbidden():
                calls.append("protocol")
                raise AssertionError("unbound preview reached original protocol")
            driver.load_protocol = forbidden
            prior = sys.argv
            try:
                sys.argv = [str(root / "ordinary_task_driver027.py"), "capture", "--session", str(root / "sessions/HOST_ONLY")]
                result = rejects(driver.main, "ACTUAL_SIGNED_PRODUCT_BINDING_REQUIRED")
            finally:
                sys.argv = prior
            assert not calls and not (root / "sessions/HOST_ONLY").exists()
            return {"rejection": result, "protocol_or_device_entry_reached": False}
        check("unbound_preview_refuses_before_protocol_session_lock_or_phone", unbound)

        def route_selection():
            state = {"controller_protocol": support.PROTOCOL, "controller_evidence_route": support.ROUTE,
                     "expected_profile": contract.PROFILE, "expected_compute": "npu", "selection_mode": "general",
                     "target_package": contract.PACKAGE, "target_user": 10}
            assert driver.htp316_selected(state)
            mutations = [{"controller_protocol": "hepta.ordinary-owned-ui.v1"}, {"controller_evidence_route": None},
                         {"expected_profile": "hepta-leased-stem-gles31-f64-state316-notally"},
                         {"expected_compute": "cpu"}, {"target_user": 0}]
            assert all(not driver.htp316_selected({**state, **change}) for change in mutations)
            assert not driver.hcsn_profile_admitted("hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business",
                                                   "npu", contract.PACKAGE, 10, "general")
            return {"old_or_foreign_routes_rejected": len(mutations) + 1, "business_success_claimed": False}
        check("new_driver_never_selects_old_gpu_old_npu_or_foreign_state", route_selection)

        def start_metadata():
            config = {"model_profile": contract.PROFILE, "model_sha256": contract.STEM_SHA, "compute": "npu",
                      "context_tokens": 0, "threads": 1, "visual_observation_only": False, "minimum_available_bytes": 268435456}
            result = start.require_hcsn_configuration(config, contract.RUNTIME)
            assert result["npu_inference_verified"] is False and result["embedded_weight_bytes_verified"] is False
            rejected = [rejects(lambda: start.require_hcsn_configuration({**config, **change}, contract.RUNTIME),
                                "metadata differs") for change in ({"minimum_available_bytes": 134217728}, {"compute": "gpu"})]
            return {"metadata_is_not_execution_proof": True, "rejections": rejected}
        check("original_start_metadata_adapter_requires_exact_htp_configuration", start_metadata)

        def preparation_scope():
            product = {"version_code": support.VERSION_CODE, "version_name": support.VERSION_NAME,
                       "apk_sha256": fake_pin("not-installed")['sha256']}
            state = {**product, "controller_protocol": support.PROTOCOL, "controller_evidence_route": support.ROUTE,
                     "selection_mode": "general", "controller_entry_mode": start.MAIN_VD_MODE,
                     "target_package": contract.PACKAGE, "target_user": 10,
                     "expected_profile": contract.PROFILE, "expected_compute": "npu"}
            preparation.require_product(start, product, state)
            rejected = rejects(lambda: preparation.require_product(start, product,
                {**state, "controller_evidence_route": None}), "scope required")
            preparation.exact_runtime(contract.RUNTIME)
            assert (root.parent / "EXPECTED-HTP-RUNTIME.json").read_bytes() == json.dumps(contract.RUNTIME, ensure_ascii=False, indent=2).encode()
            return {"no_route_rejected": rejected, "expected_runtime_is_source_derived_not_phone_data": True}
        check("preparation_domain_cannot_reuse_a_session_without_new_route", preparation_scope)

        value, binding_sha = fixture_binding(support)
        def product_binding():
            support.binding(value, binding_sha)
            product = support.product(value, binding_sha)
            state = {**product, "controller_protocol": support.PROTOCOL, "controller_evidence_route": support.ROUTE,
                     "controller_product_binding_sha256": binding_sha}
            support.require_state(state, value, binding_sha)
            old_state = {**state, "version_code": 568766026, "version_name": "0.568766026.0-hcsn-local-bg"}
            one = rejects(lambda: support.require_state(old_state, value, binding_sha), "EXACT_SIGNED_PRODUCT_EXPECTATION")
            changed = copy.deepcopy(value)
            changed["source_requirements"]["java_source_manifest"] = {"bytes":11702,"sha256":"d8c878275f0a628e831e21afa3a5ccc7aadde16ea686b80f6deb13f241815f55"}
            two = rejects(lambda: support.binding(changed, hashlib.sha256(support.encoded(changed)).hexdigest()), "FIXED_ARTIFACT_IDENTITY")
            return {"fixture_status": "HOST_FIXTURE_ONLY_NOT_A_BUILD_BINDING", "old_state_rejected": one, "old_java_source_rejected": two}
        check("binding_structure_rejects_old_product_and_old_source_manifest", product_binding)

        def path_fixture(forwards=16):
            instruction = "HOST_FIXTURE_ONLY; no real note or device"
            task, generation, model_run, workflow_id = "a"*32, "b"*32, "c"*32, "d"*32
            state = {"controller_protocol": support.PROTOCOL, "controller_evidence_route": support.ROUTE,
                     "expected_profile": contract.PROFILE, "expected_compute": "npu", "selection_mode": "general",
                     "target_package": contract.PACKAGE, "target_user": 10, "start_attempted": True,
                     "general_task_id": task, "instruction": instruction, "instruction_sha256": hashlib.sha256(instruction.encode()).hexdigest()}
            binding = {"task_id": task, "target_package": contract.PACKAGE, "target_user": 10, "display_id": 3,
                       "parent_model_run_id": model_run, "owner_sha256": state["instruction_sha256"],
                       "request_observation_id": "e"*32}
            terminal = {"task_id": task, "model_profile": contract.PROFILE, "last_observation_id": "f"*32,
                        "model_cleanup": {"task_id": task, "generation": generation},
                        "notally_tool_workflow": {"schema": consumer.WORKFLOW_SCHEMA, "workflow_id": workflow_id,
                            "binding": binding, "children": [], "hcsn_policy": {"schema": contract.POLICY_SCHEMA,
                                "events": [], "actual_htp_model_forwards": forwards}}}
            paths = consumer.bind_paths(terminal, state)
            return state, terminal, paths

        def closed_paths_only():
            state, terminal, paths = path_fixture()
            data = {"files": {name: {"bytes": 1, "fixture": "HOST_PATH_ENUMERATION_ONLY"} for name in paths}}
            calls = []
            def capture(*a, **k):
                calls.append(a)
                raise AssertionError("all fixture records should be present")
            result = support.collect(terminal, state, data, capture, consumer)
            assert result["closure_complete"] is True and result["business_success_claimed"] is False and not calls
            foreign = next(name for name in paths if "/hcsn-model-runs-v1/" in name).replace("b"*32, "9"*32)
            rejection = rejects(lambda: support.read_limit(foreign, state, consumer), "BOUND_ORIGINAL_READ_PATH")
            return {"typed_paths": len(paths), "native_expected_receipts": len(consumer.native.expected_journal_names(16)),
                    "foreign_generation_rejected": rejection, "scope": "HOST_PATH_ENUMERATION_ONLY_NOT_RECEIPT_VALIDATION"}
        check("collector_uses_actual_typed_path_schema_and_no_business_success", closed_paths_only)

        def native_record_bound():
            state, terminal, paths = path_fixture()
            data = {"files": {name: {"bytes": 1} for name in paths}}
            native = next(name for name in paths if "/hcsn-model-runs-v1/" in name)
            data["files"][native]["bytes"] = 65537
            return rejects(lambda: support.collect(terminal, state, data, lambda *a, **k: None, consumer), "ORIGINAL_RECORD_BYTE_BOUND")
        check("collector_rejects_native_record_above_64k", native_record_bound)

        def aggregate_bound():
            state, terminal, paths = path_fixture(contract.MAX_FORWARDS)
            assert len(paths) <= 2686 and len(paths) > 256
            data = {"files": {name: {"bytes": support.read_limit(name, state, consumer)} for name in paths}}
            one = rejects(lambda: support.collect(terminal, state, data, lambda *a, **k: None, consumer), "ORIGINAL_AGGREGATE_BYTE_BOUND")
            two = rejects(lambda: path_fixture(contract.MAX_FORWARDS+1), "BOUNDED_HTP_JOURNAL_PLAN")
            return {"maximum_fixture_paths": len(paths), "old_total_limit_preserved": one, "schema_count_bound": two}
        check("expanded_native_count_never_raises_original_64m_byte_ceiling", aggregate_bound)

        def missing_record():
            state, terminal, paths = path_fixture()
            data = {"files": {name: {"bytes": 1} for name in paths[1:]}}
            error = rejects(lambda: support.collect(terminal, state, data, lambda *a, **k: None, consumer), "ORIGINAL_LINKED_RECORD_MISSING")
            assert data["htp316_collection"]["missing_paths"] == paths[:1]
            assert data["htp316_collection"]["closure_complete"] is False
            return error
        check("missing_native_or_task_original_cannot_be_complete_collection", missing_record)

        def signed_payload_delta():
            def archive(contents):
                stream = io.BytesIO()
                with zipfile.ZipFile(stream, "w") as zipped:
                    for name, raw in contents.items():
                        zipped.writestr(name, raw)
                return stream.getvalue()
            unsigned = archive({"classes.dex": b"HOST_UNSIGNED_DEX_FIXTURE", "AndroidManifest.xml": b"HOST_MANIFEST"})
            changed = archive({"classes.dex": b"HOST_CHANGED_DEX_FIXTURE", "AndroidManifest.xml": b"HOST_MANIFEST",
                               "META-INF/HOST.SF": b"HOST_NOT_A_SIGNATURE"})
            unchanged = archive({"classes.dex": b"HOST_UNSIGNED_DEX_FIXTURE", "AndroidManifest.xml": b"HOST_MANIFEST",
                                 "META-INF/HOST.SF": b"HOST_NOT_A_SIGNATURE"})
            assert binder.payload_index(package, unsigned)[1] == binder.payload_index(package, unchanged)[1]
            result = {"schema": "hepta.027-unsigned-apk-build.v1", "passed": True, "unsigned_apk_built": True,
                      "signed": False, "installed": False, "version_code": support.VERSION_CODE,
                      "version_name": support.VERSION_NAME, "original_inputs_unchanged": True,
                      "builder": {"bytes": binder.PACKAGER_PIN[0], "sha256": binder.PACKAGER_PIN[1]},
                      "apk": {"name": "HOST_UNSIGNED", "signed": False}}
            complete = {"schema": "hepta.027-unsigned-apk-complete.v1", "passed": True, "signed": False,
                        "installed": False, "result": "HOST_RESULT", "apk": result["apk"]}
            class FixtureInputs:
                def read(self, ref, *a):
                    if ref == "HOST_COMPLETE": return json.dumps(complete).encode()
                    if ref == "HOST_RESULT": return json.dumps(result).encode()
                    if ref == result["apk"]: return unsigned
                    if ref == "HOST_CHANGED": return changed
                    raise AssertionError("unexpected access in rejected payload fixture")
                def check(self, ref, expected):
                    assert (ref["bytes"], ref["sha256"]) == expected == binder.PACKAGER_PIN
            error = rejects(lambda: binder.validate_build(package, support, FixtureInputs(), "HOST_COMPLETE", "HOST_CHANGED"),
                            "SIGNED_APK_PAYLOAD_DELTA")
            return {"rejection": error, "scope": "HOST_ZIP_FIXTURE_ONLY_NOT_A_SIGNED_APK",
                    "signature_verifier_or_native_build_reader_reached": False}
        check("signed_payload_delta_rejected_before_signature_or_native_admission", signed_payload_delta)
        passed, failure = True, None
    except Exception as error:
        passed, failure = False, {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        subprocess.Popen = original_popen
    after = {"driver": pin((root / "ordinary_task_driver027.py").read_bytes()),
             "start": pin((root / "ordinary_start_refusal027.py").read_bytes()),
             "preparation": pin((root / "ordinary_htp316_start_preparation.py").read_bytes()),
             "support": pin((entry / "htp316_controller_support.py").read_bytes()),
             "route": pin((root / "htp316/htp316_route.py").read_bytes()),
             "binder": pin((entry / "bind_product027.py").read_bytes()),
             "packager": pin(args.packager.read_bytes())}
    report = {"schema": "hepta.027-controller-host-conformance.v1", "scope": "HOST_FIXTURE_ONLY",
              "passed": passed and before == after and not process_attempts, "checks": checks,
              "check_count": len(checks), "failure": failure, "source_before": before, "source_after": after,
              "original_sources_unchanged": before == after, "subprocess_attempts": process_attempts,
              "phone_operations": 0, "actual_phone_data": False, "actual_apk_or_native_build_created": False,
              "business_success_proven": False, "actual_binding_created": False}
    (args.out / "RESULT.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": report["passed"], "check_count": len(checks), "failure": failure,
                      "scope": "HOST_FIXTURE_ONLY", "phone_operations": 0}, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
