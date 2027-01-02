"""Explicit 027 HTP316 receipt contract. No inference, inputs, cleanup or task authority.

Shared fixed-model parsing and numerical/source checks are verbatim extracts of
pinned original GPU primitives. Backend admission and receipts are independent.
"""
import hashlib
import json
import math
import re
import struct
from typing import NamedTuple

def need(ok, why):
    if not ok:
        raise ValueError("HTP316_PROOF_" + why)

PACKAGE="com.philkes.notallyx"

STATE_ABI="hepta.leased-stem-state-owner.316f64.v1"

FEATURE_ABI="hepta.phone-neutral32-owned-notally.v1"

ARCH="hepta.leased-stem.2x64-state316-f64.v1"

STEM_SHA="101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"

HEAD_SHA="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"

CORE_PAYLOAD_SHA="58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09"

HIA_LIBRARY_SHA="3bd6d71f607ff5fa3a66b1332ef7c2675a9ba6fcec299062ab1a8e959ac9fa96"

HIA_CODE_SHA="cb5c756fca80149844093de0ffaa65fb1c8e706c2d15bcb9ecedb3e65db884ad"

ID=r"[0-9a-f]{32}"

UUID=r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"

DIGEST=r"[0-9a-f]{64}"

MAX_CANDIDATES=198

MAX_TRACE_EVENTS=219

def integer(v):return type(v) is int

def finite(v):
    if type(v) not in (int,float):return False
    try:return math.isfinite(v)
    except OverflowError:return False

def digest(v):return type(v) is str and re.fullmatch(DIGEST,v) is not None

def exact_id(v):return type(v) is str and re.fullmatch(ID,v) is not None

def uuid(v):return type(v) is str and re.fullmatch(UUID,v) is not None

def sha(raw):return hashlib.sha256(raw).hexdigest()

def text_sha(value):return sha(value.encode("utf-8","strict"))

def equal_fields(value,expected,label):
    need(type(value) is dict and all(type(value.get(k)) is type(v) and value[k]==v
                                    for k,v in expected.items()),label)

def f32(value):
    need(finite(value),"FINITE_F32_INPUT")
    try:out=struct.unpack("<f",struct.pack("<f",value))[0]
    except (OverflowError,struct.error):raise ValueError("LEASED316_PROOF_F32_RANGE")
    need(math.isfinite(out),"FINITE_F32_RESULT")
    return out

def vector(values,size,f32_values=False):
    need(type(values) is list and len(values)==size and all(finite(x) for x in values),"FINITE_VECTOR_"+str(size))
    if f32_values:need(all(f32(x)==x for x in values),"STORED_F32_VECTOR")
    return values

def identity(*fields):
    h=hashlib.sha256()
    for field in fields:
        raw=field.encode("utf-8","strict");h.update(struct.pack("<I",len(raw)));h.update(raw)
    return h.hexdigest()

class ModelSpec(NamedTuple):
    core_payload_sha:str
    original_readout_sha:str
    original_readout_revision:str
    dense_weights_sha:str
    initial_boundary:float
    initial_ready:float
    phone:tuple

