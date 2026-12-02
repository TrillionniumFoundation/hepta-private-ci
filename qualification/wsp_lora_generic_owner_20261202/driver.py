#!/usr/bin/env python3
"""One predeclared two-word LoRA artifact roundtrip; no model execution."""
import time
WALL0=time.monotonic()
import argparse
import ctypes
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import resource
import signal
import stat
import struct
import subprocess
import sys
import traceback

ROOT=Path("/home/qian-qi/hepta-runtime-wsp-lora-actual-20261202-3fa")
SOURCE=Path("/home/qian-qi/hepta-runtime-wsp-lora-generic-owner-20261202-3fa")
BUILD=SOURCE/"NATIVE_CONTROLS_V2"
INPUT=ROOT/"input"
FINAL=ROOT/"final_source_v1"
OUT=ROOT/"execution_v1"
SOURCE_COMMIT="a0a018255284f3b6f1a99c2bf095791ecb6b3e74"
SOURCE_TREE="eb548351b011f36a67dbac9d97cfbcf8f8b78097"
BASE_SHA="94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"
CANDIDATE_SHA="e0bf7b6b3eed2fdf8bd51fdcda805165b69ac23a0e7e833489f2a5cf186a2dc8"
BINDING_SHA="55384907b9eeb5fbaa5d5e9e3b78717f68ed21a3f7bf3940fb5cb0e64184d570"
CONTROLS_SHA="a1d950a9a7dca32b76b830b28ab37694b765366f8c1be753513c72cdc1af9011"
IMPL="d48d376f63536cf267ab0a9387f569e2018635bd8c589a57ede85bff2663ee6b"
LOADER=("LD_LIBRARY_PATH","LD_PRELOAD","LD_AUDIT","GLIBC_TUNABLES")
LIMIT=120.
CLEANUP=5.
CPU0=resource.getrusage(resource.RUSAGE_SELF)
CHILD0=resource.getrusage(resource.RUSAGE_CHILDREN)
ATTEMPTS=[]
SHAPES={"model.act_head.2.A":[1,64],"model.act_head.2.B":[2,1],
        "model.scorer.1.A":[2,768],"model.scorer.1.B":[4,2],
        "model.scorer.3.A":[1,768],"model.scorer.3.B":[1,1]}

def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("duplicate JSON key")
        result[key]=value
    return result
def loads(raw):
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def enc(value):
    return (json.dumps(value,sort_keys=True,allow_nan=False,ensure_ascii=False,
                       separators=(",",":"))+"\n").encode()
def frac(x):return [str(x.numerator),str(x.denominator)]
def metadata(st):
    return (st.st_dev,st.st_ino,st.st_size,st.st_mode,st.st_uid,st.st_nlink,
            st.st_mtime_ns,st.st_ctime_ns)
def remaining():
    left=LIMIT-(time.monotonic()-WALL0)
    if left<=0:raise TimeoutError("whole 120 second research storage budget exhausted")
    return left
def private_directory(path):
    st=path.lstat()
    assert stat.S_ISDIR(st.st_mode) and st.st_uid==os.geteuid()
    assert stat.S_IMODE(st.st_mode)==0o700 and not path.is_symlink()
def capture(path,cap=4*1024*1024,private=True):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=cap
        if private:assert before.st_uid==os.geteuid() and stat.S_IMODE(before.st_mode)==0o600
        raw=f.read(cap+1);after=os.fstat(f.fileno())
    assert len(raw)==before.st_size
    assert metadata(before)==metadata(after)==metadata(os.stat(path,follow_symlinks=False)),str(path)
    return raw
def pin(path,wanted,cap=4*1024*1024,private=True):
    raw=capture(path,cap,private)
    assert sha(raw)==wanted,str(path)
    return raw
def stream_pin(path,wanted,size):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_size==size and before.st_nlink==1
        value=hashlib.file_digest(f,"sha256").hexdigest();after=os.fstat(f.fileno())
    assert value==wanted and metadata(before)==metadata(after)==metadata(os.stat(path,follow_symlinks=False))
