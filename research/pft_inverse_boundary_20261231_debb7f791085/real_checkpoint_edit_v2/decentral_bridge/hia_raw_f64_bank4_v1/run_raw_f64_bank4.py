"""Raw original F64 + bank4: one new prepare/build/qualify/paired cost profile."""
import argparse
import ctypes
import hashlib
import importlib.util
import json
import marshal
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import subprocess
import sys
import time
import statistics
import traceback

ROOT=Path(__file__).resolve().parent.parent
CANDIDATE=ROOT/"candidate"
RUN=CANDIDATE/"run"
EXTENT=46656
CANONICAL_BYTES=5610*8
LIMB_BASE=1<<31
SYMBOL="pft_unit_f64_bytes_gram9"
def read(path, maximum=4 << 20):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= maximum:
            raise ValueError("not a bounded regular file")
        data = b""
        while len(data) <= maximum:
            part = os.read(fd, min(65536, maximum + 1 - len(data)))
            if not part:
                break
            data += part
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if (len(data) != before.st_size or
                any(getattr(before, key) != getattr(after, key) for key in fields)):
            raise ValueError("file changed during read")
        return data
    finally:
        os.close(fd)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def write_new(path, payload):
    with path.open("x", encoding="utf-8") as output:
        json.dump(payload, output, sort_keys=True, indent=2)
        output.write("\n")

def parent_death_guard(expected_parent):
    if type(expected_parent) is not int or expected_parent <= 1 or os.getppid() != expected_parent:
        raise RuntimeError("expected live supervisor identity required")
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    libc.prctl.restype = ctypes.c_int
    if libc.prctl(1, int(signal.SIGKILL), 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_PDEATHSIG failed")
    if os.getppid() != expected_parent:
        os.kill(os.getpid(), signal.SIGKILL)
        raise RuntimeError("supervisor died during parent-death setup")
    return {"expected_parent_pid": expected_parent, "observed_parent_pid": os.getppid(),
            "parent_death_signal": int(signal.SIGKILL)}

def constrain(limits, expected_parent):
    parent = parent_death_guard(expected_parent)
    selected_cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {selected_cpu})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    mapping = {"CPU": resource.RLIMIT_CPU, "AS": resource.RLIMIT_AS,
               "FSIZE": resource.RLIMIT_FSIZE, "NOFILE": resource.RLIMIT_NOFILE,
               "CORE": resource.RLIMIT_CORE}
    for name, number in mapping.items():
        resource.setrlimit(number, tuple(limits[name]))
    signal.alarm(limits["wall_seconds"])
    return {"pid": os.getpid(), "proc_starttime_ticks": int(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]),
            **parent,
            "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "limits": {name: list(resource.getrlimit(number)) for name, number in mapping.items()}}

def leader_identity(pid):
    raw = Path("/proc") / str(pid) / "stat"
    text = raw.read_text()
    tail = text.rsplit(")", 1)[1].split()
    if int(text.split("(", 1)[0]) != pid:
        raise RuntimeError("proc PID differs")
    return {"pid": pid, "ppid": int(tail[1]), "pgrp": int(tail[2]),
            "session": int(tail[3]), "starttime_ticks": int(tail[19])}

def assert_owned_unreaped(process, identity):
    if process.returncode is not None:
        raise RuntimeError("owned child has already been reaped")
    if (identity["pid"] != process.pid or identity["ppid"] != os.getpid()
            or identity["pgrp"] != process.pid or identity["session"] != process.pid
            or leader_identity(process.pid) != identity):
        raise RuntimeError("unreaped owned session leader identity changed")

def terminal_without_reap(process, identity):
    assert_owned_unreaped(process, identity)
    result = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    if result is not None and result.si_pid != process.pid:
        raise RuntimeError("waitid returned an unrelated child")
    return result

def group_members(group_id):
    members = []
    for path in Path("/proc").iterdir():
        if not path.name.isdecimal():
            continue
        try:
            tail = (path / "stat").read_text().rsplit(")", 1)[1].split()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        if int(tail[2]) == group_id:
            if int(tail[3]) != group_id:
                raise RuntimeError("owned process group changed session")
            members.append({"pid": int(path.name), "state": tail[0]})
    return sorted(members, key=lambda item: item["pid"])

def signal_owned_group(process, identity, record):
    assert_owned_unreaped(process, identity)
    try:
        os.killpg(process.pid, signal.SIGKILL)
        record.setdefault("owned_group_signals", []).append(int(signal.SIGKILL))
    except ProcessLookupError:
        # A zombie leader may have no signalable members. It remains unreaped,
        # so this PID/PGID cannot be reused while this identity is still held.
        assert_owned_unreaped(process, identity)
        if terminal_without_reap(process, identity) is None:
            raise
        record["no_signalable_members_after_terminal"] = True

def finish_owned(process, identity, record, terminate):
    assert_owned_unreaped(process, identity)
    if terminate:
        signal_owned_group(process, identity, record)
    deadline = time.monotonic() + 5
    observed = terminal_without_reap(process, identity)
    while observed is None and time.monotonic() < deadline:
        time.sleep(0.02)
        observed = terminal_without_reap(process, identity)
    if observed is None:
        raise RuntimeError("owned child terminal not confirmed")
    record["waitid_terminal"] = {"si_pid": observed.si_pid, "si_code": observed.si_code,
                                 "si_status": observed.si_status}
    record["group_before_unique_reap"] = group_members(process.pid)
    # Cleanup always occurs while the leader is still our authenticated zombie.
    signal_owned_group(process, identity, record)
    deadline = time.monotonic() + 5
    live = [item for item in group_members(process.pid) if item["state"] not in ("Z", "X")]
    while live and time.monotonic() < deadline:
        time.sleep(0.02)
        assert_owned_unreaped(process, identity)
        live = [item for item in group_members(process.pid) if item["state"] not in ("Z", "X")]
    record["remaining_live_owned_members"] = live
    if live:
        raise RuntimeError("owned process group still has live members")
    assert_owned_unreaped(process, identity)
    # This is the only reaping operation. No group signal is allowed afterwards.
    code = process.wait(timeout=1)
    record["unique_reap_returncode"] = code
    record["terminal_confirmed"] = True
    return code


