"""Exact state316 HOST receipt primitives; no Android input or numerical fallback.

These checks consume the new mixed-GLES phone ABI. State64 records are a
different domain. Model payload parsing verifies identity, not task authority.
"""
import hashlib
import json
import math
import re
import struct
from typing import NamedTuple

PROFILE="hepta-leased-stem-gles31-f64-state316-notally"
PACKAGE="com.philkes.notallyx"
SCHEMA="hepta.local-runtime.leased-stem-phone.v1"
STATE_ABI="hepta.leased-stem-state-owner.316f64.v1"
FEATURE_ABI="hepta.phone-neutral32-owned-notally.v1"
ARCH="hepta.leased-stem.2x64-state316-f64.v1"
BACKEND="Adreno-GLES31-dense-F64-state-phone-head"
STEM_SHA="101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
HEAD_SHA="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
CORE_PAYLOAD_SHA="58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09"
HIA_LIBRARY_SHA="3bd6d71f607ff5fa3a66b1332ef7c2675a9ba6fcec299062ab1a8e959ac9fa96"
HIA_CODE_SHA="cb5c756fca80149844093de0ffaa65fb1c8e706c2d15bcb9ecedb3e65db884ad"
MODEL_SCHEMA="hepta.leased-stem-owned-model-evidence.v2"
TRACE_SCHEMA="hepta.leased-stem-owned-state-trace.v1"
POLICY_SCHEMA="hepta.leased-stem-owned-notally-policy.v2"
ID=r"[0-9a-f]{32}"
UUID=r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
DIGEST=r"[0-9a-f]{64}"
MAX_CANDIDATES=198
MAX_TRACE_EVENTS=219
MAX_FILES=256
SHADER="#version 310 es\nprecision highp float; precision highp int;\nlayout(local_size_x=32) in;\nlayout(std430,binding=0) readonly buffer W { float w[]; };\nlayout(std430,binding=1) readonly buffer X { float x[]; };\nlayout(std430,binding=2) writeonly buffer Y { float y[]; };\nuniform highp int rows,cols,weightOffset,biasOffset;\nvoid main(){ uint r=gl_GlobalInvocationID.x;if(r>=uint(rows))return;\nhighp float v=0.0;for(int j=0;j<cols;j++){ v+=w[weightOffset+int(r)*cols+j]*x[j]; }\ny[r]=v+(biasOffset<0?0.0:w[biasOffset+int(r)]); }\n"
SHADER_SHA=hashlib.sha256(SHADER.encode()).hexdigest()
RUNTIME={"schema":SCHEMA,"model_profile":PROFILE,"compute":"gpu",
 "stem_payload_sha256":STEM_SHA,"phone_head_sha256":HEAD_SHA,
 "phone_head_revision":"masked-independent-r2","feature_abi":FEATURE_ABI,
 "state_abi":STATE_ABI,"input_values":32,"state_values":316,"state_scalar":"f64",
 "original_outputs":28,"phone_outputs":28,"worker_threads":1,
 "workflow_scope":"owned-notally-only","backend":BACKEND}

def need(ok,why):
    if not ok:raise ValueError("LEASED316_PROOF_"+why)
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

def selected(state):
    return (type(state) is dict and state.get("selection_mode")=="general"
        and admitted(state.get("expected_profile"),state.get("expected_compute"),
                     state.get("target_package"),state.get("target_user"),"general"))

def admitted(profile,compute,package,user,mode):
    return (profile==PROFILE and compute=="gpu" and package==PACKAGE
            and type(user) is int and user==10 and mode=="general")

def claimed_runtime(value):
    return type(value) is dict and (value.get("schema")==SCHEMA or value.get("model_profile")==PROFILE)

def runtime_configuration(value):
    need(type(value) is dict and set(value)==set(RUNTIME),"EXACT_RUNTIME_FIELDS")
    equal_fields(value,RUNTIME,"EXACT_RUNTIME_VALUES")
    return dict(value)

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