def write(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    assert capture(path,max(1,len(raw)))==raw
    d=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(d)
    finally:os.close(d)
def dump(path,value):write(path,enc(value))
def absent(pid):
    try:os.killpg(pid,0);return False
    except ProcessLookupError:return True
def clean(proc):
    end=min(WALL0+LIMIT,time.monotonic()+CLEANUP)
    killed=False
    if not absent(proc.pid):
        try:os.killpg(proc.pid,signal.SIGKILL);killed=True
        except ProcessLookupError:pass
    try:proc.wait(timeout=max(0.,end-time.monotonic()))
    except subprocess.TimeoutExpired:pass
    while not absent(proc.pid) and time.monotonic()<end:time.sleep(.01)
    return {"kill_attempted":killed,"leader_reaped":proc.poll() is not None,
            "owned_process_group_disappeared":absent(proc.pid)}

def invoke(label,argv,request=None):
    left=remaining()
    assert left>CLEANUP and len(ATTEMPTS)<3
    assert label not in {r["label"] for r in ATTEMPTS}
    requested={"label":label,"ordinal":len(ATTEMPTS),"argv":argv,"request":request,
               "source_commit":SOURCE_COMMIT,"binary_binding_sha256":BINDING_SHA,
               "new_model_forwards":0}
    dump(OUT/(label+".REQUESTED.json"),requested)
    ATTEMPTS.append({"label":label,"started":False})
    t=time.monotonic();a=resource.getrusage(resource.RUSAGE_CHILDREN)
    proc=None;failure=None;cleanup=None;value=None
    stdout=OUT/(label+".stdout");stderr=OUT/(label+".stderr")
    try:
        with stdout.open("xb") as o,stderr.open("xb") as e:
            proc=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=o,stderr=e,
                cwd=OUT,env=dict(os.environ),start_new_session=True)
            ATTEMPTS[-1]["started"]=True
            proc.wait(timeout=min(30.,left-CLEANUP))
        assert proc.returncode==0,f"{label} exit {proc.returncode}"
        assert absent(proc.pid),"completed leader retained an owned process group"
        raw=capture(stdout,2*1024*1024);err=capture(stderr,1024*1024)
        value=raw.decode().strip() if label=="IDENTITY" else loads(raw)
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error)}
        if proc is not None:cleanup=clean(proc)
        raw=capture(stdout,2*1024*1024) if stdout.exists() else b""
        err=capture(stderr,1024*1024) if stderr.exists() else b""
    b=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt={**ATTEMPTS[-1],"argv":argv,"exit_code":None if proc is None else proc.returncode,
             "failure":failure,"cleanup":cleanup,
             "stdout_sha256":sha(raw),"stderr_sha256":sha(err),
             "stdout_bytes":len(raw),"stderr_bytes":len(err),
             "wall_seconds":time.monotonic()-t,
             "child_cpu_seconds":(b.ru_utime+b.ru_stime)-(a.ru_utime+a.ru_stime)}
    ATTEMPTS[-1]=receipt;dump(OUT/(label+".RECEIPT.json"),receipt)
    if failure:raise RuntimeError(label+" failed; no further native request permitted")
    return value

def source_check(expected):
    bad=[]
    for name,wanted in expected.items():
        remaining()
        path=SOURCE/name
        if path.is_symlink() or not path.is_file() or blob(path.read_bytes())!=wanted:bad.append(name)
    return bad

def runtime_check(binding):
    assert binding["source_commit"]==SOURCE_COMMIT and binding["source_tree"]==SOURCE_TREE
    assert binding["build_kind"]=="debug" and binding["formal_release_binary_claimed"] is False
    assert binding["implementation_sha256"]==IMPL and binding["fegetround"]==0
    assert binding["uname"]==list(os.uname()) and binding["libc"]==list(platform.libc_ver())
    assert binding["kernel_boot_id"]==Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    assert binding["loader_environment"]=={key:os.environ.get(key) for key in LOADER}
    assert all(os.environ.get(key) is None for key in LOADER)
    assert ctypes.CDLL(None).fegetround()==0
    stream_pin(Path(binding["binary"]),binding["binary_sha256"],binding["binary_bytes"])
    for library in binding["libraries"]:
        stream_pin(Path(library["path"]),library["sha256"],library["bytes"])

