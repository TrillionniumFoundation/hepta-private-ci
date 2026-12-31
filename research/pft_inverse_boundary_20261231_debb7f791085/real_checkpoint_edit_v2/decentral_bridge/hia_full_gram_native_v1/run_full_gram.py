"""New bounded HIA full-Gram qualification; old primitive runs are immutable."""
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
import traceback
ROOT = Path(__file__).resolve().parent.parent
CANDIDATE = ROOT / "full_gram_candidate"
RUN = CANDIDATE / "run"
EXTENT=33680
CANONICAL_BYTES=3927*8
LIMB_BASE=1<<31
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


def validate(protocol):
    if protocol["schema"]!="pft.hia-full-gram-rog-qualification.v1":
        raise ValueError("protocol schema mismatch")
    if sys.flags.optimize!=0 or any(key.startswith("HEPTA_HIA_") or key in {"LD_PRELOAD","LD_AUDIT"} for key in os.environ):
        raise ValueError("selected compiler/loader or optimized assertion mode is present")
    if protocol["root"]!=str(ROOT):
        raise ValueError("frozen source root differs")
    if protocol["external_exports"]!=[["pft_gram6",EXTENT]]:
        raise ValueError("full Gram foreign-buffer ABI differs")
    for item in protocol["inputs"]:
        relative=Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe frozen input path")
        data=read(ROOT/relative)
        if len(data)!=item["bytes"] or digest(data)!=item["sha256"]:
            raise ValueError("protocol input identity mismatch: "+item["path"])
    manifest=json.loads(read(ROOT/"compiler_manifest.private.json"))
    if manifest["file_count"]!=55 or manifest["total_bytes"]!=748849 or manifest["commit"]!=protocol["compiler_commit"]:
        raise ValueError("compiler closure differs")
    for item in manifest["files"]:
        data=read(ROOT/"compiler/Hepta"/item["path"])
        if len(data)!=item["bytes"] or digest(data)!=item["sha256"]:
            raise ValueError("compiler source identity mismatch: "+item["path"])
    host=json.loads(read(ROOT/"host_audit.rog.private.json"))
    for item in [host["python"],host["ld"],*host["link_dependencies"]]:
        data=read(item["path"],16<<20)
        if len(data)!=item["bytes"] or digest(data)!=item["sha256"]:
            raise ValueError("host dependency identity mismatch: "+item["path"])
    if Path(sys.executable).resolve()!=Path(host["python"]["path"]) or sys.byteorder!="little" or ctypes.sizeof(ctypes.c_void_p)!=8:
        raise ValueError("host Python or SysV64/little-endian ABI differs")
    baseline=json.loads(read(ROOT/"run/qualify/result.private.json"))
    terminal=json.loads(read(ROOT/"run/qualify/terminal.private.json"))
    if (baseline["status"]!="HIA_LIMB_PRIMITIVES_FINITE_NATIVE_QUALIFICATION_PASSED"
        or baseline["native_primitive_invocations"]!=144 or len(baseline["cases"])!=144
        or not all(item["pass"] is True for item in baseline["cases"])
        or baseline["protocol_sha256"]!=protocol["baseline_primitive_protocol_sha256"]
        or terminal["terminal_confirmed"] is not True or terminal["exit_code"]!=0
        or terminal.get("supervisor_error") or terminal.get("cleanup_error")):
        raise ValueError("original 144-case primitive gate unavailable")
    return manifest,host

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
    spec=importlib.util.spec_from_file_location("pft_frozen_full_gram_fixture_recipe",CANDIDATE/"make_full_fixtures.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    result=module.prepare(destination)
    if result["synthetic_oracles_generated"]!=20 or result["external_refusals_prepared"]!=28 or result["native_invocations"]!=0:
        raise ValueError("fixture recipe scope differs")
    return result

def build(protocol,destination):
    successful_phase("prepare","HIA_FULL_GRAM_FIXTURES_PREPARED_NOT_NATIVE",protocol)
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
        result=build_core(read(CANDIDATE/"gram6.core.json").decode("utf-8"),
             destination/"full_gram6.so",backend="native",kind="shared",linker=protocol["linker"],
             target="x86_64-unknown-linux-gnu",foreign_buffer_exports=(("pft_gram6",33680),),
             command_log=commands)
    finally:
        sys.setprofile(None)
        observed["after"]=owner_snapshot()
        durable_json(destination/"BYTE_WRAPPER_OWNER.private.json",observed)
    if observed["before"]!=observed["after"] or not all(observed["call_counts"].get(name,0)>0 for name in names):
        raise ValueError("actual wrapper dispatch/reference owner was not observed")
    if (result["status"]!="native_emitted_not_executed" or result["exports"]!=["pft_gram6"]
        or result["claims"]["self_hosted"] or result["claims"]["native_execution_qualified"]
        or not result["claims"]["direct_machine_code"]
        or result["binary_inventory"]["unresolved_imports"]!=["abort"]
        or result["artifact_bytes"]>protocol["max_artifact_bytes"]):
        raise ValueError("compiled full Gram artifact escaped exact ABI scope")
    return {"status":"HIA_FULL_GRAM_HOSTED_DIRECT_NATIVE_BUILT_NOT_EXECUTED","build":result,
            "commands":commands,"actual_byte_wrapper_owner":observed,"native_invocations":0,
            "actual_scientific_records_executed":0}

def load_native(protocol):
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    built=successful_phase("build","HIA_FULL_GRAM_HOSTED_DIRECT_NATIVE_BUILT_NOT_EXECUTED",protocol)
    artifact=RUN/"build/full_gram6.so"
    raw=read(artifact,protocol["max_artifact_bytes"])
    if len(raw)!=built["build"]["artifact_bytes"] or digest(raw)!=built["build"]["artifact_sha256"]:
        raise ValueError("native artifact hash differs")
    inventory=inspect_owned_shared_elf(raw,("pft_gram6",))
    if inventory["unresolved_imports"]!=["abort"]:
        raise ValueError("unexpected native import")
    fd=os.open(artifact,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        if os.fstat(fd).st_size!=len(raw) or os.pread(fd,len(raw)+1,0)!=raw:
            raise ValueError("held native image descriptor differs")
        image=ctypes.CDLL("/proc/self/fd/"+str(fd),mode=os.RTLD_LOCAL|os.RTLD_NOW)
        function=image.pft_gram6
        function.restype=ctypes.c_uint64
        function.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        return fd,image,function,raw,inventory
    except BaseException:
        os.close(fd);raise

def invoke_case(function,case,destination):
    if not case["name"] or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_" for c in case["name"]):
        raise ValueError("unsafe case name")
    payload=bytes.fromhex(case["input_hex"])
    body=EXTENT+16;guard=16;size=body+2*guard
    mode=case["mode"];in_offset=guard+(1 if mode=="unaligned_input" else 0)
    out_offset=guard+(3 if mode=="unaligned_output" else 0)
    if len(payload)>8720 or in_offset+len(payload)>guard+body:
        raise ValueError("input fixture exceeds full fixed Gram domain")
    if not (0<=case["input_length"]<=body and 0<=case["output_length"]<=body):
        raise ValueError("declared extent exceeds a live allocation")
    before_in=bytearray(b"\xd3"*guard+b"\xcc"*body+b"\xe7"*guard)
    before_in[in_offset:in_offset+len(payload)]=payload
    before_in=bytes(before_in)
    before_out=b"\xd3"*guard+b"\xa5"*body+b"\xe7"*guard
    incoming=ctypes.create_string_buffer(before_in,size)
    outgoing=ctypes.create_string_buffer(before_out,size)
    in_base=ctypes.addressof(incoming);out_base=ctypes.addressof(outgoing)
    if not (in_base+size<=out_base or out_base+size<=in_base):
        raise ValueError("live independent allocations overlap")
    ip=in_base+in_offset;op=out_base+out_offset
    if mode=="alias":op=ip
    elif mode=="null_input":ip=None
    elif mode=="null_output":op=None
    elif mode not in ("ordinary","unaligned_input","unaligned_output"):
        raise ValueError("unknown pointer mode")
    begin=time.perf_counter_ns()
    returned=int(function(ip,case["input_length"],op,case["output_length"]))
    native_ns=time.perf_counter_ns()-begin
    actual_in=incoming.raw;actual_out=outgoing.raw
    abi,core=returned>>32,returned&0xffffffff
    input_unchanged=actual_in==before_in
    outside_unchanged=(actual_out[:out_offset]==before_out[:out_offset]
                       and actual_out[out_offset+EXTENT:]==before_out[out_offset+EXTENT:])
    whole_output_unchanged=actual_out==before_out
    prefix=None;canonical_match=False;canonical_valid=False;unused_zero=None
    if case["expected_canonical_hex"] is not None:
        expected=bytes.fromhex(case["expected_canonical_hex"])
        if len(expected)!=CANONICAL_BYTES:
            raise ValueError("frozen canonical oracle width")
        prefix=actual_out[out_offset:out_offset+CANONICAL_BYTES]
        canonical_match=prefix==expected
        words=struct.unpack("<3927Q",prefix)
        k=case["k"];used=k*(k+1)//2
        signs=words[:561];digits=words[561:]
        canonical_valid=all(d<LIMB_BASE for d in digits) and all(s in (0,1,(1<<64)-1) for s in signs)
        canonical_valid=canonical_valid and all((signs[t]==0)==(not any(digits[6*t:6*t+6])) for t in range(561))
        unused_zero=not any(signs[used:]) and not any(digits[used*6:])
        output_match=canonical_match and canonical_valid and unused_zero and outside_unchanged
    else:
        output_match=whole_output_unchanged
    passed=(abi==case["expected_abi"] and core==case["expected_core"] and input_unchanged and output_match)
    observation={"name":case["name"],"kind":case["kind"],"mode":mode,"pass":passed,
        "returned_u64_hex":format(returned,"016x"),"ABI_status":abi,"Core_status":core,
        "live_disjoint_allocations":True,"allocation_bytes_each":size,
        "input_whole_allocation_unchanged":input_unchanged,
        "output_outside_workspace_unchanged":outside_unchanged,
        "output_whole_allocation_unchanged":whole_output_unchanged,
        "canonical_prefix_matches":canonical_match if prefix is not None else None,
        "canonical_sign_limb_encoding":canonical_valid if prefix is not None else None,
        "unused_canonical_slots_zero":unused_zero,
        "scratch_required_all_zero":False,"native_call_nanoseconds":native_ns,
        "input_allocation_sha256":digest(actual_in),"output_allocation_sha256":digest(actual_out),
        "static_digit_multiplications":case["static_digit_multiplications"],
        "static_row_end_carries":case["static_row_end_carries"]}
    if prefix is not None:
        observation["canonical_prefix_sha256"]=digest(prefix)
        workspace=actual_out[out_offset:out_offset+EXTENT]
        name=case["name"]+".workspace.private.bin"
        with (destination/name).open("xb") as f:f.write(workspace)
        sync_closed_file(destination/name)
        observation["workspace_artifact"]={"path":name,"bytes":len(workspace),"sha256":digest(workspace)}
    if not passed:
        durable_json(destination/"failed_case.private.json",
                  {"case":case,"observation":observation,"actual_input_hex":actual_in.hex(),
                   "actual_output_hex":actual_out.hex()})
        raise ValueError("full Gram native case failed: "+case["name"])
    return observation

def qualification(protocol,destination):
    prepared=successful_phase("prepare","HIA_FULL_GRAM_FIXTURES_PREPARED_NOT_NATIVE",protocol)
    fixture_raw=read(RUN/"prepare/full_fixtures.private.json")
    if {"bytes":len(fixture_raw),"sha256":digest(fixture_raw)}!=prepared["fixture"]:
        raise ValueError("prepared fixture identity differs")
    fixture=json.loads(fixture_raw);cases=fixture["cases"]
    if (fixture["schema"]!="pft.hia-full-gram-synthetic-fixtures.v1" or len(cases)!=48
        or sum(c["kind"]=="valid" for c in cases)!=20 or sum(c["kind"]=="external_refusal" for c in cases)!=28
        or len({c["name"] for c in cases})!=48):
        raise ValueError("full synthetic case roster differs")
    descriptor,image,function,raw,inventory=load_native(protocol)
    observations=[]
    try:
        with (destination/"CASE_PROGRESS.private.jsonl").open("xb") as progress:
            for index,case in enumerate(cases):
                progress.write((json.dumps({"index":index,"name":case["name"],"state":"BEFORE_NATIVE"},sort_keys=True)+"\n").encode());progress.flush();os.fsync(progress.fileno())
                observation=invoke_case(function,case,destination);observations.append(observation)
                progress.write((json.dumps({"index":index,"name":case["name"],"state":"PASSED","observation":observation},sort_keys=True)+"\n").encode());progress.flush();os.fsync(progress.fileno())
        if os.pread(descriptor,len(raw)+1,0)!=raw:
            raise ValueError("native image changed during qualification")
    finally:os.close(descriptor)
    return {"status":"HIA_FULL_GRAM_SYNTHETIC_NATIVE_QUALIFICATION_PASSED",
       "native_invocations":48,"valid_native_invocations":20,"external_refusals":28,"cases":observations,
       "fixture_identity":prepared["fixture"],"native_artifact_sha256":digest(raw),"binary_inventory":inventory,
       "actual_scientific_records_executed":0,"finite_synthetic_qualification":True,
       "selfhost_compiler_used":False,"execution_admission":protocol["execution_admission"],"backend_refinement_proved":False}

def canonical_integer(text,minimum,maximum):
    if type(text) is not str or not text or len(text)>32:
        raise ValueError("bounded canonical decimal integer required")
    value=int(text)
    if str(value)!=text or not minimum<=value<=maximum:
        raise ValueError("noncanonical or out-of-domain decimal source")
    return value

def actual(protocol,destination):
    qualified=successful_phase("qualify","HIA_FULL_GRAM_SYNTHETIC_NATIVE_QUALIFICATION_PASSED",protocol)
    if (qualified["native_invocations"]!=48 or len(qualified["cases"])!=48
        or not all(item["pass"] is True for item in qualified["cases"])):
        raise ValueError("complete synthetic qualification prerequisite missing")
    payload_raw=read(CANDIDATE/"reference_payload.private.json")
    identity={"bytes":len(payload_raw),"sha256":digest(payload_raw)}
    if identity!=protocol["reference_payload"]:
        raise ValueError("original lifted reference byte identity differs")
    payload=json.loads(payload_raw)
    if (payload["schema"]!="pft.limb-gram-private-lifted-payload.v1"
        or payload["kernel_sha256"]!=protocol["reference_kernel_sha256"]
        or payload["original_archive_sha256"]!=protocol["reference_archive_sha256"]
        or set(payload["parents"])!={"configured_parent","latest_retained"}):
        raise ValueError("reference origin differs")
    cases=[];source_identities={}
    for parent_name in ("configured_parent","latest_retained"):
        parent=payload["parents"][parent_name]
        weights=[canonical_integer(n,0,(1<<52)-1) for n in parent["integer_weights"]]
        rows=[[canonical_integer(z,-(1<<62)+1,(1<<62)-1) for z in row]
              for row in parent["signed_augmented_rows"]]
        if len(weights)!=28 or len(rows)!=28 or not all(len(row)==33 for row in rows):
            raise ValueError("real frozen lifted shape differs")
        exponents=parent["exponents"]
        if (exponents["common_gram_exponent"]!=2*exponents["common_source_exponent"]+exponents["common_weight_exponent"]
            or exponents["common_gram_exponent"]!=181
            or exponents["maximum_source_bits"]!=62 or exponents["maximum_weight_bits"]!=52):
            raise ValueError("real frozen exponent scope differs")
        entries=parent["upper_triangle"]
        if len(entries)!=561:
            raise ValueError("reference must contain every upper-triangle entry")
        words=[0]*3927;t=0
        for j in range(33):
            for ell in range(j,33):
                entry=entries[t]
                if type(entry) is not list or len(entry)!=4:
                    raise ValueError("reference entry structure")
                jj,ll,sign,digits=entry
                if (type(jj) is not int or type(ll) is not int or (jj,ll)!=(j,ell)
                    or type(sign) is not int or sign not in (-1,0,1)
                    or type(digits) is not list or len(digits)!=6
                    or any(type(d) is not int or not 0<=d<LIMB_BASE for d in digits)
                    or (sign==0)!=(not any(digits))):
                    raise ValueError("reference upper triangle is not ordered canonical six-limb output")
                words[t]=sign&((1<<64)-1)
                words[561+6*t:561+6*t+6]=digits;t+=1
        expected=struct.pack("<3927Q",*words)
        pins=parent["original_source_pins"]
        if set(pins)!={"context.private.json","projected_raw.private.npz","stat.private.json"}:
            raise ValueError("reference source pin roster differs")
        for pin in pins.values():
            if (type(pin["bytes"]) is not int or pin["bytes"]<=0
                or type(pin["sha256"]) is not str or len(pin["sha256"])!=64
                or any(c not in "0123456789abcdef" for c in pin["sha256"])):
                raise ValueError("reference source identity malformed")
        source_identities[parent_name]={"original_source_pins":pins,"exponents":exponents,
            "expected_canonical_prefix_sha256":digest(expected),"original_rows":28,"columns":33}
        for m in (28,32):
            ns=weights+[0]*(m-28);zs=rows+[[0]*33 for _ in range(m-28)]
            packed=[m,33]+ns+[z&((1<<64)-1) for row in zs for z in row]
            incoming=struct.pack("<"+"Q"*len(packed),*packed)
            cases.append({"name":parent_name+"_"+str(m),"kind":"existing_lifted_record","mode":"ordinary",
                "input_hex":incoming.hex(),"input_length":len(incoming),"output_length":EXTENT,
                "m":m,"k":33,"expected_abi":0,"expected_core":0,
                "expected_canonical_hex":expected.hex(),"parent":parent_name,"zero_padding_rows":m-28,
                "static_digit_multiplications":m*(4*33+8*561),"static_row_end_carries":m*(2*33+4*561)})
    descriptor,image,function,raw,inventory=load_native(protocol)
    if digest(raw)!=qualified["native_artifact_sha256"]:
        os.close(descriptor)
        raise ValueError("actual image differs from qualified native image")
    observations=[]
    try:
        with (destination/"CASE_PROGRESS.private.jsonl").open("xb") as progress:
            for index,case in enumerate(cases):
                progress.write((json.dumps({"index":index,"name":case["name"],"state":"BEFORE_NATIVE"},sort_keys=True)+"\n").encode());progress.flush();os.fsync(progress.fileno())
                observation=invoke_case(function,case,destination)
                observation.update(parent=case["parent"],rows=case["m"],zero_padding_rows=case["zero_padding_rows"],
                                   upper_triangle_entries_compared=561)
                observations.append(observation)
                progress.write((json.dumps({"index":index,"state":"PASSED","observation":observation},sort_keys=True)+"\n").encode());progress.flush();os.fsync(progress.fileno())
        if os.pread(descriptor,len(raw)+1,0)!=raw:
            raise ValueError("native image changed during actual calls")
    finally:os.close(descriptor)
    for start in (0,2):
        if observations[start]["canonical_prefix_sha256"]!=observations[start+1]["canonical_prefix_sha256"]:
            raise ValueError("28-row and zero-padded 32-row canonical outputs differ")
    return {"status":"HIA_FULL_GRAM_EXISTING_LIFTED_RECORDS_MATCHED",
        "native_invocations":4,"distinct_existing_scientific_records":2,"actual_scientific_records_executed":2,
        "actual_Gram_invocations":4,"cases":observations,"reference_payload_identity":identity,
        "source_identities":source_identities,"native_artifact_sha256":digest(raw),"binary_inventory":inventory,
        "canonical_entries_compared_per_call":561,"padding_invariance_canonical_only":True,
        "actual_reference_Gram_recomputed":0,"new_independent_records":0,
        "static_digit_multiplications":554400,"static_row_end_carries":277200,
        "Typed_source_admission_replaced":False,"selfhost_compiler_used":False,
        "execution_admission":protocol["execution_admission"],"backend_refinement_proved":False}

def child(phase,expected_parent):
    started=time.monotonic()
    protocol_raw=read(CANDIDATE/"protocol.private.json");protocol=json.loads(protocol_raw)
    process=constrain(protocol["phases"][phase],expected_parent)
    destination=RUN/phase
    durable_json(destination/"process.private.json",process)
    try:
        manifest,host=validate(protocol)
        sys.path.insert(0,str(ROOT/"compiler/Hepta"))
        operation={"prepare":prepare,"build":build,"qualify":qualification,"actual":actual}[phase]
        result=operation(protocol,destination)
        validate(protocol)
        if read(CANDIDATE/"protocol.private.json")!=protocol_raw:
            raise ValueError("protocol changed during phase")
        usage=resource.getrusage(resource.RUSAGE_SELF)
        result.update({"schema":"pft.hia-full-gram-observation.v1","phase":phase,
            "protocol_sha256":digest(protocol_raw),"process":process,
            "compiler_commit":manifest["commit"],"producer":"hosted-python",
            "cpu_seconds":usage.ru_utime+usage.ru_stime,
            "wall_seconds":time.monotonic()-started,"peak_rss_bytes":usage.ru_maxrss*1024,
            "new_remote_discovery_calls":0,"old_unknown_request_modified":False,
            "new_model_loads":0,"new_model_forwards":0,"execution_admission":protocol["execution_admission"]})
        durable_json(destination/"result.private.json",result)
        print(json.dumps({key:result[key] for key in ("status","phase","wall_seconds","cpu_seconds","native_invocations")}))
    except BaseException as error:
        usage=resource.getrusage(resource.RUSAGE_SELF)
        failure={"schema":"pft.hia-full-gram-failed-observation.v1","status":"FAILED","phase":phase,
          "protocol_sha256":digest(protocol_raw),"error_type":type(error).__name__,"error":str(error),
          "traceback":traceback.format_exc(),"cpu_seconds":usage.ru_utime+usage.ru_stime,
          "wall_seconds":time.monotonic()-started,"peak_rss_bytes":usage.ru_maxrss*1024,
          "native_invocations":"Consult flushed CASE_PROGRESS and failed_case; do not infer zero or completion.",
          "success":False}
        if not (destination/"result.private.json").exists():
            durable_json(destination/"result.private.json",failure)
        raise
def supervise(phase):
    raw = read(CANDIDATE / "protocol.private.json"); protocol = json.loads(raw)
    validate(protocol)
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
    terminal = {"schema": "pft.hia-full-gram-process-terminal.v1", "phase": phase,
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
