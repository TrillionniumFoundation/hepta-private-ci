"""Pure admission and bounded collection for the explicit 027 HTP controller.

This module does not contact a phone, grant input authority, install an APK or
reconcile an old session. The inherited controller performs those checks. A
build binding is an expected installed identity, not installation evidence.
"""
import hashlib
import json
import re

PROTOCOL = 'hepta.ordinary-owned-ui.htp316-032-functional.cohort1.v1'
ROUTE = "hepta.htp316.controller-evidence-route.v1"
BINDING_SCHEMA = 'hepta.032-functional-controller-product-binding.v1'
VERSION_CODE = 568766032
VERSION_NAME = '0.568766032.0-hcsn-local-bg'
APP_PACKAGE = "org.trillionnium.hepta.local"
APP_UID = 10481
PROFILE = "hepta-leased-stem-htp-fp32-f64-state316-notally"
READINESS = ("内置 HCSN 316 权重已核验 · 需手动选 NotallyX（工作资料） · "
             "启动时核验 NPU 与原任务期限 · 无障碍已启用")
STEM = (151768, "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6")
HEAD = (7952, "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929")
JAVA_SOURCE_MANIFEST = (14912, "f8f37b14ed4f8d53b8df05a64824553cd37c1300ac50cdafad5e7375d9becd42")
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
              "business_success_claimed", "functional_successor"}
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
    require_functional_successor(value)
    return value


def require_functional_successor(value):
    successor=value['functional_successor']
    need(type(successor) is dict and set(successor)=={'schema','parent_native_product','parent_binding_sha256',
         'parent028_apk','parent029_apk','parent030_apk','build_parent031_apk','native_build_evidence_is_inherited','proof'}
         and successor['schema']=='hepta.032-functional-native-inheritance.v1'
         and successor['parent_binding_sha256']=='40cc7e808c5d1ee5a56a2a5cf331450836fbb02cc68ced0eff86e91e29edc835'
         and successor['native_build_evidence_is_inherited'] is True,'EXACT_FUNCTIONAL_SUCCESSOR')
    need(successor['parent_native_product']=={'package':APP_PACKAGE,'version_code':568766027,
         'version_name':'0.568766027.0-hcsn-local-bg','apk':{'bytes':110207648,
         'sha256':'7a465f43e4a677e1f1f563c0eeb3a5204182affc8d82c21c0ef34d738c873e50'}}
         and successor['parent028_apk']=={'bytes':110207648,
         'sha256':'dd2848d9c394215dfc5b36f700cd287d63047f77d4f6b2959fbffd125a15d6c8'}
         and successor['parent029_apk']=={'bytes': 110207648, 'sha256': '6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4'}
         and successor['parent030_apk']=={'bytes': 110211744, 'sha256': 'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'}
         and successor['build_parent031_apk']=={'bytes': 110215840, 'sha256': 'bfae992185e38318809f70cf5a29f9c5eefe6339e4ca6df7c204858a8da7f6da'},'EXACT_PARENT_LINEAGE')
    proof=successor['proof']
    need(hashlib.sha256(encoded(proof)).hexdigest()=='e292a408adc29ed185f51ca8a1108c08caff1c1a42620ddeaced39be804eb70e'
         and proof['schema']=='hepta.functional032.readonly-successor-proof.v1' and proof['passed'] is True,
         'FROZEN_ACTUAL_FUNCTIONAL_PACKAGE_PROOF')
    need(proof['product']==value['product'] and proof['functional_scope']['scope']=='FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE'
         and value['product']['apk']=={'bytes': 110232224, 'sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'},'ACTUAL_FUNCTIONAL032_PRODUCT')
    def short_ref(ref):
        need(type(ref) is dict and set(ref)=={'path','bytes','sha256'}
             and type(ref['path']) is str and ref['path'].startswith('/'),'ABSOLUTE_ACTUAL_REFERENCE')
        return pin({key:ref[key] for key in ('bytes','sha256')})
    refs=proof['actual_refs'];evidence=value['build_evidence'];verify=proof['signature_verification']
    need(short_ref(refs['signed_apk'])==value['product']['apk']
         and short_ref(refs['build_result'])==evidence['unsigned_build_result']
         and short_ref(refs['build_complete'])==evidence['unsigned_build_complete']
         and short_ref(proof['payload_manifest_pin'])==evidence['signed_apk_payloads'],'ACTUAL032_EVIDENCE_JOIN')
    identity=proof['build_identity_pin']
    need(set(identity)=={'entry','bytes','sha256'} and identity['entry']=='assets/hepta-build-identity.json'
         and pin({k:identity[k] for k in ('bytes','sha256')})==evidence['build_identity'],'FUNCTIONAL_BUILD_IDENTITY')
    need(all(verify[k]==value['signature_verification'][k] for k in ('stdout','stderr','exit_code','timed_out','apk_sha256'))
         and short_ref(verify['tool'])==value['signature_verification']['tool'],'EXACT_ORIGINAL_SIGNATURE_EVIDENCE')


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
