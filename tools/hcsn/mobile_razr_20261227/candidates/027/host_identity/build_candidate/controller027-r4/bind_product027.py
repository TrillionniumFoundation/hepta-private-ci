#!/usr/bin/env python3
"""Bind actual signed 027 bytes to the reviewed HTP controller, without a phone.

This entry verifies an existing signature; it neither signs nor installs. Native
and package records and the APK must be actual files. SHA-only production
bindings or fabricated successful build inputs are not accepted.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import types

PACKAGER_PIN = (51687, "51a6187e08a06e5f51df0b53dcc7e2ea51c7294dcb14115a2bdadd8d71e32524")
SUPPORT_PIN = (9601, "a6ea7eccd0ab6d5178429db71552f427d4a510bc758df422ad65f7e7d31f2138")
SIGNATURE_MODE = "JAVA_APKSIGNER_JAR"
SIGNATURE_ADAPTER_PIN = (1637, "5749d18530c34efd5ea65efcddb9bb3f36b4ea267382fd7f9312156b44399941")
JAVA_SOURCE_MANIFEST_NAME = "APP-INTEGRATION-SOURCE-r8.json"
SCHEMA = "hepta.027-controller-product-binding-build.v1"
JNI = "lib/arm64-v8a/libhepta_leased316_htp.so"
ARTIFACT = "assets/hcsn/leased316-htp-artifacts.v1.json"
BUILD_IDENTITY = "assets/hepta-build-identity.json"
SIGNATURE_ENTRY = re.compile(r"META-INF/(?:MANIFEST\.MF|[A-Za-z0-9_-]{1,64}\.(?:SF|RSA|DSA|EC))", re.I)


def need(ok, message):
    if not ok:
        raise ValueError("HTP027_BIND_" + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def load_exact(path, expected, name):
    path = Path(path).resolve(strict=True)
    need(path.is_file() and not path.is_symlink(), "ORDINARY_SOURCE")
    raw = path.read_bytes()
    need((len(raw), sha(raw)) == expected, "REVIEWED_SOURCE_IDENTITY_" + name)
    module = types.ModuleType("hepta_exact_" + name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    need(path.read_bytes() == raw, "SOURCE_CHANGED_WHILE_LOADING")
    return module, raw


def payload_index(package, raw):
    """Compare every logical non-signature payload, including protected DEX."""
    contents = package.zip_items(raw)
    signature = {name: value for name, value in contents.items() if SIGNATURE_ENTRY.fullmatch(name)}
    need(len(signature) <= 16 and all(len(value) <= 4 * 1024 * 1024 for value in signature.values()),
         "BOUNDED_SIGNATURE_ENTRIES")
    payload = {name: value for name, value in contents.items() if name not in signature}
    return payload, {name: pin(value) for name, value in sorted(payload.items())}, signature


def verified_java_lineage(package, support, inputs, source_lineage, result):
    """The producer embeds parsed JSON; recover its actual pinned raw source."""
    need(type(source_lineage) is dict
         and source_lineage.get("schema") == "hepta.027-distributed-source-lineage.v1"
         and source_lineage.get("compiled_jar") == result.get("compiled_jar")
         and source_lineage.get("native_complete") == result.get("native_complete"),
         "ACTUAL_SOURCE_LINEAGE_BINDING")
    jar = inputs.check(source_lineage["compiled_jar"])
    source_manifest_raw = inputs.sibling(
        Path(jar).parent / "sources", JAVA_SOURCE_MANIFEST_NAME,
        {"bytes": support.JAVA_SOURCE_MANIFEST[0], "sha256": support.JAVA_SOURCE_MANIFEST[1]})
    need(package.parse(source_manifest_raw) == source_lineage.get("fixed_java_source_manifest"),
         "EMBEDDED_JAVA_SOURCE_MANIFEST_DIFFERS")
    return source_manifest_raw


def validate_build(package, support, inputs, complete_ref, signed_ref):
    complete_raw = inputs.read(complete_ref)
    complete = package.parse(complete_raw)
    need(complete.get("schema") == "hepta.027-unsigned-apk-complete.v1" and complete.get("passed") is True
         and complete.get("signed") is False and complete.get("installed") is False,
         "COMPLETED_UNSIGNED_027_BUILD")
    result_raw = inputs.read(complete["result"])
    result = package.parse(result_raw)
    need(result.get("schema") == "hepta.027-unsigned-apk-build.v1" and result.get("passed") is True
         and result.get("unsigned_apk_built") is True and result.get("signed") is False
         and result.get("installed") is False and result.get("version_code") == support.VERSION_CODE
         and result.get("version_name") == support.VERSION_NAME and result.get("original_inputs_unchanged") is True,
         "ACTUAL_NEW_PRODUCT_BUILD")
    inputs.check(result["builder"], PACKAGER_PIN)
    need(complete["apk"] == result["apk"] and result["apk"].get("signed") is False,
         "BUILD_COMPLETION_APK_REFERENCE")
    unsigned_raw = inputs.read(result["apk"], 512 * 1024 * 1024)
    signed_raw = inputs.read(signed_ref, 512 * 1024 * 1024)
    unsigned, unsigned_index, unsigned_signatures = payload_index(package, unsigned_raw)
    signed, signed_index, unused_signatures = payload_index(package, signed_raw)
    need(not unsigned_signatures and unsigned_index == signed_index and unsigned == signed,
         "SIGNED_APK_PAYLOAD_DELTA")
    need(signed_raw != unsigned_raw, "DISTINCT_ACTUAL_SIGNED_BYTES_REQUIRED")
    commands = result.get("commands")
    required = {"aapt-link", "zipalign", "alignment", "badging", "actual-original-apk-gates"}
    need(type(commands) is list and commands
         and all(type(row.get("returncode")) is int and row["returncode"] == 0
                 and row.get("timed_out") is False for row in commands)
         and all(sum(row.get("name") == name for row in commands) == 1 for name in required),
         "ORIGINAL_BUILD_COMMANDS_COMPLETED")
    for row in commands:
        inputs.read(row["stdout"], 32 * 1024 * 1024)
        inputs.read(row["stderr"], 32 * 1024 * 1024)
    for key in ("class_abi_closure", "dex_hia_closure"):
        gate = package.parse(inputs.read(result[key]))
        need(gate.get("passed") is True, "ORIGINAL_" + key.upper())
    native = package.load_native_build({"native_complete": result["native_complete"]}, inputs)
    need(signed[JNI] == native["jni"], "ACTUAL_BUILT_JNI_IN_SIGNED_APK")
    payload_raw = inputs.read(result["jni_qnn_payloads"])
    payloads = package.parse(payload_raw)
    need(payloads.get("schema") == "hepta.027-actual-jni-qnn-payloads.v1"
         and payloads.get("native_complete") == result["native_complete"]
         and payloads.get("native_source_manifest_sha256") == native["source_sha256"]
         and set(payloads.get("entries", {})) == package.ALLOWED_NEW_PAYLOADS,
         "EXACT_NATIVE_PAYLOAD_BUILD_RECORD")
    for name, expected in payloads["entries"].items():
        need(name in signed and pin(signed[name]) == expected, "SIGNED_NATIVE_PAYLOAD_" + name)
    manifest = package.parse(signed[ARTIFACT])
    observed_sdk = native["artifact"]["sdk"]
    expected_sdk = [{key: row[key] for key in ("domain", "name", "bytes", "sha256")} for row in observed_sdk]
    need(manifest.get("schema") == "hepta.leased316-htp-app-artifacts.v1"
         and manifest.get("sdk_build") == package.SDK_BUILD and manifest.get("model_sha256") == package.STEM
         and manifest.get("phone_head_sha256") == package.HEAD
         and manifest.get("receipt_schema") == "hepta.htp-dense-jni.receipt.v1"
         and manifest.get("sdk") == expected_sdk
         and manifest.get("jni") == {"name": package.JNI_NAME, **pin(signed[JNI]),
                                      "source_manifest_sha256": native["source_sha256"]},
         "ARTIFACT_MANIFEST_BINDING")
    for row in observed_sdk:
        native_name = ("lib/arm64-v8a/" if row["domain"] == "arm64"
                       else "assets/hcsn/leased316-htp/qnn237/dsp/") + row["name"]
        need(native_name in signed and pin(signed[native_name]) == {"bytes": row["bytes"], "sha256": row["sha256"]},
             "ACTUAL_SDK_LIBRARY_PAYLOAD")
    for name, expected in package.PROTECTED_PAYLOADS.items():
        need(name in signed and (len(signed[name]), sha(signed[name])) == expected, "FIXED_PROTECTED_PAYLOAD")
    identity = package.parse(signed[BUILD_IDENTITY])
    increment = identity.get("incremental027")
    need(identity.get("version_code") == support.VERSION_CODE and identity.get("version_name") == support.VERSION_NAME
         and type(increment) is dict and increment.get("native_complete") == result["native_complete"]
         and increment.get("jni_qnn_payloads") == result["jni_qnn_payloads"]
         and increment.get("original_source_manifest") == {"bytes": support.JAVA_SOURCE_MANIFEST[0],
                                                           "sha256": support.JAVA_SOURCE_MANIFEST[1]},
         "ACTUAL_SIGNED_BUILD_IDENTITY")
    source_lineage = package.parse(inputs.read(result["source_manifest"]))
    source_manifest_raw = verified_java_lineage(package, support, inputs, source_lineage, result)
    need((len(source_manifest_raw), sha(source_manifest_raw)) == support.JAVA_SOURCE_MANIFEST,
         "REVIEWED_JAVA_SOURCE_MANIFEST")
    inputs.recheck()
    return {"complete_raw": complete_raw, "result_raw": result_raw, "result": result,
            "signed_raw": signed_raw, "signed": signed, "payload_index": signed_index,
            "native": native, "payload_raw": payload_raw, "source_lineage": source_lineage}


def produce_binding(package, support, observed, signature):
    signed = observed["signed"]
    source = {"java_source_manifest": {"bytes": support.JAVA_SOURCE_MANIFEST[0], "sha256": support.JAVA_SOURCE_MANIFEST[1]},
              "proposal": {"bytes": support.PROPOSAL[0], "sha256": support.PROPOSAL[1]}}
    payload_raw = support.encoded(observed["payload_index"])
    result = observed["result"]
    product = {"package": support.APP_PACKAGE, "version_code": support.VERSION_CODE,
               "version_name": support.VERSION_NAME, "apk": pin(observed["signed_raw"])}
    model = {name: pin(signed["assets/hcsn/leased-stem/" + name])
             for name in ("leased-stem-java-f64.bin", "phone-readout-edited.f32le")}
    value = {"schema": support.BINDING_SCHEMA, "controller_protocol": support.PROTOCOL,
             "controller_evidence_route": support.ROUTE, "product": product,
             "deployment": {"apk_sha256": product["apk"]["sha256"], "jni_sha256": sha(signed[JNI]),
                            "artifact_manifest_sha256": sha(signed[ARTIFACT]), "app_uid": support.APP_UID,
                            "process_name": support.APP_PACKAGE},
             "model_payloads": model, "source_requirements": source,
             "build_evidence": {"unsigned_build_result": pin(observed["result_raw"]),
                                "unsigned_build_complete": pin(observed["complete_raw"]),
                                "native_build_complete": {"bytes": result["native_complete"]["bytes"],
                                                          "sha256": result["native_complete"]["sha256"]},
                                "jni_qnn_payloads": pin(observed["payload_raw"]),
                                "signed_apk_payloads": pin(payload_raw), "unsigned_apk_payloads": pin(payload_raw),
                                "build_identity": pin(signed[BUILD_IDENTITY]), "jni": pin(signed[JNI]),
                                "artifact_manifest": pin(signed[ARTIFACT])},
             "signature_verification": signature, "installation_observed": False,
             "phone_execution_observed": False, "business_success_claimed": False}
    raw = support.encoded(value)
    support.binding(value, sha(raw))
    return value, raw, payload_raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packager", type=Path, required=True)
    parser.add_argument("--support", type=Path, required=True)
    parser.add_argument("--support-sha256", required=True)
    parser.add_argument("--unsigned-complete", type=Path, required=True)
    parser.add_argument("--signed-apk", type=Path, required=True)
    parser.add_argument("--apksigner", type=Path, required=True)
    parser.add_argument("--apksigner-sha256", required=True)
    parser.add_argument("--java", type=Path, required=True)
    parser.add_argument("--java-sha256", required=True)
    parser.add_argument("--signature-adapter", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    need(re.fullmatch(r"[0-9a-f]{64}", args.support_sha256)
         and re.fullmatch(r"[0-9a-f]{64}", args.apksigner_sha256)
         and re.fullmatch(r"[0-9a-f]{64}", args.java_sha256), "EXPLICIT_TOOL_AND_SUPPORT_PINS")
    package, unused_package_raw = load_exact(args.packager, PACKAGER_PIN, "package027")
    need(args.support_sha256 == SUPPORT_PIN[1], "FIXED_REVIEWED_SUPPORT_PIN")
    support, unused_support_raw = load_exact(args.support, SUPPORT_PIN, "controller_support")
    signature_adapter, unused_signature_raw = load_exact(args.signature_adapter, SIGNATURE_ADAPTER_PIN, "signature_adapter")
    inputs = package.Inputs()
    complete_ref = package.file_id(args.unsigned_complete.resolve(strict=True))
    signed_ref = package.file_id(args.signed_apk.resolve(strict=True))
    tool_ref = package.file_id(args.apksigner.resolve(strict=True))
    java_ref = package.file_id(args.java.resolve(strict=True))
    adapter_ref = package.file_id(args.signature_adapter.resolve(strict=True))
    need(tool_ref["sha256"] == args.apksigner_sha256, "APKSIGNER_TOOL_IDENTITY")
    inputs.check(tool_ref)
    need(java_ref["sha256"] == args.java_sha256, "JAVA_TOOL_IDENTITY")
    inputs.check(java_ref, signature_adapter.JAVA_PIN)
    inputs.check(adapter_ref, SIGNATURE_ADAPTER_PIN)
    signature_argv = signature_adapter.verify_argv(java_ref, tool_ref, signed_ref)
    run = package.Run(args.out, [args.packager.resolve(strict=True), args.support.resolve(strict=True),
                                args.signature_adapter.resolve(strict=True), Path(java_ref["path"]).parent,
                                Path(complete_ref["path"]).parent, Path(signed_ref["path"]), Path(tool_ref["path"]).parent])
    report = {"schema": SCHEMA, "passed": False, "phone_operations": 0,
              "apk_signed_by_this_entry": False, "apk_installed": False, "business_success_claimed": False,
              "unsigned_complete": complete_ref, "signed_apk": signed_ref, "signature_tool": tool_ref,
              "signature_mode": SIGNATURE_MODE, "signature_java": java_ref, "signature_adapter": adapter_ref,
              "builder": package.file_id(Path(__file__).resolve(strict=True)),
              "packager": package.file_id(args.packager.resolve(strict=True)),
              "support": package.file_id(args.support.resolve(strict=True))}
    try:
        observed = validate_build(package, support, inputs, complete_ref, signed_ref)
        output = run.command("verify-existing-apk-signature", signature_argv, timeout=45)
        row = run.commands[-1]
        signature_adapter.admit_output(output, row)
        signature = {"tool": {"bytes": tool_ref["bytes"], "sha256": tool_ref["sha256"]},
                     "stdout": {"bytes": row["stdout"]["bytes"], "sha256": row["stdout"]["sha256"]},
                     "stderr": {"bytes": row["stderr"]["bytes"], "sha256": row["stderr"]["sha256"]},
                     "exit_code": row["returncode"], "timed_out": row["timed_out"], "apk_sha256": signed_ref["sha256"]}
        inputs.recheck()
        need(package.file_id(signed_ref["path"]) == signed_ref, "SIGNED_APK_CHANGED_DURING_VERIFICATION")
        binding, raw, payload = produce_binding(package, support, observed, signature)
        binding_path = run.write("CONTROLLER-PRODUCT-BINDING.json", raw)
        payload_path = run.write("SIGNED-APK-PAYLOADS.json", payload)
        for name in binding["model_payloads"]:
            run.write("model/" + name, observed["signed"]["assets/hcsn/leased-stem/" + name])
        run.write("htp-artifact-manifest.json", observed["signed"][ARTIFACT])
        report.update(passed=True, binding=package.file_id(binding_path), payload_index=package.file_id(payload_path),
                      expected_deployment=binding["deployment"], installed_verification_required=True,
                      explicit_protocol=support.PROTOCOL, explicit_route=support.ROUTE)
    except Exception as error:
        report.update(error_type=type(error).__name__, error=str(error))
    report["commands"] = run.commands
    report["observed_inputs"] = list(inputs.observed.values())
    result_path = run.write("RESULT.json", support.encoded(report))
    if report["passed"]:
        run.write("COMPLETE.json", support.encoded({"schema": SCHEMA + ".complete", "passed": True,
            "result": package.file_id(result_path), "binding": report["binding"], "phone_operations": 0,
            "installation_observed": False, "business_success_claimed": False}))
    print(json.dumps({"passed": report["passed"], "output": str(run.root), "error": report.get("error"),
                      "phone_operations": 0}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