def runtime_ids(profile,spec):
    need(type(spec) is ModelSpec and type(profile) is str and 0<len(profile.encode())<=8192,"RUNTIME_PROFILE_BOUND")
    rows=profile.split("\n")
    need(len(rows)==15 and rows[0]=="gles31-f32-input-and-dense-f64-state-StrictMath-v1","MIXED_RUNTIME_PROFILE")
    need(rows[1]=="adreno-gles31-stem-plus-phone-highp-f32-v1;rounding=driver-defined;shader="+SHADER_SHA,"EXACT_DENSE_SHADER")
    need(rows[2]=="explicit-shared-legacy-lease-v1;class=org.trillionnium.hepta.hcsn.HcsnGpuForward;loader=dalvik.system.PathClassLoader;typed-owned-api-v1","ORIGINAL_TYPED_SHARED_EGL_LEASE")
    need(rows[3]=="vendor=Qualcomm" and rows[4]=="renderer=Adreno (TM) 830","ACTUAL_RAZR_ADRENO")
    need(rows[5].startswith("version=OpenGL ES ") and len(rows[5])>len("version=OpenGL ES ")
         and rows[6].startswith("shadingLanguage=OpenGL ES GLSL ES "),"ACTUAL_DRIVER_VERSIONS")
    def exact_int(row,key):
        need(row.startswith(key+"=") and re.fullmatch(r"[0-9]+",row[len(key)+1:]) is not None,"DRIVER_CAPABILITY_"+key)
        n=int(row[len(key)+1:]);need(0<=n<=2147483647,"DRIVER_CAPABILITY_RANGE");return n
    major,minor=exact_int(rows[7],"major"),exact_int(rows[8],"minor")
    need((major,minor)>=(3,1) and exact_int(rows[9],"maxSsboBytes")>=39368*4
         and exact_int(rows[10],"maxSsboBindings")>=3,"ORIGINAL_DENSE_CAPACITY")
    for row,key in zip(rows[11:],("java.vm.name","java.vm.version","java.runtime.version","os.arch")):
        need(row.startswith(key+"=") and 0<len(row[len(key)+1:])<=2048 and "\r" not in row,"JAVA_RUNTIME_IDENTITY")
    need(rows[11]=="java.vm.name=Dalvik" and rows[14]=="os.arch=aarch64","ACTUAL_ANDROID_RUNTIME")
    core=identity("HCSNLSG1-PHONE-RUNTIME-CORE",spec.core_payload_sha,profile)
    head=identity("HCSN-PHONE-EFFECT-HEAD",core,"hepta.phone-effect-support-28x71.v1",HEAD_SHA)
    model=identity("HCSNLSG1-PHONE-COMBINED-MODEL",core,spec.original_readout_revision,spec.original_readout_sha,head)
    return {"core_id":core,"phone_head_id":head,"model_id":model,"dense_profile":"\n".join(rows[1:11])}

def initial_state_sha(core_id,spec):
    need(digest(core_id) and type(spec) is ModelSpec,"INITIAL_MODEL_ID")
    core=core_id.encode();values=[spec.initial_boundary]*128+[spec.initial_ready]*128+[.5]*60
    raw=struct.pack("<I",len(core))+core+struct.pack("<qdiq",0,0.0,0,-1)+struct.pack("<316d",*values)
    return sha(b"hepta.leased-state316-f64.v1\n"+raw)

def display_lease_sha(binding):
    fields=[binding["task_id"],binding["owner_sha256"],binding["generation"],str(binding["display_id"])]
    return text_sha("hepta.mobi047.display-binding.v1\n"+"".join(str(len(v))+":"+v+"\n" for v in fields))