def sync_closed_file(path):
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:os.fsync(descriptor)
    finally:os.close(descriptor)
    directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(directory)
    finally:os.close(directory)

def durable_json(path,payload):
    write_new(path,payload)
    sync_closed_file(path)



PRIOR_SCOPE=Path("/home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-fullgram-v1-debb7f791085-20261231")
PRIOR_PROTOCOL_SHA="39dd7e2a4fa600b0c35ebf89369bedba5b235d29bc611795b2dc16653b69caf0"
PRIOR_DRIVER_SHA="086802974c3c61b1ef1e988de4d11b2bf0d2def19d48a74b9840629d6f57e808"
PRIOR_NATIVE_SHA="9b8906fce55f665c3fe75abec05fab31ceaa03d25c838b1ec6785fd4af9aba61"
PRIOR_ACTUAL_SHA="d4e2134c8a6d565f1e625a0c8648068038a0c3eee7d2db5c7a01f74abd7ce967"

def import_file(name,path,expected_sha=None):
    raw=read(path)
    if expected_sha is not None and digest(raw)!=expected_sha:
        raise ValueError("frozen imported source identity differs")
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    exec(compile(raw,str(path),"exec",dont_inherit=True),module.__dict__)
    return module

def prior_owner(protocol):
    if protocol["prior_scope"]!=str(PRIOR_SCOPE) or protocol["prior_protocol_sha256"]!=PRIOR_PROTOCOL_SHA:
        raise ValueError("prior source root/profile changed")
    raw=read(PRIOR_SCOPE/"full_gram_candidate/protocol.private.json")
    if digest(raw)!=PRIOR_PROTOCOL_SHA:
        raise ValueError("prior protocol byte identity differs")
    old=import_file("_pft_previous_full_gram_owner",PRIOR_SCOPE/"full_gram_candidate/run_full_gram.py",PRIOR_DRIVER_SHA)
    previous=json.loads(raw);old.validate(previous)
    actual_raw=read(PRIOR_SCOPE/"full_gram_candidate/run/actual/result.private.json")
    if len(actual_raw)!=9901 or digest(actual_raw)!=PRIOR_ACTUAL_SHA:
        raise ValueError("prior completed actual result identity differs")
    result=old.successful_phase("actual","HIA_FULL_GRAM_EXISTING_LIFTED_RECORDS_MATCHED",previous)
    if result["native_invocations"]!=4 or not all(x["pass"] is True for x in result["cases"]):
        raise ValueError("prior actual gate unavailable")
    native=read(PRIOR_SCOPE/"full_gram_candidate/run/build/full_gram6.so")
    if len(native)!=38376 or digest(native)!=PRIOR_NATIVE_SHA:
        raise ValueError("cached admitted image identity differs")
    return old,previous


