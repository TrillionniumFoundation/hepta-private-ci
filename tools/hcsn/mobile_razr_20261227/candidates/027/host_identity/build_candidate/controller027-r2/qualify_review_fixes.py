#!/usr/bin/env python3
"""Narrow HOST checks for two independently identified producer/route defects.

The tiny jar and product values are HOST fixtures. The r7 source-manifest bytes
and packager implementation are actual reviewed inputs. No APK is built or
bound and no phone action, signature verification or business success is made.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
import types


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def load(path, name):
    raw = path.read_bytes()
    value = types.ModuleType(name)
    value.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value, raw


def rejected(call, text):
    try:
        call()
    except (ValueError, RuntimeError) as error:
        assert text in str(error), (text, str(error))
        return str(error)
    raise AssertionError("expected refusal: " + text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--old-preview", type=Path, required=True)
    parser.add_argument("--packager", type=Path, required=True)
    parser.add_argument("--java-manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    entry = Path(__file__).resolve(strict=True).parent
    args.out.mkdir(parents=True, exist_ok=False)
    sources = {}
    def take(path, name):
        path = path.resolve(strict=True)
        module, raw = load(path, name)
        sources[str(path)] = pin(raw)
        return module
    support = take(entry / "htp316_controller_support.py", "support_review_fixes")
    binder = take(entry / "bind_product027.py", "binder_review_fixes")
    driver = take(args.preview / "controller/ordinary_task_driver027.py", "driver_review_fixes")
    old = take(args.old_preview / "controller/ordinary_task_driver027.py", "old_driver_review_fixes")
    fixture = take(entry / "qualify_controller_host.py", "explicit_host_fixture_values")
    package, package_raw = binder.load_exact(args.packager.resolve(strict=True), binder.PACKAGER_PIN, "package_review_fixes")
    sources[str(args.packager.resolve(strict=True))] = pin(package_raw)
    manifest_path = args.java_manifest.resolve(strict=True)
    manifest_raw = manifest_path.read_bytes()
    sources[str(manifest_path)] = pin(manifest_raw)
    assert (len(manifest_raw), hashlib.sha256(manifest_raw).hexdigest()) == support.JAVA_SOURCE_MANIFEST
    value, binding_sha = fixture.fixture_binding(support)
    driver.HTP316_BUILD_BINDING = value
    driver.HTP316_BUILD_BINDING_SHA256 = binding_sha
    driver.HTP316_PRODUCT_BINDING = support.product(value, binding_sha)
    state = {**driver.HTP316_PRODUCT_BINDING, "controller_protocol": support.PROTOCOL,
             "controller_evidence_route": support.ROUTE, "controller_product_binding_sha256": binding_sha,
             "expected_profile": support.PROFILE, "expected_compute": "npu", "selection_mode": "general",
             "target_package": "com.philkes.notallyx", "target_user": 10}
    node = {"package": support.APP_PACKAGE, "class": "android.widget.TextView", "visible": True,
            "bounds": "10 10 700 100", "text": support.READINESS}
    rows = []
    process_attempts = []
    original_popen = subprocess.Popen
    def forbidden(*args, **kwargs):
        process_attempts.append(True)
        raise AssertionError("HOST fixture cannot start any child process")
    subprocess.Popen = forbidden
    def check(name, work):
        began = time.monotonic_ns()
        detail = work()
        rows.append({"name": name, "passed": True, "duration_ns": time.monotonic_ns() - began, "detail": detail})
    error = None
    try:
        def old_texts():
            texts = ["内置 HCSN 权重已核验 · 任务启动时核验 GPU · 无障碍已启用",
                     "本地模型已导入 · 无障碍已启用",
                     "本地模型已导入 · 本地视觉工具模式 · 无障碍已启用", "可以开始通用后台任务"]
            for text in texts:
                observed = {**node, "text": text}
                assert old.start_readiness_visible(observed, state) is True
                assert driver.start_readiness_visible(observed, state) is False
            return {"old_route_defect_reproduced": len(texts), "new_route_rejected": len(texts)}
        check("four_old_ready_strings_are_no_longer_accepted", old_texts)

        def typed_ready():
            assert driver.start_readiness_visible(node, state) is True
            for change in ({"expected_compute": "gpu"}, {"target_user": 0},
                           {"version_code": 568766026}, {"controller_product_binding_sha256": "0" * 64}):
                assert driver.start_readiness_visible(node, {**state, **change}) is False
            assert driver.start_readiness_visible({**node, "bounds": "0 0 721 1280"}, state) is False
            return {"typed_fixture_ready": True, "foreign_state_or_bounds_rejected": 5,
                    "actual_product_bound": False, "phone_readiness_observed": False}
        check("exact_htp_fixture_still_requires_product_route_and_bounds", typed_ready)
        root = args.out.resolve() / "HOST_SOURCE_LINEAGE_FIXTURE"
        (root / "sources").mkdir(parents=True)
        jar = root / "hepta-027-classes.jar"
        jar.write_bytes(b"HOST_FIXTURE_ONLY_NOT_A_COMPILED_JAR\n")
        raw_source = root / "sources/APP-INTEGRATION-SOURCE-r7.json"
        raw_source.write_bytes(manifest_raw)
        native_ref = {"path": "HOST_FIXTURE_NO_NATIVE_BUILD", **pin(b"HOST_FIXTURE_ONLY")}
        result = {"compiled_jar": package.file_id(jar), "native_complete": native_ref}
        lineage = {"schema": "hepta.027-distributed-source-lineage.v1",
                   "fixed_java_source_manifest": package.parse(manifest_raw),
                   "native_complete": native_ref, "compiled_jar": result["compiled_jar"],
                   "source_complete": False, "source_restoration_claimed": False}
        def actual_shape():
            inputs = package.Inputs()
            observed = binder.verified_java_lineage(package, support, inputs, lineage, result)
            assert observed == manifest_raw
            inputs.recheck()
            assert len(inputs.observed) == 2
            return {"manifest_raw": pin(observed), "actual_producer_embeds_json": True,
                    "compiled_jar_fixture": pin(jar.read_bytes()), "actual_java_build_claimed": False}
        check("producer_embedded_manifest_is_joined_to_exact_raw_source", actual_shape)

        def embedded_change():
            changed = copy.deepcopy(lineage)
            changed["fixed_java_source_manifest"]["schema"] = "HOST_ALTERED_EMBEDDED_JSON"
            return rejected(lambda: binder.verified_java_lineage(package, support, package.Inputs(), changed, result),
                            "EMBEDDED_JAVA_SOURCE_MANIFEST_DIFFERS")
        check("changed_embedded_manifest_is_rejected", embedded_change)

        def wrong_identity():
            changed = copy.deepcopy(lineage)
            changed["compiled_jar"]["sha256"] = "0" * 64
            one = rejected(lambda: binder.verified_java_lineage(package, support, package.Inputs(), changed, result),
                           "ACTUAL_SOURCE_LINEAGE_BINDING")
            raw_source.write_bytes(manifest_raw + b"\n")
            try:
                two = rejected(lambda: binder.verified_java_lineage(package, support, package.Inputs(), lineage, result),
                               "input pin differs")
            finally:
                raw_source.write_bytes(manifest_raw)
            return {"compiled_jar_join": one, "actual_raw_pin": two}
        check("wrong_compiled_jar_join_or_changed_raw_manifest_is_rejected", wrong_identity)
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        subprocess.Popen = original_popen
    after = {path: pin(Path(path).read_bytes()) for path in sources}
    passed = error is None and len(rows) == 5 and after == sources and not process_attempts
    report = {"schema": "hepta.027-controller-peer-review-fixes-host.v1", "scope": "HOST_FIXTURE_ONLY",
              "passed": passed, "checks": rows, "source_before": sources, "source_after": after,
              "error": error, "subprocess_attempts": len(process_attempts), "phone_operations": 0,
              "actual_signed_product_bound": False, "actual_java_build_claimed": False,
              "business_success_claimed": False, "old_ten_case_suite_rerun": False}
    raw = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
    (args.out / "RESULT.json").write_bytes(raw)
    print(json.dumps({"passed": passed, "checks": len(rows), "result": pin(raw), "error": error}, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