def model_identity(value,binding,generation,spec,thread=None):
    expected={"schema":MODEL_SCHEMA,"task_id":binding["task_id"],"worker_generation":generation,
      "runtime_generation":binding["runtime_generation"],"runtime_config_sha256":binding["runtime_config_sha256"],
      "model_profile":PROFILE,"architecture":ARCH,"stem_sha256":STEM_SHA,"phone_head_sha256":HEAD_SHA,
      "feature_abi":FEATURE_ABI,"state_abi":STATE_ABI,"input_features":32,"state_values":316,"state_scalar":"f64",
      "original_output_heads":28,"independent_phone_output_heads":28,"compute":"gpu","backend":BACKEND,
      "dense_scalar":"f32","state_arithmetic":"Java StrictMath f64","cpu_dense_fallback":False,
      "npu_claimed":False,"legacy_state64_used":False,"external_model_used":False,"old_llm_used":False,
      "process_started":False,"created_android_window":False,"grants_action_authority":False,
      "owner_sha256":binding["owner_sha256"],"display_id":binding["display_id"],
      "display_lease_sha256":display_lease_sha(binding),"background_generation":binding["generation"],
      "package_name":PACKAGE,"original_task_deadline_elapsed_ms":binding["original_work_deadline"],
      "hia316_loaded":True,"hia316_library_sha256":HIA_LIBRARY_SHA,"hia316_code_sha256":HIA_CODE_SHA}
    equal_fields(value,expected,"ORIGINAL_MODEL_IDENTITIES")
    need(integer(value.get("owner_thread_id")) and value["owner_thread_id"]>0
         and (thread is None or value["owner_thread_id"]==thread),"ORIGINAL_MODEL_THREAD")
    ids=runtime_ids(value.get("runtime_profile"),spec)
    need(value.get("model_id")==ids["model_id"],"MODEL_RUNTIME_ID_HASH")
    return ids,value["owner_thread_id"]

def dense_diagnostics(value,ids,spec,completed,closed):
    need(integer(completed) and completed>=0 and type(closed) is bool,"DENSE_COUNT_DOMAIN")
    wanted=("shader="+SHADER_SHA+";weights="+spec.dense_weights_sha+
       ";dispatchAttempts="+str(completed)+";completedDense="+str(completed)+
       ";closed="+str(closed).lower()+";cleanupKnown="+str(closed).lower()+";profile="+ids["dense_profile"])
    need(value==wanted,"ACTUAL_DENSE_KERNEL_COUNTS_AND_CLEANUP")

def phone_readout(features,heads,spec):
    vector(features,71);vector(heads,28,True)
    x=[f32(v) for v in features]
    need(features[68] in (-1,0,1) and features[69] in (0,1) and features[70]==1
         and features[69]==int(features[68]==0),"FEATURE_RECEIPT_AND_BIAS")
    # Verification uses an explicit error bound for the production shader's
    # driver-defined F32 multiply/add or contraction. It is not phone inference.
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


def dense_profile(profile):
    need(type(profile) is str and 0<len(profile.encode())<=8192,"DENSE_RUNTIME_PROFILE_BOUND")
    rows=profile.split("\n")
    need(len(rows)==10 and rows[0]=="adreno-gles31-stem-plus-phone-highp-f32-v1;rounding=driver-defined;shader="+SHADER_SHA,
         "EXACT_DENSE_PROGRAM_PROFILE")
    need(rows[1]=="explicit-shared-legacy-lease-v1;class=org.trillionnium.hepta.hcsn.HcsnGpuForward;loader=dalvik.system.PathClassLoader;typed-owned-api-v1",
         "EXACT_TYPED_SHARED_LEASE_PROFILE")
    need(rows[2]=="vendor=Qualcomm" and rows[3]=="renderer=Adreno (TM) 830","ACTUAL_RAZR_DENSE_DEVICE")
    need(rows[4].startswith("version=OpenGL ES ") and len(rows[4])>len("version=OpenGL ES ")
         and rows[5].startswith("shadingLanguage=OpenGL ES GLSL ES "),"ACTUAL_DENSE_DRIVER_VERSIONS")
    values=[]
    for row,key in zip(rows[6:],("major","minor","maxSsboBytes","maxSsboBindings")):
        need(row.startswith(key+"=") and re.fullmatch(r"[0-9]+",row[len(key)+1:]) is not None,
             "ACTUAL_DENSE_CAPABILITY_"+key)
        n=int(row[len(key)+1:]);need(0<=n<=2147483647,"BOUNDED_DENSE_CAPABILITY");values.append(n)
    need(tuple(values[:2])>=(3,1) and values[2]>=39368*4 and values[3]>=3,"ORIGINAL_DENSE_STORAGE_CAPACITY")
    return profile