def validate(protocol):
    if protocol["schema"]!="pft.hia-raw-f64-bank4.rog.v1" or protocol["root"]!=str(ROOT):
        raise ValueError("independent unit9 protocol root/schema")
    if sys.flags.optimize!=0 or any(k.startswith("HEPTA_HIA_") or k in ("LD_PRELOAD","LD_AUDIT") for k in os.environ):
        raise ValueError("foreign compiler/loader selector or optimized assertions")
    for item in protocol["inputs"]:
        rel=Path(item["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("unsafe frozen input path")
        raw=read(ROOT/rel)
        if len(raw)!=item["bytes"] or digest(raw)!=item["sha256"]:
            raise ValueError("unit9 frozen input identity: "+item["path"])
    if (protocol["external_exports"]!=[[SYMBOL,EXTENT]]
        or protocol["native_call_cap"]!=82 or protocol["qualification_calls"]!=72
        or protocol["actual_native_calls"]!=10 or protocol["valid_cases"]!=26
        or protocol["external_refusals"]!=46 or protocol["host_refusals"]!=20
        or protocol["unit_weights"] is not True or protocol["denominator_exponent"]!=248):
        raise ValueError("unit9 domain, export, or finite count differs")
    if (protocol["input_schema"]!="pft.original-binary64-le-unit-Gram-source124.v1"
        or protocol["cost_scope"]["prepare_exact_bigint_Grams"]!=26
        or protocol["cost_scope"]["actual_exact_bigint_Grams"]!=20
        or protocol["cost_scope"]["new_bigint_Gram_total_upper_bound"]!=46
        or protocol["cost_scope"]["new_compile_total_upper_bound"]!=1):
        raise ValueError("new raw-source full-path cost scope")
    old,previous=prior_owner(protocol)
    if protocol["compiler_commit"]!=previous["compiler_commit"]:
        raise ValueError("new main cannot select a different compiler closure")
    return old,previous

def local_modules(protocol):
    pins={item["path"]:item["sha256"] for item in protocol["inputs"]}
    bridge=import_file("_unit9_bridge",CANDIDATE/"raw_f64_host.py",pins["candidate/raw_f64_host.py"])
    cases=import_file("_unit9_cases",CANDIDATE/"fixed_raw_f64_cases.py",pins["candidate/fixed_raw_f64_cases.py"])
    if (cases.NATIVE_QUALIFICATION_COUNT!=72 or cases.ACTUAL_NATIVE_COUNT!=10
        or cases.TOTAL_NATIVE_COUNT!=82 or cases.HOST_REFUSAL_COUNT!=20):
        raise ValueError("case module finite counts")
    return bridge,cases

def durable_bytes(path,raw):
    with path.open("xb") as output:
        output.write(raw);output.flush();os.fsync(output.fileno())
    sync_closed_file(path)

def owner_snapshot():
    from hepta import hia_native_byte_abi as abi
    from hepta import hia_byte_wrapper_selection as selection
    owner=selection.selected_byte_wrapper(abi.__dict__)
    active=selection.active_byte_wrapper()
    native_identity=selection.native_implementation_identity(abi.__dict__)
    if owner is not None or active is not None or native_identity!=b"":
        raise ValueError("byte-wrapper owner is not the frozen unselected hosted owner")
    functions={}
    for name in ("normalize_exports","emit_wrapper","_reference_normalize_exports","_reference_emit_wrapper"):
        function=getattr(abi,name)
        functions[name]={"module":function.__module__,"qualname":function.__qualname__,
                         "code_sha256":digest(marshal.dumps(function.__code__)),
                         "source_path":str(Path(function.__code__.co_filename).resolve()),
                         "source_sha256":digest(read(function.__code__.co_filename))}
    return {"owner_kind":"unselected-hosted-python-reference","selected_owner_present":False,
            "active_owner_present":False,"native_owner_identity_bytes":0,
            "dispatch_source_sha256":digest(read(abi.__file__)),
            "selection_source_sha256":digest(read(selection.__file__)),
            "actual_function_identities":functions}

def successful_phase(phase,status,protocol):
    receipt_raw=read(RUN/phase/"result.private.json")
    receipt=json.loads(receipt_raw)
    terminal=json.loads(read(RUN/phase/"terminal.private.json"))
    if (receipt["status"]!=status or receipt["protocol_sha256"]!=digest(read(CANDIDATE/"protocol.private.json"))
        or receipt["phase"]!=phase or terminal["phase"]!=phase
        or terminal["protocol_sha256"]!=receipt["protocol_sha256"]
        or terminal["result_identity"]!={"bytes":len(receipt_raw),"sha256":digest(receipt_raw)}
        or terminal["terminal_confirmed"] is not True or terminal["exit_code"]!=0
        or terminal.get("timed_out") or terminal.get("supervisor_error") or terminal.get("cleanup_error")):
        raise ValueError("matching complete prior phase required: "+phase)
    return receipt


def prepare(protocol,destination):
    bridge,cases=local_modules(protocol)
    return cases.prepare(destination,bridge)

def build(protocol,destination):
    successful_phase("prepare","RAW_F64_BANK4_FIXTURES_PREPARED_NOT_NATIVE",protocol)
    from hepta.hia_core_api import build_core
    from hepta import hia_native_byte_abi as abi
    if sys.getprofile() is not None:
        raise ValueError("foreign Python profiler already active")
    observed={"before":owner_snapshot(),"call_counts":{}}
    names=("normalize_exports","emit_wrapper","_reference_normalize_exports","_reference_emit_wrapper")
    code_names={id(getattr(abi,name).__code__):name for name in names}
    def profile(frame,event,arg):
        if event=="call" and id(frame.f_code) in code_names:
            name=code_names[id(frame.f_code)]
            snapshot=owner_snapshot()
            if snapshot!=observed["before"]:
                raise ValueError("byte-wrapper owner or function identity changed during dispatch")
            observed["call_counts"][name]=observed["call_counts"].get(name,0)+1
    commands=[]
    try:
        sys.setprofile(profile)
        result=build_core(read(CANDIDATE/"raw_f64_bank4.core.json").decode("utf-8"),
             destination/"raw_f64_bank4.so",backend="native",kind="shared",linker=protocol["linker"],
             target="x86_64-unknown-linux-gnu",foreign_buffer_exports=((SYMBOL,EXTENT),),
             command_log=commands)
    finally:
        sys.setprofile(None)
        observed["after"]=owner_snapshot()
        durable_json(destination/"BYTE_WRAPPER_OWNER.private.json",observed)
    if observed["before"]!=observed["after"] or not all(observed["call_counts"].get(name,0)>0 for name in names):
        raise ValueError("actual wrapper dispatch/reference owner was not observed")
    if (result["status"]!="native_emitted_not_executed" or result["exports"]!=[SYMBOL]
        or result["claims"]["self_hosted"] or result["claims"]["native_execution_qualified"]
        or not result["claims"]["direct_machine_code"]
        or result["binary_inventory"]["unresolved_imports"]!=["abort"]
        or result["artifact_bytes"]>protocol["max_artifact_bytes"]):
        raise ValueError("compiled full Gram artifact escaped exact ABI scope")
    sync_closed_file(destination/"raw_f64_bank4.so")
    return {"status":"RAW_F64_BANK4_HOSTED_DIRECT_NATIVE_BUILT_NOT_EXECUTED","build":result,
            "commands":commands,"actual_byte_wrapper_owner":observed,"native_invocations":0,
            "actual_scientific_records_executed":0}

def load_native(protocol):
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    built=successful_phase("build","RAW_F64_BANK4_HOSTED_DIRECT_NATIVE_BUILT_NOT_EXECUTED",protocol)
    artifact=RUN/"build/raw_f64_bank4.so"
    raw=read(artifact,protocol["max_artifact_bytes"])
    if len(raw)!=built["build"]["artifact_bytes"] or digest(raw)!=built["build"]["artifact_sha256"]:
        raise ValueError("native artifact hash differs")
    inventory=inspect_owned_shared_elf(raw,(SYMBOL,))
    if inventory["unresolved_imports"]!=["abort"]:
        raise ValueError("unexpected native import")
    fd=os.open(artifact,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        if os.fstat(fd).st_size!=len(raw) or os.pread(fd,len(raw)+1,0)!=raw:
            raise ValueError("held native image descriptor differs")
        image=ctypes.CDLL("/proc/self/fd/"+str(fd),mode=os.RTLD_LOCAL|os.RTLD_NOW)
        function=getattr(image,SYMBOL)
        function.restype=ctypes.c_uint64
        function.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        return fd,image,function,raw,inventory
    except BaseException:
        os.close(fd);raise


class GuardedInvoker:
    """All backing allocations stay live across the call.

    For null/address-wrap tests the effective pointer is deliberately invalid;
    source-pinned ABI guards must refuse it before Core or dereference. The
    backing allocations remain live and are retained even in those tests.
    """
    def __init__(self,function,cap):
        self.function=function;self.cap=cap;self.count=0
        self.label="unset";self.records=[];self.saved=0
    def invoke(self,payload,input_length=None,output_length=EXTENT,mode="ordinary"):
        if type(payload) is not bytes or len(payload)>8464:
            raise ValueError("raw F64 input byte bound")
        if self.count>=self.cap:
            raise ValueError("native invocation cap reached")
        ilen=len(payload) if input_length is None else input_length
        body=EXTENT+16;guard=16;size=body+32
        if type(ilen) is not int or type(output_length) is not int or not 0<=ilen<=body or not 0<=output_length<=body:
            raise ValueError("declared test extent exceeds live backing allocation")
        ino=guard+(1 if mode in ("unaligned_input","unaligned_both") else 0)
        outo=guard+(3 if mode in ("unaligned_output","unaligned_both") else 0)
        initial_in=bytearray(b"\xd3"*guard+b"\xcc"*body+b"\xe7"*guard)
        initial_in[ino:ino+len(payload)]=payload;initial_in=bytes(initial_in)
        initial_out=b"\xd3"*guard+b"\xa5"*body+b"\xe7"*guard
        incoming=ctypes.create_string_buffer(initial_in,size)
        outgoing=ctypes.create_string_buffer(initial_out,size)
        left=ctypes.addressof(incoming);right=ctypes.addressof(outgoing)
        if not(left+size<=right or right+size<=left):
            raise RuntimeError("live backing allocations overlap")
        ip=left+ino;op=right+outo
        effective="disjoint-live"
        if mode=="alias":
            op=ip;effective="deliberate-exact-alias"
        elif mode=="partial_overlap":
            op=ip+8;effective="deliberate-partial-overlap"
        elif mode=="null_input":
            ip=None;effective="deliberate-null-input"
        elif mode=="null_output":
            op=None;effective="deliberate-null-output"
        elif mode=="input_address_wrap":
            ip=(1<<64)-8;effective="deliberate-invalid-wrap-input"
        elif mode=="output_address_wrap":
            op=(1<<64)-8;effective="deliberate-invalid-wrap-output"
        elif mode not in ("ordinary","unaligned_input","unaligned_output","unaligned_both"):
            raise ValueError("undeclared pointer mode")
        self.count+=1
        begin=time.perf_counter_ns()
        returned=int(self.function(ip,ilen,op,output_length))
        native_ns=time.perf_counter_ns()-begin
        actual_in=incoming.raw;actual_out=outgoing.raw
        workspace=actual_out[outo:outo+EXTENT]
        row={"index":self.count,"label":self.label,"mode":mode,
            "packed_status":returned,"ABI_status":returned>>32,"Core_status":returned&0xffffffff,
            "input_length":ilen,"output_length":output_length,
            "input_offset":ino,"output_offset":outo,"allocation_bytes_each":size,
            "live_backing_allocations_disjoint":True,"effective_pointer_relation":effective,
            "native_wall_ns":native_ns,
            "input_whole_unchanged":actual_in==initial_in,
            "output_outside_unchanged":actual_out[:outo]==initial_out[:outo] and actual_out[outo+EXTENT:]==initial_out[outo+EXTENT:],
            "output_whole_unchanged":actual_out==initial_out,
            "input_allocation":actual_in,"output_allocation":actual_out,
            "input_payload":payload,"workspace":workspace}
        self.records.append(row)
        return row
    def __call__(self,payload):
        row=self.invoke(payload)
        if (row["ABI_status"] or row["Core_status"] or not row["input_whole_unchanged"]
            or not row["output_outside_unchanged"]):
            raise RuntimeError("native packed ABI/Core or allocation guard failed")
        return row["packed_status"],row["workspace"]
    def flush_new(self,destination):
        for row in self.records[self.saved:]:
            for kind in ("input_allocation","output_allocation"):
                raw=row[kind];name="native_%03d.%s.private.bin"%(row["index"],kind)
                durable_bytes(destination/name,raw)
                row[kind+"_artifact"]={"path":name,"bytes":len(raw),"sha256":digest(raw)}
            row["input_payload_identity"]={"bytes":len(row["input_payload"]),"sha256":digest(row["input_payload"])}
            row["workspace_identity"]={"bytes":len(row["workspace"]),"sha256":digest(row["workspace"])}
            row["canonical_prefix_sha256"]=digest(row["workspace"][:CANONICAL_BYTES])
            self.saved+=1
    def save(self,destination):
        self.flush_new(destination)
        output=[]
        for row in self.records:
            output.append({k:v for k,v in row.items()
                if k not in ("input_allocation","output_allocation","input_payload","workspace")})
        path=destination/"NATIVE_CALLS.private.json"
        if not path.exists():
            durable_json(path,{"native_invocations":self.count,"calls":output})
        return output

def event(journal,record):
    journal.write((json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode())
    journal.flush();os.fsync(journal.fileno())

def host_refusals(bridge):
    observed=[]
    def refuse(name,operation):
        try:operation()
        except (ValueError,TypeError,RuntimeError) as error:
            observed.append({"name":name,"rejected":True,"error_type":type(error).__name__})
        else:raise ArithmeticError("host refusal accepted: "+name)
    minimal=struct.pack("<QQQ",1,1,899<<52)
    invalid_raw=(
        ("mutable_raw",lambda:bridge.raw_header(bytearray(minimal))),
        ("short_raw",lambda:bridge.raw_header(bytes(15))),
        ("oversized_raw",lambda:bridge.raw_header(bytes(8465))),
        ("m_zero",lambda:bridge.raw_header(struct.pack("<QQQ",0,1,899<<52))),
        ("k_high",lambda:bridge.raw_header(struct.pack("<QQQ",1,34,899<<52))),
        ("trailing_raw",lambda:bridge.raw_header(minimal+bytes(8))),
        ("nonfinite_fast_baseline",lambda:bridge.fast_python_rows_from_raw(struct.pack("<QQQ",1,1,(2047<<52)|(1<<51)))),
        ("offgrid_fast_baseline",lambda:bridge.fast_python_rows_from_raw(struct.pack("<QQQ",1,1,(950<<52)|1))))
    for name,operation in invalid_raw:refuse(name,operation)
    zero=bytes(EXTENT)
    def mutated(changes):
        words=[0]*5610
        for index,value in changes.items():words[index]=value
        return struct.pack("<5610Q",*words)+bytes(EXTENT-CANONICAL_BYTES)
    decoder_cases=(
        ("workspace_length",zero[:-1]),("workspace_mutable",bytearray(zero)),
        ("sign_code",mutated({0:2})),("signed_zero",mutated({0:1})),
        ("digit_radix",mutated({0:1,561:1<<31})),
        ("top_limb",mutated({0:1,569:32})),
        ("unused_slot",mutated({1:1,570:1})),
        ("negative_diagonal",mutated({0:(1<<64)-1,561:1})))
    for name,workspace in decoder_cases:
        refuse(name,lambda workspace=workspace:bridge.decode_workspace(workspace,1,1))
    for name,status in (("ABI_high32",1<<32),("Core_low32",1),("status_over_u64",1<<64),("status_bool",True)):
        refuse(name,lambda status=status:bridge.native_from_raw(minimal,lambda payload:(status,zero)))
    if len(observed)!=20:
        raise ValueError("twenty pure host refusal cases required")
    return observed


def qualification(protocol,destination):
    prepared=successful_phase("prepare","RAW_F64_BANK4_FIXTURES_PREPARED_NOT_NATIVE",protocol)
    raw=read(RUN/"prepare/fixtures.private.json")
    if {"bytes":len(raw),"sha256":digest(raw)}!=prepared["fixture"]:
        raise ValueError("frozen fixture byte identity")
    fixture=json.loads(raw);cases=fixture["cases"]
    if (fixture["schema"]!="pft.hia-raw-f64-bank4-fixtures.v1" or len(cases)!=72
        or sum(c["kind"]=="valid" for c in cases)!=26
        or sum(c["kind"]=="external_refusal" for c in cases)!=46
        or len({c["name"] for c in cases})!=72):
        raise ValueError("exact new synthetic roster")
    bridge,recipe=local_modules(protocol)
    guards=host_refusals(bridge)
    descriptor,image,function,native_raw,inventory=load_native(protocol)
    invoker=GuardedInvoker(function,72);observations=[]
    try:
        with (destination/"PROGRESS.private.jsonl").open("xb") as journal:
            for index,case in enumerate(cases):
                if not case["name"] or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_" for c in case["name"]):
                    raise ValueError("unsafe fixture name")
                expected=None
                if case["oracle"] is not None:
                    rel=Path(case["oracle"]["path"])
                    if rel.is_absolute() or len(rel.parts)!=1:
                        raise ValueError("unsafe oracle relative path")
                    expected=read(RUN/"prepare"/rel)
                    if (len(expected)!=CANONICAL_BYTES or
                        {"bytes":len(expected),"sha256":digest(expected)}!={k:case["oracle"][k] for k in ("bytes","sha256")}):
                        raise ValueError("prepared synthetic oracle identity")
                event(journal,{"index":index,"name":case["name"],"state":"BEFORE_NATIVE",
                    "confirmed_native_calls":invoker.count,"maximum_next_native_calls":1})
                invoker.label="qualification/"+case["name"]
                row=invoker.invoke(bytes.fromhex(case["input_hex"]),case["input_length"],case["output_length"],case["mode"])
                invoker.flush_new(destination)
                passed=(row["ABI_status"]==case["expected_abi"] and row["Core_status"]==case["expected_core"]
                        and row["input_whole_unchanged"])
                canonical_match=None
                if expected is not None:
                    canonical_match=row["workspace"][:CANONICAL_BYTES]==expected
                    bridge.decode_workspace(row["workspace"],case["m"],case["k"])
                    passed=passed and canonical_match and row["output_outside_unchanged"]
                else:
                    passed=passed and row["output_whole_unchanged"]
                observation={"name":case["name"],"kind":case["kind"],"pass":passed,
                    "native_call_index":row["index"],"ABI_status":row["ABI_status"],"Core_status":row["Core_status"],
                    "canonical_prefix_matches":canonical_match,
                    "input_whole_allocation_unchanged":row["input_whole_unchanged"],
                    "output_outside_workspace_unchanged":row["output_outside_unchanged"],
                    "output_whole_allocation_unchanged":row["output_whole_unchanged"],
                    "input_allocation_artifact":row["input_allocation_artifact"],
                    "output_allocation_artifact":row["output_allocation_artifact"],
                    "native_wall_ns":row["native_wall_ns"],"effective_pointer_relation":row["effective_pointer_relation"]}
                observations.append(observation)
                if not passed:
                    durable_json(destination/"failed_case.private.json",{"case":case,"observation":observation})
                    raise ArithmeticError("new unit9 native qualification failed: "+case["name"])
                event(journal,{"index":index,"name":case["name"],"state":"PASSED","observation":observation})
            if invoker.count!=72 or os.pread(descriptor,len(native_raw)+1,0)!=native_raw:
                raise ValueError("qualification count or held image bookend")
        return {"status":"RAW_F64_BANK4_FINITE_NATIVE_QUALIFICATION_PASSED",
            "native_invocations":72,"valid_native_invocations":26,"external_refusals":46,
            "host_refusals":guards,"cases":observations,"fixture_identity":prepared["fixture"],
            "native_artifact_sha256":digest(native_raw),"binary_inventory":inventory,
            "actual_scientific_records_executed":0,"new_direct_bigint_Gram_evaluations":0,
            "address_wrap_cases":2,"partial_overlap_cases":1,"scratch_zero_claimed":False,
            "internal_helpers_consumer_exports":False,"internal_errors_can_partially_modify_workspace":True,
            "finite_qualification_only":True,"backend_refinement_proved":False}
    finally:
        try:invoker.save(destination)
        finally:os.close(descriptor)


def load_records(protocol,helper):
    """Admit raw original bytes and the prior exact lift once, without Gram."""
    prepared_raw=read(ROOT/protocol["source_preparation"]["path"])
    if {"bytes":len(prepared_raw),"sha256":digest(prepared_raw)}!={k:protocol["source_preparation"][k] for k in ("bytes","sha256")}:
        raise ValueError("original-F64 preparation receipt identity")
    prepared=json.loads(prepared_raw)
    if (prepared["schema"]!="pft.original-F64-prefix-preparation.v1"
        or prepared["status"]!="COMPLETED_ORIGINAL_F64_BYTE_BINDING"
        or any(prepared[key]!=0 for key in ("native_calls","Gram_evaluations","matrix_operations","model_loads","model_forwards","training_steps"))):
        raise ValueError("raw source preparation scope")
    records=[]
    for index,expected in enumerate(protocol["records"]):
        raw=read(ROOT/expected["path"])
        if {"bytes":len(raw),"sha256":digest(raw)}!={k:expected[k] for k in ("bytes","sha256")}:
            raise ValueError("actual original F64 bytes differ")
        binding=prepared["parents"][index]
        if binding!=expected["source_binding"] or binding["input"]!={"filename":Path(expected["path"]).name,"bytes":len(raw),"sha256":digest(raw),"schema":helper.INPUT_SCHEMA}:
            raise ValueError("frozen raw-source metadata identity")
        oldpin=expected["old_lift"];oldraw=read(ROOT/oldpin["path"])
        if {"bytes":len(oldraw),"sha256":digest(oldraw)}!={k:oldpin[k] for k in ("bytes","sha256")}:
            raise ValueError("old original B lift identity")
        old=json.loads(oldraw);header={k:v for k,v in old.items() if k not in ("signed_rows","integer_weights")}
        if header!=oldpin["header"] or old["schema"]!="pft.original-B-trigram-lift-record.v1":
            raise ValueError("original old source header")
        if (old["parent"]!=expected["parent"] or binding["parent"]!=expected["parent"]
            or old["source_identity"]!=binding["source_identity"]
            or old["basis_array_identity"]!=binding["basis_array_identity"]
            or old["source_npz"]!={k:binding["source_npz"][k] for k in ("bytes","sha256")}
            or old["source_archive_sha256"]!=binding["source_archive"]["sha256"]
            or old["shape"]!=[32,32] or old["source_basis_shape"]!=[768,224]
            or old["integer_weights"]!=["1"]*32 or old["source_exponent"]!=124
            or old["weight_exponent"]!=0 or old["Gram_denominator_exponent"]!=248
            or old["quantization"] is not False or old["residual_column_appended"] is not False
            or old["ordered_physical_rows"]!=list(range(32))
            or old["ordered_coordinate_columns"]!=list(range(32))
            or helper.raw_header(raw)!=(32,32)):
            raise ValueError("only source-bound original B first32x32 unit bytes")
        expected_rows=[]
        for row in old["signed_rows"]:
            parsed=[]
            for value in row:
                if type(value) is not str or not 1<=len(value)<=40 or str(int(value))!=value:
                    raise ValueError("bounded canonical old integer")
                parsed.append(int(value))
            expected_rows.append(tuple(parsed))
        # Exact bit oracle is provenance admission, not a timed Python baseline.
        if helper.oracle_rows_from_raw(raw)!=tuple(expected_rows):
            raise ValueError("original F64 bits disagree with old exact lift")
        records.append({"parent":expected["parent"],"raw":raw,
            "source_header":{"original_source_header":header,"raw_source_binding":binding},
            "input_bytes":len(raw),"input_sha256":digest(raw),
            "expected_output_identity":expected["expected_output_identity"]})
    if [x["parent"] for x in records]!=["configured_parent","latest_retained"]:
        raise ValueError("fixed two-parent order")
    return records

def timed_algorithm(name,raw,helper,invoker):
    started_wall=time.perf_counter_ns();started_cpu=time.process_time_ns()
    if name=="native_raw_f64_bank4":
        values=helper.native_from_raw(raw,invoker)
    elif name=="python_rowwise":
        values=helper.python_rowwise_from_raw(raw)
    elif name=="python_columnsum":
        values=helper.python_columnsum_from_raw(raw)
    else:raise ValueError("undeclared algorithm")
    computed_wall=time.perf_counter_ns();computed_cpu=time.process_time_ns()
    m,k=helper.raw_header(raw)
    wire=helper.encode_wide_record(values,m,k)
    ended_wall=time.perf_counter_ns();ended_cpu=time.process_time_ns()
    observation={"algorithm":name,"path_wall_ns":computed_wall-started_wall,
       "path_cpu_ns":computed_cpu-started_cpu,"serialization_wall_ns":ended_wall-computed_wall,
       "serialization_cpu_ns":ended_cpu-computed_cpu,"including_serialization_wall_ns":ended_wall-started_wall,
       "including_serialization_cpu_ns":ended_cpu-started_cpu}
    return values,wire,observation

def run_measurements(records,helper,fixtures,invoker,destination,journal):
    parents=[]
    if tuple(fixtures.WARMUP_ORDER)!=("native_raw_f64_bank4","python_rowwise","python_columnsum"):
        raise ValueError("predeclared warmup order differs")
    if tuple(tuple(x) for x in fixtures.MEASURED_ORDER)!=(
        ("native_raw_f64_bank4","python_rowwise","python_columnsum"),
        ("python_columnsum","python_rowwise","native_raw_f64_bank4"),
        ("native_raw_f64_bank4","python_columnsum","python_rowwise"),
        ("python_rowwise","python_columnsum","native_raw_f64_bank4")):
        raise ValueError("predeclared paired order differs")
    for record in records:
        parent=record["parent"];payload=record["raw"];warmups=[];warm_values={};warm_wires={}
        event(journal,{"stage":"warmup","parent":parent,"state":"BEFORE","confirmed_native_calls":invoker.count,"maximum_next_native_calls":1})
        for name in fixtures.WARMUP_ORDER:
            invoker.label="warmup/"+parent;count=invoker.count
            values,wire,timing=timed_algorithm(name,payload,helper,invoker)
            if invoker.count-count!=(1 if name=="native_raw_f64_bank4" else 0):
                raise ValueError("warmup invocation accounting")
            invoker.flush_new(destination)
            warm_values[name]=values;warm_wires[name]=wire
            warmups.append({**timing,"native_calls":invoker.count-count,"output_sha256":digest(wire),"reported_as_measured_sample":False})
        expected=warm_values["python_rowwise"];expected_wire=warm_wires["python_rowwise"]
        if any(value!=expected for value in warm_values.values()) or any(w!=expected_wire for w in warm_wires.values()):
            raise ArithmeticError("actual warmup algorithms differ")
        if {"bytes":len(expected_wire),"sha256":digest(expected_wire)}!=record["expected_output_identity"]:
            raise ArithmeticError("same-source historical canonical output identity")
        path=destination/(parent+".wide.private.json")
        with path.open("xb") as f:f.write(expected_wire)
        sync_closed_file(path)
        event(journal,{"stage":"warmup","parent":parent,"state":"PASSED","confirmed_native_calls":invoker.count})
        samples=[]
        for repetition,order in enumerate(fixtures.MEASURED_ORDER):
            event(journal,{"stage":"measurement","parent":parent,"repetition":repetition,"state":"BEFORE",
                "order":order,"confirmed_native_calls":invoker.count,"maximum_next_native_calls":1})
            for order_index,name in enumerate(order):
                invoker.label="measurement/%s/%d"%(parent,repetition);count=invoker.count
                values,wire,timing=timed_algorithm(name,payload,helper,invoker)
                if values!=expected or wire!=expected_wire or invoker.count-count!=(1 if name=="native_raw_f64_bank4" else 0):
                    raise ArithmeticError("measured same-input exact equality or invocation gate")
                invoker.flush_new(destination)
                samples.append({**timing,"repetition":repetition,"order_index":order_index,
                    "native_calls":invoker.count-count,"output_sha256":digest(wire),"pass":True})
            event(journal,{"stage":"measurement","parent":parent,"repetition":repetition,"state":"PASSED","confirmed_native_calls":invoker.count})
        medians={}
        for name in ("native_raw_f64_bank4","python_rowwise","python_columnsum"):
            selected=[x for x in samples if x["algorithm"]==name]
            if len(selected)!=4:raise ValueError("four measured samples per algorithm")
            medians[name]={field:statistics.median(x[field] for x in selected) for field in
                ("path_wall_ns","path_cpu_ns","serialization_wall_ns","including_serialization_wall_ns","including_serialization_cpu_ns")}
        best_name=min(("python_rowwise","python_columnsum"),key=lambda n:medians[n]["including_serialization_wall_ns"])
        denominator=medians[best_name]["including_serialization_wall_ns"]
        if denominator<=0:raise ValueError("nonpositive timing denominator")
        parents.append({"parent":parent,"source_header":record["source_header"],
            "input_sha256":record["input_sha256"],"shape":[32,32],"native_calls_including_warmup":5,
            "output_bytes":len(expected_wire),"output_sha256":digest(expected_wire),
            "warmups":warmups,"samples":samples,"medians":medians,
            "best_predeclared_python_baseline":best_name,
            "native_over_best_python_including_serialization":medians["native_raw_f64_bank4"]["including_serialization_wall_ns"]/denominator,
            "ratio_interpretation":"Above1 means this native bridge path was slower.",
            "statistical_significance_claimed":False})
    return parents


def actual(protocol,destination):
    qualified=successful_phase("qualify","RAW_F64_BANK4_FINITE_NATIVE_QUALIFICATION_PASSED",protocol)
    if (qualified["native_invocations"]!=72 or len(qualified["cases"])!=72
        or not all(x["pass"] is True for x in qualified["cases"])
        or len(qualified["host_refusals"])!=20 or not all(x["rejected"] is True for x in qualified["host_refusals"])):
        raise ValueError("all new finite qualification gates required")
    bridge,recipe=local_modules(protocol)
    records=load_records(protocol,bridge)
    descriptor,image,function,native_raw,inventory=load_native(protocol)
    invoker=GuardedInvoker(function,10)
    try:
        with (destination/"PROGRESS.private.jsonl").open("xb") as journal:
            parents=run_measurements(records,bridge,recipe,invoker,destination,journal)
            if invoker.count!=10 or len(invoker.records)!=10:
                raise ValueError("actual warmup/measured native count")
            if os.pread(descriptor,len(native_raw)+1,0)!=native_raw:
                raise ValueError("held image changed during cost profile")
            event(journal,{"state":"ALL_10_ACTUAL_NATIVE_CALLS_COMPLETE","confirmed_native_calls":10})
        return {"status":"RAW_F64_BANK4_ACTUAL_PAIRED_COST_COMPLETE","parents":parents,
            "native_invocations":10,"warmup_native_invocations":2,"measured_native_invocations":8,
            "direct_bigint_Gram_evaluations":20,"new_HIA_compile_calls":0,
            "new_model_loads":0,"new_model_forwards":0,"new_training_steps":0,
            "native_artifact_sha256":digest(native_raw),"native_artifact_bytes":len(native_raw),
            "binary_inventory":inventory,"output_schema":bridge.NATIVE_OUTPUT_SCHEMA,
            "serialized_output_schema":"pft.host-wide-unit-Gram-den248.v1",
            "unit_weights_only":True,"denominator_exponent":248,
            "general124_integers_supported":False,"odd_significand_bits_at_most":53,
             "input_schema":bridge.INPUT_SCHEMA,"actual_input_is_original_F64_bytes":True,
            "old_full48_plus4_and_trigram_R2_repeated":False,
            "physical_prior_complete":False,"Typed_source_admission_replaced":False,
            "sample_size":4,"warmups_reported_separately":True,"statistical_significance_claimed":False,
            "timing_scope":"In-process same-source paths; outer process records initialization, source checks and raw artifact writes; later packaging measured separately.",
            "native_path_includes":["raw immutable byte header check","HIA F64 domain validation and odd53 encoding",
                "two live guarded allocations","one FFI call","whole allocation guard checks",
                "nine-limb canonical decode","source bound and diagonal checks"],
            "common_serialization_reported_separately_and_in_total":True,
            "timers_exclude":["primary source I/O and SHA bookends","cached ELF load",
                "durable journal and raw allocation artifacts"],
            "compile_cost":"This version has its own separately budgeted build phase; never amortized silently.",
            "baseline":"Same raw F64 bytes; C unpack, exact ldexp/int and domain admission inside each path, then frozen bigint bodies AND globals with original range validation.",
            "cold_start_or_distributed_training_speedup_claimed":False}
    finally:
        try:invoker.save(destination)
        finally:os.close(descriptor)


def artifact_budget_before_result(destination,result,limit):
    files=[]
    for top in (RUN,CANDIDATE/"observers"):
        if not top.exists():continue
        for directory,subdirectories,names in os.walk(top,followlinks=False):
            directory=Path(directory)
            if any(not stat.S_ISDIR((directory/name).lstat().st_mode) for name in subdirectories):
                raise ValueError("artifact directory is not an owned regular directory")
            for name in names:
                path=directory/name;state=path.lstat()
                if not stat.S_ISREG(state.st_mode) or state.st_size>(4<<20):
                    raise ValueError("artifact is not a bounded regular file")
                files.append({"path":str(path.relative_to(CANDIDATE)),"bytes":state.st_size})
    result_bytes=len((json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    total=sum(item["bytes"] for item in files)+result_bytes
    if result_bytes>(4<<20) or total+(1<<20)>limit:
        raise ValueError("all-phase artifact budget plus final metadata reserve")
    return {"existing_bytes_all_phases":sum(item["bytes"] for item in files),
        "result_bytes_before_budget_metadata":result_bytes,"reserved_final_metadata_bytes":1<<20,
        "limit_bytes":limit,"enforcement":"Post-write prefix and conservative final metadata reservation, not a filesystem quota.",
        "file_count_before_result":len(files)}

def child(phase,expected_parent):
    started=time.monotonic();protocol_raw=read(CANDIDATE/"protocol.private.json")
    protocol=json.loads(protocol_raw);process=constrain(protocol["phases"][phase],expected_parent)
    destination=RUN/phase;durable_json(destination/"process.private.json",process)
    try:
        validate(protocol)
        sys.path.insert(0,str(PRIOR_SCOPE/"compiler/Hepta"))
        result={"prepare":prepare,"build":build,"qualify":qualification,"actual":actual}[phase](protocol,destination)
        validate(protocol)
        if read(CANDIDATE/"protocol.private.json")!=protocol_raw:
            raise ValueError("new protocol changed during run")
        usage=resource.getrusage(resource.RUSAGE_SELF)
        result.update({"schema":"pft.hia-raw-f64-bank4-observation.v1","phase":phase,
            "protocol_sha256":digest(protocol_raw),"process":process,
            "cpu_seconds":usage.ru_utime+usage.ru_stime,"wall_seconds":time.monotonic()-started,
            "peak_rss_bytes":usage.ru_maxrss*1024,"execution_admission":protocol["execution_admission"],
            "old_unknown_requests_modified":False})
        result["artifact_budget"]=artifact_budget_before_result(destination,result,protocol["artifact_total_limit_bytes"])
        durable_json(destination/"result.private.json",result)
        print(json.dumps({key:result.get(key) for key in ("status","native_invocations","cpu_seconds","wall_seconds")}))
    except BaseException as error:
        usage=resource.getrusage(resource.RUSAGE_SELF)
        failure={"schema":"pft.hia-raw-f64-bank4-failure.v1","phase":phase,"status":"FAILED",
            "protocol_sha256":digest(protocol_raw),"error_type":type(error).__name__,"error":str(error),
            "traceback":traceback.format_exc(),"cpu_seconds":usage.ru_utime+usage.ru_stime,
            "wall_seconds":time.monotonic()-started,
            "native_count_scope":"Use saved NATIVE_CALLS if present; otherwise durable group prefix gives only lower/upper bound."}
        if not (destination/"result.private.json").exists():
            durable_json(destination/"result.private.json",failure)
        raise

def supervise(phase):
    raw = read(CANDIDATE / "protocol.private.json"); protocol = json.loads(raw)
    validate(protocol)
    if phase=="prepare":
        space=os.statvfs(ROOT)
        if space.f_bavail*space.f_frsize<protocol["required_free_bytes_before_first_phase"]:
            raise ValueError("insufficient normal source-scope disk for fixed all-phase artifact budget")
    if (not hasattr(os, "WNOWAIT") or not hasattr(os, "waitid")
            or signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL):
        raise RuntimeError("non-reaping waitid and no external SIGCHLD reaper required")
    destination = RUN / phase
    destination.mkdir(parents=True, exist_ok=False, mode=0o700)
    command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--child", "--phase", phase,
               "--expected-parent-pid", str(os.getpid())]
    started = time.monotonic(); timed_out = False
    record = {"terminal_confirmed": False}; code = None
    with (destination / "stdout.txt").open("xb") as stdout, (destination / "stderr.txt").open("xb") as stderr:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                   start_new_session=True,
                                   env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
        identity = None
        record["launched_pid"] = process.pid
        try:
            identity = leader_identity(process.pid)
            assert_owned_unreaped(process, identity)
            durable_json(destination / "launch.private.json", {"leader_identity": identity, "command": command,
                       "protocol_sha256": digest(raw), "started_monotonic": started})
            deadline = started + protocol["phases"][phase]["wall_seconds"] + 5
            while terminal_without_reap(process, identity) is None:
                if time.monotonic() >= deadline:
                    timed_out = True
                    break
                time.sleep(0.05)
            code = finish_owned(process, identity, record, terminate=timed_out)
        except BaseException as error:
            record["supervisor_error"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            # Exceptions cannot signal a PID after reap or without the retained
            # same-parent/starttime/PGID/session identity.
            if process.returncode is None and identity is not None:
                try:
                    code = finish_owned(process, identity, record,
                                        terminate=terminal_without_reap(process, identity) is None)
                except BaseException as error:
                    record["cleanup_error"] = {"type": type(error).__name__, "message": str(error)}
            elif process.returncode is None:
                record["cleanup_error"] = {"type": "IdentityUnavailable",
                    "message": "no group signal or reap without the initial authenticated leader identity"}
    sync_closed_file(destination/"stdout.txt")
    sync_closed_file(destination/"stderr.txt")
    terminal = {"schema": "pft.hia-raw-f64-bank4-terminal.v1", "phase": phase,
                **record, "protocol_sha256": digest(raw),
                "exit_code": code, "timed_out": timed_out, "wall_seconds": time.monotonic() - started,
                "has_result": (destination / "result.private.json").is_file(),
                "stdout_sha256": digest((destination / "stdout.txt").read_bytes()),
                "stderr_sha256": digest((destination / "stderr.txt").read_bytes())}
    if terminal["has_result"]:
        result_raw = read(destination / "result.private.json")
        terminal["result_identity"] = {"bytes": len(result_raw), "sha256": digest(result_raw)}
    durable_json(destination / "terminal.private.json", terminal)
    print(json.dumps(terminal))
    return 0 if code == 0 and terminal["has_result"] and record["terminal_confirmed"] and not record.get("supervisor_error") and not record.get("cleanup_error") else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--phase",choices=("prepare","build","qualify","actual"),required=True)
    parser.add_argument("--child",action="store_true")
    parser.add_argument("--expected-parent-pid",type=int)
    arguments=parser.parse_args()
    if arguments.child:
        child(arguments.phase,arguments.expected_parent_pid)
    else:
        raise SystemExit(supervise(arguments.phase))
