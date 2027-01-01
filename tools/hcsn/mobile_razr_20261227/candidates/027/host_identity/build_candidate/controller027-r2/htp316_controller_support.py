"""Pure admission and bounded collection for the explicit 027 HTP controller.

This module does not contact a phone, grant input authority, install an APK or
reconcile an old session. The inherited controller performs those checks. A
build binding is an expected installed identity, not installation evidence.
"""
import hashlib
import json
import re

PROTOCOL = "hepta.ordinary-owned-ui.htp316-027.v1"
ROUTE = "hepta.htp316.controller-evidence-route.v1"
BINDING_SCHEMA = "hepta.027-htp316-controller-product-binding.v1"
VERSION_CODE = 568766027
VERSION_NAME = "0.568766027.0-hcsn-local-bg"
APP_PACKAGE = "org.trillionnium.hepta.local"
APP_UID = 10481
PROFILE = "hepta-leased-stem-htp-fp32-f64-state316-notally"
READINESS = ("内置 HCSN 316 权重已核验 · 需手动选 NotallyX（工作资料） · "
             "启动时核验 NPU 与原任务期限 · 无障碍已启用")
STEM = (151768, "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6")
HEAD = (7952, "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929")
JAVA_SOURCE_MANIFEST = (12298, "905a6b40961e24f033f76a058271b5b067230bf1375ae3b799b21bf29bf941af")
PROPOSAL = (40506, "113d0462d7e63299eb06148884c394437e7912095db4a58eeb7012d306422286")
MAX_FILES = 2686
MAX_TOTAL_BYTES = 67108864  # Same aggregate ceiling as the inherited 026 collector.
MAX_NATIVE_RECORD_BYTES = 65536
MAX_TASK_RECORD_BYTES = 4194304


def need(ok, message):
    if not ok:
        raise ValueError("HTP027_" + message)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def digest(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def pin(value, expected=None):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and value["bytes"] > 0
         and digest(value["sha256"]), "EXACT_ARTIFACT_PIN")
    if expected is not None:
        need((value["bytes"], value["sha256"]) == expected, "FIXED_ARTIFACT_IDENTITY")
    return value


def binding(value, expected_sha256):
    """Refuse an unbound preview and all self-reported receipt substitutions."""
    fields = {"schema", "controller_protocol", "controller_evidence_route", "product",
              "deployment", "model_payloads", "source_requirements", "build_evidence",
              "signature_verification", "installation_observed", "phone_execution_observed",
              "business_success_claimed"}
    need(type(value) is dict and set(value) == fields and digest(expected_sha256),
         "ACTUAL_SIGNED_PRODUCT_BINDING_REQUIRED")
    need(hashlib.sha256(encoded(value)).hexdigest() == expected_sha256, "PRODUCT_BINDING_BYTES_CHANGED")
    need(value["schema"] == BINDING_SCHEMA and value["controller_protocol"] == PROTOCOL
         and value["controller_evidence_route"] == ROUTE, "NEW_CONTROLLER_DOMAIN")
    product = value["product"]
    need(type(product) is dict and set(product) == {"package", "version_code", "version_name", "apk"}
         and product["package"] == APP_PACKAGE and type(product["version_code"]) is int
         and product["version_code"] == VERSION_CODE and product["version_name"] == VERSION_NAME,
         "EXACT_NEW_PRODUCT")
    pin(product["apk"])
    deployed = value["deployment"]
    need(type(deployed) is dict and set(deployed) == {"apk_sha256", "jni_sha256", "artifact_manifest_sha256",
                                                   "app_uid", "process_name"}
         and all(digest(deployed[name]) for name in ("apk_sha256", "jni_sha256", "artifact_manifest_sha256"))
         and deployed["apk_sha256"] == product["apk"]["sha256"]
         and type(deployed["app_uid"]) is int and deployed["app_uid"] == APP_UID
         and deployed["process_name"] == APP_PACKAGE, "EXPECTED_APP_UID_AND_ARTIFACTS")
    model = value["model_payloads"]
    need(type(model) is dict and set(model) == {"leased-stem-java-f64.bin", "phone-readout-edited.f32le"},
         "EXACT_BASELINE_MODEL_PAYLOADS")
    pin(model["leased-stem-java-f64.bin"], STEM)
    pin(model["phone-readout-edited.f32le"], HEAD)
    source = value["source_requirements"]
    need(type(source) is dict and set(source) == {"java_source_manifest", "proposal"}, "EXACT_SOURCE_REQUIREMENTS")
    pin(source["java_source_manifest"], JAVA_SOURCE_MANIFEST)
    pin(source["proposal"], PROPOSAL)
    evidence = value["build_evidence"]
    names = {"unsigned_build_result", "unsigned_build_complete", "native_build_complete", "jni_qnn_payloads",
             "signed_apk_payloads", "unsigned_apk_payloads", "build_identity", "jni", "artifact_manifest"}
    need(type(evidence) is dict and set(evidence) == names, "EXACT_BUILD_EVIDENCE")
    for item in evidence.values():
        pin(item)
    need(evidence["signed_apk_payloads"] == evidence["unsigned_apk_payloads"]
         and evidence["jni"]["sha256"] == deployed["jni_sha256"]
         and evidence["artifact_manifest"]["sha256"] == deployed["artifact_manifest_sha256"],
         "SIGNED_PAYLOAD_AND_NATIVE_BINDING")
    verify = value["signature_verification"]
    need(type(verify) is dict and set(verify) == {"tool", "stdout", "stderr", "exit_code", "timed_out", "apk_sha256"}
         and type(verify["exit_code"]) is int and verify["exit_code"] == 0 and verify["timed_out"] is False
         and verify["apk_sha256"] == product["apk"]["sha256"], "COMPLETED_SIGNATURE_VERIFICATION")
    pin(verify["tool"])
    pin(verify["stdout"])
    stderr = verify["stderr"]
    need(type(stderr) is dict and set(stderr) == {"bytes", "sha256"} and type(stderr["bytes"]) is int
         and stderr["bytes"] >= 0 and digest(stderr["sha256"]), "SIGNATURE_STDERR_IDENTITY")
    need(all(value[key] is False for key in ("installation_observed", "phone_execution_observed", "business_success_claimed")),
         "BUILD_BINDING_IS_NOT_DEVICE_OR_BUSINESS_PROOF")
    return value