def load_model(stem,head):
    need(type(stem) is bytes and len(stem)==151768 and sha(stem)==STEM_SHA,"STEM_PAYLOAD_PIN")
    need(type(head) is bytes and len(head)==7952 and sha(head)==HEAD_SHA,"PHONE_HEAD_PIN")
    offset=0
    def take(n):
        nonlocal offset
        need(integer(n) and 0<=n<=len(stem)-offset,"PAYLOAD_RANGE")
        value=stem[offset:offset+n];offset+=n;return value
    def number():return struct.unpack("<i",take(4))[0]
    def text():
        n=number();need(0<n<=16384,"PAYLOAD_TEXT_BOUND");return take(n).decode("utf-8","strict")
    need(take(8)==b"HCSNLSJ1" and number()==1,"PAYLOAD_VERSION")
    start=offset;dims=tuple(number() for _ in range(7))
    need(dims==(32,64,2,28,15,71,316),"PAYLOAD_DISTINCT_316_ABI")
    exact=number();need(exact==1,"EXACT_RECEIPT_PROFILE")
    config=struct.unpack("<6d",take(48));need(all(math.isfinite(x) for x in config),"PAYLOAD_CONFIG_FINITE")
    need(offset-start==80,"PAYLOAD_NUMERIC_HEADER")
    core=hashlib.sha256(b"HCSNLSJ1CORE\n");core.update(stem[start:offset])
    need(number()==10,"PAYLOAD_METADATA_COUNT")
    metadata=[text() for _ in range(10)]
    for index in (5,7):
        data=metadata[index].encode();core.update(struct.pack("<I",len(data)));core.update(data)
    names=["input_projection.weight","input_projection.bias"]
    for layer in range(2):
        for site in ("drive","time","gate","out"):
            names.extend(["blocks.%d.%s.weight"%(layer,site),"blocks.%d.%s.bias"%(layer,site)])
    names.extend(["readout","rates","memory_weights"])
    need(number()==len(names),"PAYLOAD_ARRAY_COUNT")
    dense=[];readout=None;counts=[0,0]
    for index,name in enumerate(names):
        array_start=offset;need(text()==name,"PAYLOAD_ARRAY_NAME")
        dtype,rank=number(),number()
        shape=(64,32) if index==0 else (28,71) if index==18 else (15,) if index>=19 else (64,) if index%2 else (64,64)
        need(dtype==(2 if index>=19 else 1) and rank==len(shape)
             and tuple(number() for _ in shape)==shape,"PAYLOAD_ARRAY_LAYOUT")
        count=math.prod(shape);need(number()==count and number()==count*(8 if dtype==2 else 4),"PAYLOAD_ARRAY_BYTES")
        raw=take(count*(8 if dtype==2 else 4))
        values=struct.unpack("<"+("d" if dtype==2 else "f")*count,raw)
        need(all(math.isfinite(x) for x in values),"PAYLOAD_COEFFICIENT_FINITE")
        counts[dtype-1]+=count
        if index==18:readout=raw
        else:core.update(stem[array_start:offset])
        if index<19:dense.append(raw)
    need(offset==len(stem) and counts==[37380,30] and core.hexdigest()==CORE_PAYLOAD_SHA,"COMPLETE_PAYLOAD_CORE")
    phone=struct.unpack("<1988f",head)
    need(all(math.isfinite(x) for x in phone),"FINITE_PHONE_COEFFICIENTS")
    need(all(x==0 for i,x in enumerate(phone) if i//71 not in (21,22,23) or i%71 in (68,69)),"PROTECTED_PHONE_COEFFICIENTS")
    return ModelSpec(core.hexdigest(),sha(readout),metadata[6],sha(b"".join(dense)+head),config[3],config[4],phone)

def initial_state_sha(core_id,spec):
    need(digest(core_id) and type(spec) is ModelSpec,"INITIAL_MODEL_ID")
    core=core_id.encode();values=[spec.initial_boundary]*128+[spec.initial_ready]*128+[.5]*60
    raw=struct.pack("<I",len(core))+core+struct.pack("<qdiq",0,0.0,0,-1)+struct.pack("<316d",*values)
    return sha(b"hepta.leased-state316-f64.v1\n"+raw)

def display_lease_sha(binding):
    fields=[binding["task_id"],binding["owner_sha256"],binding["generation"],str(binding["display_id"])]
    return text_sha("hepta.mobi047.display-binding.v1\n"+"".join(str(len(v))+":"+v+"\n" for v in fields))

def phone_readout(features,heads,spec):
    vector(features,71);vector(heads,28,True)
    x=[f32(v) for v in features]
    need(features[68] in (-1,0,1) and features[69] in (0,1) and features[70]==1
         and features[69]==int(features[68]==0),"FEATURE_RECEIPT_AND_BIAS")
    # This shared conservative FP32 multiply/add-or-contraction error bound
    # checks stored HTP readouts on HOST. It does not run phone inference or
    # assert that this route uses a GPU shader or measures hardware precision.
    eps=2.0**-24;gamma=(142*eps)/(1-142*eps)
    max_error=0.0
    for row in range(28):
        w=spec.phone[row*71:(row+1)*71]
        if row not in (21,22,23):
            need(heads[row]==0,"PROTECTED_PHONE_HEAD_ZERO");continue
        products=[a*b for a,b in zip(w,x)]
        exact=math.fsum(products);scale=math.fsum(abs(v) for v in products)
        error=abs(heads[row]-exact);bound=gamma*scale+142*(2.0**-149)
        need(math.isfinite(exact) and math.isfinite(bound) and error<=bound,"STORED_PHONE_READOUT_CONSISTENCY")
        max_error=max(max_error,error)
    return max_error

def strict_json(raw,maximum=4194304):
    need(type(raw) is bytes and 0<len(raw)<=maximum,"COMPLETE_JSON_BYTES")
    def unique(pairs):
        result={}
        for key,value in pairs:
            need(key not in result,"DUPLICATE_JSON_KEY")
            result[key]=value
        return result
    def number(text):
        value=float(text);need(math.isfinite(value),"FINITE_JSON_NUMBER");return value
    def constant(text):raise ValueError("LEASED316_PROOF_NONFINITE_JSON_CONSTANT")
    value=json.loads(raw.decode("utf-8","strict"),object_pairs_hook=unique,
                     parse_float=number,parse_constant=constant)
    need(type(value) is dict,"JSON_OBJECT")
    return value


PROFILE = "hepta-leased-stem-htp-fp32-f64-state316-notally"
SCHEMA = "hepta.local-runtime.leased-stem-htp316.v1"
BACKEND = "QNN237-HTP-custom-scalar-FP32"
SDK_BUILD = "v2.37.0.250724175447_124859"
MODEL_SCHEMA = "hepta.leased-stem-htp-owned-model-evidence.v1"
TRACE_SCHEMA = "hepta.leased-stem-htp-owned-state-trace.v1"
POLICY_SCHEMA = "hepta.leased-stem-htp-owned-notally-policy.v1"
BINDING_SCHEMA = "hepta.leased316-htp-runtime-binding.v1"
NATIVE_SCHEMA = "hepta.htp-dense-jni.receipt.v1"
HOLDER_SCHEMA = "hepta.htp-dense-java-owner.v1"
ROUTE = "hepta.htp316.controller-evidence-route.v1"
MAX_FORWARDS = MAX_CANDIDATES + 4
MAX_NATIVE_RECEIPTS = 12 * MAX_FORWARDS + 3
MAX_FILES = 256 + MAX_NATIVE_RECEIPTS + 3
RUNTIME = {
    "schema": SCHEMA, "model_profile": PROFILE, "compute": "npu",
    "stem_payload_sha256": STEM_SHA, "phone_head_sha256": HEAD_SHA,
    "phone_head_revision": "masked-independent-r2", "feature_abi": FEATURE_ABI,
    "state_abi": STATE_ABI, "input_values": 32, "state_values": 316,
    "state_scalar": "f64", "original_outputs": 28, "phone_outputs": 28,
    "worker_threads": 1, "workflow_scope": "owned-notally-only", "backend": BACKEND,
    "sdk_build": SDK_BUILD, "artifact_manifest_schema": "hepta.leased316-htp-app-artifacts.v1",
    "cancellation": "original-owner-retire-and-drain",
}


class Deployment(NamedTuple):
    """Independent installed-artifact observations supplied by the new controller.

    These values must not be copied from an unvalidated task receipt. This
    consumer has no device access and cannot itself establish installation.
    """
    apk_sha256: str
    jni_sha256: str
    artifact_manifest_sha256: str
    app_uid: int
    process_name: str


def deployment(value):
    need(type(value) is Deployment and all(digest(x) for x in value[:3]), "DEPLOYMENT_ARTIFACT_PINS")
    need(integer(value.app_uid) and 10000 <= value.app_uid < 2**31,
         "INSTALLED_APP_UID_NOT_SHELL")
    need(type(value.process_name) is str and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", value.process_name),
         "ACTUAL_MAIN_APP_PROCESS")
    return value


def admitted(profile, compute, package, user, mode):
    return (profile == PROFILE and compute == "npu" and package == PACKAGE
            and type(user) is int and user == 10 and mode == "general")


def selected(state):
    return (type(state) is dict and state.get("controller_evidence_route") == ROUTE
            and state.get("selection_mode") == "general"
            and admitted(state.get("expected_profile"), state.get("expected_compute"),
                         state.get("target_package"), state.get("target_user"), "general"))


def runtime_configuration(value):
    need(type(value) is dict and set(value) == set(RUNTIME), "EXACT_HTP_RUNTIME_FIELDS")
    equal_fields(value, RUNTIME, "EXACT_HTP_RUNTIME_VALUES")
    return dict(value)


_BINDING_FIELDS = {
    "schema", "task_id", "worker_generation", "runtime_generation", "runtime_config_sha256",
    "owner_sha256", "display_lease_sha256", "display_id", "background_generation", "target_package",
    "original_task_deadline_elapsed_ms", "model_profile", "stem_sha256", "phone_head_sha256",
    "backend", "sdk_build", "apk_sha256", "jni_sha256", "artifact_manifest_sha256", "process_name",
    "app_uid", "owner_pid", "owner_tid", "owner_thread_id", "grants_action_authority", "cleanup_authority",
}


def runtime_binding(raw, binding, generation, installed):
    installed = deployment(installed)
    value = strict_json(raw, 65536)
    need(set(value) == _BINDING_FIELDS, "EXACT_RUNTIME_BINDING_FIELDS")
    expected = {
        "schema": BINDING_SCHEMA, "task_id": binding["task_id"], "worker_generation": generation,
        "runtime_generation": binding["runtime_generation"], "runtime_config_sha256": binding["runtime_config_sha256"],
        "owner_sha256": binding["owner_sha256"], "display_lease_sha256": display_lease_sha(binding),
        "display_id": binding["display_id"], "background_generation": binding["generation"],
        "target_package": PACKAGE, "original_task_deadline_elapsed_ms": binding["original_work_deadline"],
        "model_profile": PROFILE, "stem_sha256": STEM_SHA, "phone_head_sha256": HEAD_SHA,
        "backend": BACKEND, "sdk_build": SDK_BUILD, "apk_sha256": installed.apk_sha256,
        "jni_sha256": installed.jni_sha256, "artifact_manifest_sha256": installed.artifact_manifest_sha256,
        "process_name": installed.process_name, "app_uid": installed.app_uid,
        "grants_action_authority": False, "cleanup_authority": False,
    }
    equal_fields(value, expected, "ORIGINAL_HTP_RUNTIME_BINDING")
    for key in ("task_id", "worker_generation", "runtime_generation"):
        need(exact_id(value[key]), "BINDING_ID_" + key)
    need(uuid(value["background_generation"]), "BINDING_UUID_background_generation")
    for key in ("owner_pid", "owner_tid", "owner_thread_id"):
        need(integer(value[key]) and 0 < value[key] < 2**63, "BINDING_THREAD_" + key)
    need(value["display_id"] > 1 and value["original_task_deadline_elapsed_ms"] > 0,
         "BOUND_VIRTUAL_DISPLAY_AND_DEADLINE")
    return value, sha(raw)


def runtime_ids(profile, spec, binding_sha, installed):
    installed = deployment(installed)
    need(type(spec) is ModelSpec and type(profile) is str and 0 < len(profile.encode()) <= 8192,
         "HTP_RUNTIME_PROFILE_BOUND")
    rows = profile.split("\n")
    prefix = ["htp-custom-scalar-f32-input-and-dense-f64-state-StrictMath-v1",
              "explicit-htp-custom-scalar-f32-owner-v1", "backend=" + BACKEND,
              "sdk=" + SDK_BUILD, "jni_sha256=" + installed.jni_sha256,
              "artifact_manifest_sha256=" + installed.artifact_manifest_sha256,
              "runtime_binding_sha256=" + binding_sha]
    need(len(rows) == 11 and rows[:7] == prefix, "EXACT_HTP_RUNTIME_PROFILE")
    for row, key in zip(rows[7:], ("java.vm.name", "java.vm.version", "java.runtime.version", "os.arch")):
        need(row.startswith(key + "=") and 0 < len(row[len(key) + 1:]) <= 2048 and "\r" not in row,
             "ACTUAL_ANDROID_RUNTIME_PROPERTY")
    need(rows[7] == "java.vm.name=Dalvik" and rows[10] == "os.arch=aarch64", "ANDROID_APP_NOT_HOST_FIXTURE")
    core = identity("HCSNLSG1-PHONE-RUNTIME-CORE", spec.core_payload_sha, profile)
    head = identity("HCSN-PHONE-EFFECT-HEAD", core, "hepta.phone-effect-support-28x71.v1", HEAD_SHA)
    model = identity("HCSNLSG1-PHONE-COMBINED-MODEL", core, spec.original_readout_revision,
                     spec.original_readout_sha, head)
    return {"core_id": core, "phone_head_id": head, "model_id": model,
            "dense_profile": "\n".join(rows[1:7])}


def model_identity(value, binding, generation, spec, runtime, runtime_sha, installed, thread=None):
    expected = {
        "schema": MODEL_SCHEMA, "task_id": binding["task_id"], "worker_generation": generation,
        "runtime_generation": binding["runtime_generation"], "runtime_config_sha256": binding["runtime_config_sha256"],
        "model_profile": PROFILE, "architecture": ARCH, "stem_sha256": STEM_SHA, "phone_head_sha256": HEAD_SHA,
        "feature_abi": FEATURE_ABI, "state_abi": STATE_ABI, "input_features": 32, "state_values": 316,
        "state_scalar": "f64", "original_output_heads": 28, "independent_phone_output_heads": 28,
        "compute": "npu", "backend": BACKEND, "dense_scalar": "f32", "state_arithmetic": "Java StrictMath f64",
        "cpu_dense_fallback": False, "npu_configuration_selected": True, "legacy_state64_used": False,
        "hardware_precision_observed": False, "deadline_guarantees_call_return": False,
        "external_model_used": False, "old_llm_used": False, "process_started": False,
        "created_android_window": False, "grants_action_authority": False,
        "owner_sha256": binding["owner_sha256"], "display_id": binding["display_id"],
        "display_lease_sha256": display_lease_sha(binding), "background_generation": binding["generation"],
        "package_name": PACKAGE, "original_task_deadline_elapsed_ms": binding["original_work_deadline"],
        "hia316_loaded": True, "hia316_library_sha256": HIA_LIBRARY_SHA, "hia316_code_sha256": HIA_CODE_SHA,
        "runtime_binding_sha256": runtime_sha, "last_cleanup_error": None,
        "native_receipt_journal": "HTP-<native-call-sequence>-<operation>.json",
        "native_hardware_counts_inferred_from_model_forwards": False,
    }
    equal_fields(value, expected, "EXACT_HTP_MODEL_IDENTITY")
    owner_thread = value.get("owner_thread_id")
    need(integer(owner_thread) and owner_thread == runtime["owner_thread_id"]
         and (thread is None or owner_thread == thread), "SAME_JAVA_OWNER_THREAD")
    need("actual_gpu_forward_calls" not in value and "npu_claimed" not in value,
         "NO_OLD_GPU_MODEL_EVIDENCE_KEYS")
    ids = runtime_ids(value.get("runtime_profile"), spec, runtime_sha, installed)
    need(value.get("model_id") == ids["model_id"], "COMBINED_HTP_MODEL_ID")
    return ids, owner_thread