def decode_base(raw):
    assert len(raw)==9988 and sha(raw)==BASE_SHA
    header_bytes=struct.unpack("<Q",raw[:8])[0]
    assert header_bytes+8==472
    header=loads(raw[8:472])
    assert set(header)==set(SHAPES)
    ranges=[];values={}
    for name,shape in SHAPES.items():
        desc=header[name]
        assert set(desc)=={"dtype","shape","data_offsets"}
        assert desc["dtype"]=="F32" and desc["shape"]==shape
        a,b=desc["data_offsets"]
        assert b-a==4*math.prod(shape) and 0<=a<b<=9516
        ranges.append((a,b))
        values[name]=struct.unpack("<"+"f"*math.prod(shape),raw[472+a:472+b])
        assert all(math.isfinite(v) for v in values[name])
    ranges.sort()
    assert ranges[0][0]==0 and ranges[-1][1]==9516
    assert all(x[1]==y[0] for x,y in zip(ranges,ranges[1:]))
    assert sum(len(v) for v in values.values())==2379
    return header,values

def exact_candidate(base,expected,plan,certificate):
    header,values=decode_base(base)
    name="model.act_head.2.B";offset=472+header[name]["data_offsets"][0]
    before=struct.unpack("<II",base[offset:offset+8])
    assert before[0]^0x80000000==before[1] and values[name][0]!=0.
    bits=before[0]+1 if values[name][0]>0. else before[0]-1
    after=(bits,bits^0x80000000)
    new=struct.unpack("<ff",struct.pack("<II",*after))
    assert all(math.isfinite(v) for v in new) and new[0]>values[name][0]
    wanted=bytearray(base);wanted[offset:offset+8]=struct.pack("<II",*after)
    wanted=bytes(wanted)
    assert wanted==expected and sha(wanted)==CANDIDATE_SHA
    edits=[{"index":i,"expected_hex":struct.pack("<I",before[i]).hex(),
            "replacement_hex":struct.pack("<I",after[i]).hex()} for i in range(2)]
    exact_plan={"path":str(INPUT/"adapter.safetensors"),"expected_sha256":BASE_SHA,
                "tensor_name":name,"edits":edits}
    assert plan==exact_plan
    A=[Fraction.from_float(v) for v in values["model.act_head.2.A"]]
    B=[Fraction.from_float(v) for v in values[name]]
    BN=[Fraction.from_float(v) for v in new]
    delta=BN[0]-B[0]
    assert BN[1]-B[1]==-delta
    old_ba=[[b*a for a in A] for b in B]
    new_ba=[[b*a for a in A] for b in BN]
    diff=[[v-u for u,v in zip(old,new)] for old,new in zip(old_ba,new_ba)]
    squared=sum(v*v for row in diff for v in row)
    maximum=max(abs(v) for row in diff for v in row)
    assert squared==2*delta*delta*sum(v*v for v in A)
    assert maximum==abs(delta)*max(abs(v) for v in A)
    assert 0<squared<=Fraction(1,2**40)
    changes=[i for i in range(2379) if base[472+4*i:476+4*i]!=wanted[472+4*i:476+4*i]]
    assert changes==[(offset-472)//4,(offset-472)//4+1]
    assert certificate["source_sha256"]==BASE_SHA and certificate["candidate_sha256"]==CANDIDATE_SHA
    for key,value in (("effective_delta_frobenius_squared",squared),("effective_delta_max_abs",maximum),("delta_b0",delta)):
        assert certificate[key]==frac(value)
    for key,value in (("old_BA",old_ba),("new_BA",new_ba),("delta_BA",diff)):
        assert certificate[key]==[[frac(v) for v in row] for row in value]
    summary={"changed_tensor":name,"changed_f32_elements":2,"all_other_f32_words_unchanged":2377,
             "effective_delta_frobenius_squared":frac(squared),"effective_delta_max_abs":frac(maximum),
             "squared_radius_limit":frac(Fraction(1,2**40)),"exact_effective_radius_pass":True,
             "B_antisymmetry_before_and_after_bitwise":True,
             "active_action_columns":64,"inactive_action_columns":192,"alpha_rank_scale":1,
             "F32_staged_forward_equivalence_claimed":False,
             "effective_radius_is_native_owner_gate":False}
    return header,offset,summary

def inspect_audit(result,header):
    assert result["schema"]=="hepta.generic-artifact.research.v1"
    assert result["implementation_sha256"]==IMPL and result["operation"]=="inspect"
    record=result["result"]
    assert record["record_format"]=="hepta.rea-model-artifact.v1"
    assert record["operation"]=="inspect_model_artifact" and record["format"]=="safetensors"
    assert record["tensor_count"]==6 and record["metadata_count"]==0 and record["unknown_storage_count"]==0
    assert record["tensor_data_offset"]==472
    assert record["source"]["full_sha256"]==BASE_SHA and record["source"]["size_bytes"]==9988
    assert record["source"]["header_bytes"]==472
    assert record["result"]["collection"]=="tensors" and record["result"]["offset"]==0
    assert record["result"]["total"]==6 and record["result"]["next_offset"] is None
    rows=record["result"]["rows"]
    assert len(rows)==6 and len({row["name"] for row in rows})==6
    for row in rows:
        name=row["name"];desc=header[name];a,b=desc["data_offsets"]
        assert row["dtype"]=="F32" and row["shape"]==list(map(str,SHAPES[name]))
        assert row["elements"]==str(math.prod(SHAPES[name]))
        assert row["file_offset"]==472+a and row["byte_length"]==b-a
        assert row["storage_length_verified"] is True
    return {"native_tensor_descriptors_checked":6,"native_full_file_sha256_checked":BASE_SHA}

def artifact_audit(receipt,state,original,expected,plan,offset,parent=None):
    identifier=receipt["artifact_id"]
    assert re.fullmatch(r"wa1_[a-f0-9]{64}",identifier)
    root=state/"weight-artifacts-v1";directory=root/identifier
    private_directory(root);private_directory(directory)
    model=directory/"model.safetensors";manifest_path=directory/"manifest.json"
    assert receipt["artifact_path"]==str(model) and receipt["manifest_path"]==str(manifest_path)
    raw=capture(model,9988);manifest_raw=capture(manifest_path,65536);manifest=loads(manifest_raw)
    assert raw==expected and receipt["sha256"]==sha(expected) and receipt["source_sha256"]==sha(original)
    assert receipt["schema"]=="hepta.weight.native-artifact-receipt.v1"
    assert receipt["byte_length"]==9988 and receipt["changed_bytes"]==sum(a!=b for a,b in zip(original,expected))
    assert receipt["source_modified"] is False and receipt["production_eligible"] is False
    assert receipt["behavior_evaluated"] is False and receipt["exact_no_op"] is False and receipt["reused"] is False
    kind="patch" if parent is None else "restore"
    source_path=str(INPUT/"adapter.safetensors") if parent is None else str(root/parent/"model.safetensors")
    assert receipt["kind"]==manifest["kind"]==kind
    assert manifest["schema"]=="hepta.weight.native-artifact.v1" and manifest["artifact_id"]==identifier
    assert manifest["source_path"]==source_path and manifest["source_sha256"]==sha(original)
    assert manifest["target_sha256"]==sha(expected) and manifest["parent_artifact_id"]==parent
    assert manifest["no_op"] is False and manifest["changed_bytes"]==receipt["changed_bytes"]
    patch=manifest["patch"]
    assert patch["tensor_name"]==plan["tensor_name"] and patch["dtype"]=="F32"
    assert patch["tensor_file_offset"]==offset and patch["tensor_byte_length"]==8 and patch["source_size_bytes"]==9988
    changes=patch["changes"]
    wanted=[{"index":i,"file_offset":offset+4*i,
             "expected_hex":original[offset+4*i:offset+4*i+4].hex(),
             "replacement_hex":expected[offset+4*i:offset+4*i+4].hex()} for i in range(2)]
    assert changes==wanted
    assert set(p.name for p in directory.iterdir())=={"model.safetensors","manifest.json"}
    return {"artifact_id":identifier,"model_sha256":sha(raw),"manifest_sha256":sha(manifest_raw),
            "full_bytes_verified":True,"private_metadata_verified":True,
            "independent_canonical_artifact_id_rederivation_claimed":False}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-seal-sha256",required=True)
    args=parser.parse_args()
    os.umask(0o077)
    OUT.mkdir(mode=0o700)
    status={"schema":"hepta.lora.generic-artifact.actual-storage-qualification.v1",
            "source_commit":SOURCE_COMMIT,"source_tree":SOURCE_TREE,
            "new_model_forwards":0,"new_training_steps":0,"NDU_status":"Unpriced",
            "quality_improvement_claimed":False,"active_model_pointer_changed":False,
            "production_eligible":False,"maximum_native_processes":3,
            "maximum_candidate_publications":1,"single_tensor_element_budget":2,
            "process_count_scope":"Three direct driver Popen calls; native bounded parser workers, if spawned internally, are not independently counted. Descendant wait-accounted CPU is included in child_cpu_seconds.",
            "budget_scope":"one candidate patch of two F32 elements plus its exact inverse",
            "timing_scope":"wall after time import; CPU after stdlib imports; excludes startup/final serialization"}
    frozen_inputs={};frozen_sources={};expected_sources={};binding=None;error=None
    try:
        private_directory(ROOT);private_directory(INPUT);private_directory(FINAL)
        seal_raw=pin(FINAL/"SOURCE_SEAL.json",args.source_seal_sha256,65536)
        seal=loads(seal_raw)
        assert seal["runtime_source_commit"]==SOURCE_COMMIT
        frozen_sources={name:pin(FINAL/name,record["sha256"],record["bytes"])
                        for name,record in seal["files"].items()}
        assert set(frozen_sources)=={"driver.py","PROTOCOL.json"}
        protocol=loads(frozen_sources["PROTOCOL.json"])
        assert protocol["execution_authorized"] is True and protocol["maximum_native_processes"]==3
        assert protocol["maximum_candidate_publications"]==1 and protocol["maximum_total_wall_seconds"]==LIMIT
        for name in sorted(p.name for p in INPUT.iterdir()):
            frozen_inputs[name]=capture(INPUT/name)
        assert set(frozen_inputs)=={"adapter.safetensors","SOURCE_BINARY_READ.private.json","PATCH_PLAN.private.json",
                                   "EXPECTED_CANDIDATE.private.safetensors","EFFECTIVE_UPDATE.private.json","TENSOR_LAYOUT.json"}
        base=pin(INPUT/"adapter.safetensors",BASE_SHA,9988)
        candidate=pin(INPUT/"EXPECTED_CANDIDATE.private.safetensors",CANDIDATE_SHA,9988)
        plan=loads(frozen_inputs["PATCH_PLAN.private.json"])
        certificate=loads(frozen_inputs["EFFECTIVE_UPDATE.private.json"])
        header,offset,math_summary=exact_candidate(base,candidate,plan,certificate)
        source_read=loads(frozen_inputs["SOURCE_BINARY_READ.private.json"])
        assert source_read["chunk_sha256"]==BASE_SHA and source_read["size"]==9988 and source_read["eof"] is True
        status["exact_effective_weight_audit"]=math_summary
        binding_raw=pin(BUILD/"BINARY_RUNTIME_RECEIPT.json",BINDING_SHA,65536)
        binding=loads(binding_raw)
        controls_raw=pin(BUILD/"RESULT.json",CONTROLS_SHA,65536)
        controls=loads(controls_raw)
        assert controls["success"] is True and controls["source_drift"]==[]
        assert controls["source_commit"]==SOURCE_COMMIT and controls["source_tree"]==SOURCE_TREE
        assert all(r["exit_code"]==0 and r["error"] is None for r in controls["records"])
        assert {r["name"] for r in controls["records"]}>={"clippy_all","clippy_minimal","tests_all","tests_minimal","build_example"}
        source_seal_raw=pin(BUILD/"SOURCE_SEAL.json",binding["source_seal_sha256"],2*1024*1024)
        source_seal=loads(source_seal_raw);expected_sources=source_seal["expected_git_blobs"]
        assert source_seal["source_commit"]==SOURCE_COMMIT and source_seal["source_tree"]==SOURCE_TREE
        assert len(expected_sources)==5602 and not source_check(expected_sources)
        runtime_check(binding)
        freeze=OUT/"FROZEN_SOURCE";freeze.mkdir(mode=0o700)
        for name,raw in frozen_sources.items():write(freeze/name,raw)
        write(freeze/"SOURCE_SEAL.json",seal_raw)
        write(freeze/"BINARY_RUNTIME_RECEIPT.json",binding_raw)
        write(freeze/"NATIVE_CONTROLS_RESULT.json",controls_raw)
        write(freeze/"RUNTIME_SOURCE_SEAL.json",source_seal_raw)
        binary=binding["binary"]
        assert invoke("IDENTITY",[binary,"--implementation-sha256"])==IMPL
        state=OUT/"runtime_state"
        config={"state_dir":str(state),"controller_workspace_roots":[str(INPUT)],
                "hosts":{"research_disabled":{"ssh_target":"unused","remote_state_dir":"/tmp/hepta-lora-unused",
                         "platform":"linux","allow_execute":False,"allow_pty":False,"allow_write":False}}}
        config_path=OUT/"RUNTIME_CONFIG.json";dump(config_path,config)
        inspect_req={"expected_implementation_sha256":IMPL,"operation":{"kind":"inspect",
                     "path":str(INPUT/"adapter.safetensors"),"expected_sha256":BASE_SHA}}
        inspect_path=OUT/"INSPECT.request.json";dump(inspect_path,inspect_req)
        inspected=invoke("INSPECT",[binary,str(config_path),str(inspect_path)],inspect_req)
        status["inspection"]=inspect_audit(inspected,header)
        roundtrip_req={"expected_implementation_sha256":IMPL,"operation":{"kind":"roundtrip","params":plan}}
        roundtrip_path=OUT/"ROUNDTRIP.request.json";dump(roundtrip_path,roundtrip_req)
        result=invoke("ROUNDTRIP",[binary,str(config_path),str(roundtrip_path)],roundtrip_req)
        assert result["schema"]=="hepta.generic-artifact.research.v1" and result["implementation_sha256"]==IMPL
        assert result["operation"]=="roundtrip" and result["model_executed"] is False
        result=result["result"]
        assert result["whole_source_sha256_restored"]==BASE_SHA and result["artifact_owner_only"] is True
        status["candidate"]=artifact_audit(result["candidate"],state,base,candidate,plan,offset)
        status["inverse"]=artifact_audit(result["inverse"],state,candidate,base,plan,offset,
                                        status["candidate"]["artifact_id"])
        assert set(p.name for p in (state/"weight-artifacts-v1").iterdir())=={
            status["candidate"]["artifact_id"],status["inverse"]["artifact_id"]}
        status.update({"native_patch_calls":1,"native_inverse_calls":1,"native_model_inspections":1,
                       "metadata_identity_processes":1,"native_processes":3,
                       "original_copy_and_inverse_complete_bytes_equal":True,
                       "all_six_tensor_headers_and_2377_unchanged_words_verified":True,
                       "status":"ACTUAL_POCKET_LORA_STORAGE_ROUNDTRIP_PASS"})
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        status["status"]="FAILED_PREFIX_RETAINED";status["error"]=error
    stability=[]
    for name,raw in frozen_sources.items():
        try:assert capture(FINAL/name,max(1,len(raw)))==raw
        except BaseException as exc:stability.append({"source":name,"error":str(exc)})
    for name,raw in frozen_inputs.items():
        try:assert capture(INPUT/name,max(1,len(raw)))==raw
        except BaseException as exc:stability.append({"input":name,"error":str(exc)})
    try:
        if expected_sources:assert not source_check(expected_sources)
        if binding:runtime_check(binding)
    except BaseException as exc:stability.append({"runtime_or_source":str(exc)})
    if stability:status["status"]="STABILITY_FAILED_PREFIX_RETAINED"
    status["stability_errors"]=stability
    status["attempts_started"]=sum(r["started"] for r in ATTEMPTS)
    a=resource.getrusage(resource.RUSAGE_SELF);b=resource.getrusage(resource.RUSAGE_CHILDREN)
    status["self_cpu_seconds"]=(a.ru_utime+a.ru_stime)-(CPU0.ru_utime+CPU0.ru_stime)
    status["child_cpu_seconds"]=(b.ru_utime+b.ru_stime)-(CHILD0.ru_utime+CHILD0.ru_stime)
    status["wall_seconds_before_final_serialization"]=time.monotonic()-WALL0
    dump(OUT/"ATTEMPTS.json",ATTEMPTS);dump(OUT/"RESULT.json",status)
    members={}
    for path in sorted(OUT.rglob("*")):
        if path.is_file():
            raw=capture(path,4*1024*1024)
            members[str(path.relative_to(OUT))]={"bytes":len(raw),"sha256":sha(raw)}
    dump(OUT/"MANIFEST.json",{"schema":"hepta.lora.actual-storage-output-manifest.v1","members":members})
    print(json.dumps(status),flush=True)
    return 0 if status["status"]=="ACTUAL_POCKET_LORA_STORAGE_ROUNDTRIP_PASS" else 2

if __name__=="__main__":sys.exit(main())