def product(value, expected_sha256):
    current = binding(value, expected_sha256)["product"]
    return {"version_code": current["version_code"], "version_name": current["version_name"],
            "apk_sha256": current["apk"]["sha256"]}


def require_product(state, value, expected_sha256):
    expected = product(value, expected_sha256)
    need(type(state) is dict and all(type(state.get(k)) is type(v) and state[k] == v for k, v in expected.items()),
         "EXACT_SIGNED_PRODUCT_EXPECTATION")
    return expected


def require_state(state, value, expected_sha256):
    require_product(state, value, expected_sha256)
    need(state.get("controller_protocol") == PROTOCOL and state.get("controller_evidence_route") == ROUTE
         and state.get("controller_product_binding_sha256") == expected_sha256,
         "NEW_SESSION_AND_BINDING_REQUIRED")


def readiness(node, state, value, expected_sha256, selected):
    try:
        require_state(state, value, expected_sha256)
    except ValueError:
        return False
    if not (selected(state) and type(node) is dict and node.get("text") == READINESS
            and node.get("package") == APP_PACKAGE and node.get("class") == "android.widget.TextView"
            and node.get("visible") is True):
        return False
    match = re.fullmatch(r"(-?\d+) (-?\d+) (-?\d+) (-?\d+)", str(node.get("bounds")))
    if match is None:
        return False
    left, top, right, bottom = map(int, match.groups())
    return 0 <= left < right <= 720 and 0 <= top < bottom <= 1280


def read_limit(relative, state, consumer):
    need(consumer.allowed_path(relative, state), "BOUND_ORIGINAL_READ_PATH")
    return MAX_NATIVE_RECORD_BYTES if "/hcsn-model-runs-v1/" in relative else MAX_TASK_RECORD_BYTES


def collect(terminal, state, data, capture, consumer):
    """Expand only the typed original HTP schema, with inherited byte ceiling."""
    need(consumer.c.ROUTE == ROUTE and consumer.PROFILE == PROFILE and consumer.MAX_FILES == MAX_FILES
         and consumer.c.MAX_NATIVE_RECEIPTS == 12 * (consumer.c.MAX_CANDIDATES + 4) + 3
         and MAX_FILES == 256 + consumer.c.MAX_NATIVE_RECEIPTS + 3, "REVIEWED_HTP_COUNT_SCHEMA")
    need(consumer.applies(terminal, state), "TYPED_ORIGINAL_NOTALLY_TERMINAL")
    paths = consumer.bind_paths(terminal, state)
    need(type(paths) is list and len(paths) <= MAX_FILES and len(paths) == len(set(paths))
         and paths == consumer.paths_for(terminal, state.get("general_task_id")), "EXACT_LINKED_PATH_CLOSURE")
    total = 0
    missing = []
    for relative in paths:
        maximum = read_limit(relative, state, consumer)
        record = data["files"].get(relative)
        if record is None:
            record = capture(relative, htp316_original=True)
        if record is None:
            missing.append(relative)
            continue
        need(type(record) is dict and type(record.get("bytes")) is int and 0 < record["bytes"] <= maximum,
             "ORIGINAL_RECORD_BYTE_BOUND")
        total += record["bytes"]
        need(total <= MAX_TOTAL_BYTES, "ORIGINAL_AGGREGATE_BYTE_BOUND")
    need(paths == consumer.bind_paths(terminal, state), "PATH_CLOSURE_CHANGED_DURING_COLLECTION")
    data["htp316_collection"] = {"schema": "hepta.027-htp316-original-collection.v1",
        "linked_count": len(paths), "linked_bytes": total, "missing_paths": missing,
        "maximum_files": MAX_FILES, "maximum_total_bytes": MAX_TOTAL_BYTES,
        "closure_complete": not missing, "business_success_claimed": False,
        "model_generation": state.get("leased_htp316_model_generation")}
    need(not missing, "ORIGINAL_LINKED_RECORD_MISSING")
    return data["htp316_collection"]
