"""Independent unit-trigram qualification and paired bigint cost profile."""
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
ROOT = Path(__file__).resolve().parent.parent
CANDIDATE = ROOT / "candidate"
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
    if protocol["schema"]!="pft.hia-unit-trigram-cost.rog.v1" or protocol["root"]!=str(ROOT):
        raise ValueError("new independent protocol root/schema differs")
    if sys.flags.optimize!=0 or any(k.startswith("HEPTA_HIA_") or k in ("LD_PRELOAD","LD_AUDIT") for k in os.environ):
        raise ValueError("selected foreign compiler/loader or optimized assertions")
    for item in protocol["inputs"]:
        rel=Path(item["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("unsafe input path")
        raw=read(ROOT/rel)
        if len(raw)!=item["bytes"] or digest(raw)!=item["sha256"]:
            raise ValueError("new profile frozen input identity differs: "+item["path"])
    if (protocol["native_call_cap"]!=48 or protocol["synthetic_cases"]!=6
        or protocol["warmups_per_parent"]!=1 or protocol["measured_repetitions"]!=4
        or protocol["unit_weights"] is not True or protocol["denominator_exponent"]!=248):
        raise ValueError("finite count or unit profile changed")
    return prior_owner(protocol)

def load_records(protocol,helper):
    records=[]
    for expected in protocol["records"]:
        raw=read(ROOT/expected["path"])
        if len(raw)!=expected["bytes"] or digest(raw)!=expected["sha256"]:
            raise ValueError("actual B record identity differs")
        value=json.loads(raw)
        header={k:v for k,v in value.items() if k not in ("signed_rows","integer_weights")}
        if header!=expected["header"] or value["schema"]!="pft.original-B-trigram-lift-record.v1":
            raise ValueError("actual B exact-source binding differs")
        if (value["shape"]!=[32,32] or value["integer_weights"]!=["1"]*32
            or value["source_exponent"]!=124 or value["weight_exponent"]!=0
            or value["Gram_denominator_exponent"]!=248 or value["quantization"] is not False
            or value["residual_column_appended"] is not False
            or value["ordered_physical_rows"]!=list(range(32))
            or value["ordered_coordinate_columns"]!=list(range(32))):
            raise ValueError("only original unit B first32x32 is admitted")
        rows=[]
        for row in value["signed_rows"]:
            parsed=[]
            for text in row:
                if type(text) is not str or not 1<=len(text)<=40:
                    raise ValueError("bounded canonical source decimal")
                integer=int(text)
                if str(integer)!=text:
                    raise ValueError("source decimal not canonical")
                parsed.append(integer)
            rows.append(tuple(parsed))
        rows=helper.validate_rows(rows)
        if len(rows)!=32 or len(rows[0])!=32:
            raise ValueError("actual source row shape")
        records.append({"parent":value["parent"],"rows":rows,"source_header":header,
                        "input_bytes":len(raw),"input_sha256":digest(raw)})
    if [x["parent"] for x in records]!=["configured_parent","latest_retained"]:
        raise ValueError("fixed two-parent order")
    return records

class NativeInvoker:
    def __init__(self,function,cap):
        self.function=function;self.cap=cap;self.count=0;self.label="unset";self.records=[]
    def __call__(self,payload):
        if type(payload) is not bytes or not 16<=len(payload)<=8720:
            raise ValueError("encoded source byte bound")
        if self.count>=self.cap:
            raise ValueError("native invocation cap reached")
        body=EXTENT+16;guard=16;size=body+32
        initial_in=bytearray(b"\xd3"*guard+b"\xcc"*body+b"\xe7"*guard)
        initial_in[guard:guard+len(payload)]=payload;initial_in=bytes(initial_in)
        initial_out=b"\xd3"*guard+b"\xa5"*body+b"\xe7"*guard
        incoming=ctypes.create_string_buffer(initial_in,size);outgoing=ctypes.create_string_buffer(initial_out,size)
        left=ctypes.addressof(incoming);right=ctypes.addressof(outgoing)
        if not(left+size<=right or right+size<=left):
            raise RuntimeError("live native allocations overlap")
        self.count+=1
        start=time.perf_counter_ns()
        status=int(self.function(left+guard,len(payload),right+guard,EXTENT))
        native_ns=time.perf_counter_ns()-start
        actual_in=incoming.raw;actual_out=outgoing.raw
        input_ok=actual_in==initial_in
        outside_ok=(actual_out[:guard]==initial_out[:guard] and actual_out[guard+EXTENT:]==initial_out[guard+EXTENT:])
        workspace=actual_out[guard:guard+EXTENT]
        self.records.append({"index":self.count,"label":self.label,"packed_status":status,
            "native_wall_ns":native_ns,"input_whole_unchanged":input_ok,"output_outside_unchanged":outside_ok,
            "input":payload,"workspace":workspace})
        if status>>32 or status&0xffffffff or not input_ok or not outside_ok:
            raise RuntimeError("native ABI/Core or full allocation canary gate failed")
        return status,workspace
    def save(self,destination):
        rows=[]
        for record in self.records:
            out={k:v for k,v in record.items() if k not in ("input","workspace")}
            for kind in ("input","workspace"):
                raw=record[kind];name="native_%03d.%s.private.bin"%(record["index"],kind)
                path=destination/name
                with path.open("xb") as f:f.write(raw)
                sync_closed_file(path)
                out[kind+"_artifact"]={"path":name,"bytes":len(raw),"sha256":digest(raw)}
            rows.append(out)
        durable_json(destination/"NATIVE_CALLS.private.json",{"native_invocations":self.count,"calls":rows})
        return rows

def event(journal,record):
    journal.write((json.dumps(record,sort_keys=True)+"\n").encode());journal.flush();os.fsync(journal.fileno())

def timed_algorithm(name,rows,helper,invoker):
    started_wall=time.perf_counter_ns();started_cpu=time.process_time_ns()
    if name=="native_bridge":
        values=helper.bridge_unit124(rows,invoker)
    elif name=="python_rowwise":
        values=helper.direct_unit_rowwise(rows)
    elif name=="python_columnsum":
        values=helper.direct_unit_columnsum(rows)
    else:raise ValueError("undeclared algorithm")
    computed_wall=time.perf_counter_ns();computed_cpu=time.process_time_ns()
    wire=helper.encode_wide_record(values,len(rows),len(rows[0]))
    ended_wall=time.perf_counter_ns();ended_cpu=time.process_time_ns()
    observation={"algorithm":name,"path_wall_ns":computed_wall-started_wall,
       "path_cpu_ns":computed_cpu-started_cpu,"serialization_wall_ns":ended_wall-computed_wall,
       "serialization_cpu_ns":ended_cpu-computed_cpu,"including_serialization_wall_ns":ended_wall-started_wall,
       "including_serialization_cpu_ns":ended_cpu-started_cpu}
    return values,wire,observation

def run_qualification(helper,fixtures,invoker,destination,journal):
    guards=fixtures.run_guard_cases(helper)
    if len(guards)!=18 or not all(x["rejected"] is True for x in guards):
        raise ValueError("pure interface refusal gate")
    cases=fixtures.synthetic_cases(helper.R)
    if len(cases)!=6 or len({name for name,_ in cases})!=6:
        raise ValueError("frozen six-case bridge qualification roster")
    observations=[]
    for name,rows in cases:
        event(journal,{"stage":"synthetic","case":name,"state":"BEFORE","confirmed_native_calls":invoker.count,"maximum_next_native_calls":3})
        left=helper.direct_unit_rowwise(rows);right=helper.direct_unit_columnsum(rows)
        if left!=right:raise ArithmeticError("independent bigint oracles differ")
        invoker.label="synthetic/"+name;count=invoker.count
        values,wire,timing=timed_algorithm("native_bridge",rows,helper,invoker)
        if invoker.count-count!=3 or values!=left:
            raise ArithmeticError("finite native bridge differs from direct bigint")
        expected=helper.encode_wide_record(left,len(rows),len(rows[0]))
        if wire!=expected:
            raise ArithmeticError("native wide-output schema differs")
        path=destination/(name+".wide.private.json")
        with path.open("xb") as f:f.write(wire)
        sync_closed_file(path)
        observation={"name":name,"shape":[len(rows),len(rows[0])],"pass":True,"native_calls":3,
            "output_bytes":len(wire),"output_sha256":digest(wire),"native_path_timing":timing,
            "direct_bigint_algorithms_agree":True,"denominator_exponent":248}
        observations.append(observation)
        event(journal,{"stage":"synthetic","case":name,"state":"PASSED","confirmed_native_calls":invoker.count})
    if invoker.count!=18:
        raise ValueError("synthetic bridge native count differs")
    return {"pure_refusals":guards,"synthetic_cases":observations,"native_invocations":18,
            "direct_bigint_Gram_evaluations":12}

def run_measurements(records,helper,fixtures,invoker,destination,journal):
    parents=[]
    if tuple(fixtures.WARMUP_ORDER)!=("native_bridge","python_rowwise","python_columnsum"):
        raise ValueError("predeclared warmup order differs")
    if tuple(tuple(x) for x in fixtures.MEASURED_ORDER)!=(
        ("native_bridge","python_rowwise","python_columnsum"),
        ("python_columnsum","python_rowwise","native_bridge"),
        ("native_bridge","python_columnsum","python_rowwise"),
        ("python_rowwise","python_columnsum","native_bridge")):
        raise ValueError("predeclared paired order differs")
    for record in records:
        parent=record["parent"];rows=record["rows"];warmups=[];warm_values={};warm_wires={}
        event(journal,{"stage":"warmup","parent":parent,"state":"BEFORE","confirmed_native_calls":invoker.count,"maximum_next_native_calls":3})
        for name in fixtures.WARMUP_ORDER:
            invoker.label="warmup/"+parent;count=invoker.count
            values,wire,timing=timed_algorithm(name,rows,helper,invoker)
            if invoker.count-count!=(3 if name=="native_bridge" else 0):
                raise ValueError("warmup invocation accounting")
            warm_values[name]=values;warm_wires[name]=wire
            warmups.append({**timing,"native_calls":invoker.count-count,"output_sha256":digest(wire),"reported_as_measured_sample":False})
        expected=warm_values["python_rowwise"];expected_wire=warm_wires["python_rowwise"]
        if any(value!=expected for value in warm_values.values()) or any(w!=expected_wire for w in warm_wires.values()):
            raise ArithmeticError("actual warmup algorithms differ")
        path=destination/(parent+".wide.private.json")
        with path.open("xb") as f:f.write(expected_wire)
        sync_closed_file(path)
        event(journal,{"stage":"warmup","parent":parent,"state":"PASSED","confirmed_native_calls":invoker.count})
        samples=[]
        for repetition,order in enumerate(fixtures.MEASURED_ORDER):
            event(journal,{"stage":"measurement","parent":parent,"repetition":repetition,"state":"BEFORE",
                "order":order,"confirmed_native_calls":invoker.count,"maximum_next_native_calls":3})
            for order_index,name in enumerate(order):
                invoker.label="measurement/%s/%d"%(parent,repetition);count=invoker.count
                values,wire,timing=timed_algorithm(name,rows,helper,invoker)
                if values!=expected or wire!=expected_wire or invoker.count-count!=(3 if name=="native_bridge" else 0):
                    raise ArithmeticError("measured same-input exact equality or invocation gate")
                samples.append({**timing,"repetition":repetition,"order_index":order_index,
                    "native_calls":invoker.count-count,"output_sha256":digest(wire),"pass":True})
            event(journal,{"stage":"measurement","parent":parent,"repetition":repetition,"state":"PASSED","confirmed_native_calls":invoker.count})
        medians={}
        for name in ("native_bridge","python_rowwise","python_columnsum"):
            selected=[x for x in samples if x["algorithm"]==name]
            if len(selected)!=4:raise ValueError("four measured samples per algorithm")
            medians[name]={field:statistics.median(x[field] for x in selected) for field in
                ("path_wall_ns","path_cpu_ns","serialization_wall_ns","including_serialization_wall_ns","including_serialization_cpu_ns")}
        best_name=min(("python_rowwise","python_columnsum"),key=lambda n:medians[n]["including_serialization_wall_ns"])
        denominator=medians[best_name]["including_serialization_wall_ns"]
        if denominator<=0:raise ValueError("nonpositive timing denominator")
        parents.append({"parent":parent,"source_header":record["source_header"],
            "input_sha256":record["input_sha256"],"shape":[32,32],"native_calls_including_warmup":15,
            "output_bytes":len(expected_wire),"output_sha256":digest(expected_wire),
            "warmups":warmups,"samples":samples,"medians":medians,
            "best_predeclared_python_baseline":best_name,
            "native_over_best_python_including_serialization":medians["native_bridge"]["including_serialization_wall_ns"]/denominator,
            "ratio_interpretation":"Above1 means this native bridge path was slower.",
            "statistical_significance_claimed":False})
    return parents

def science(protocol,destination,old,previous):
    pins={item["path"]:item["sha256"] for item in protocol["inputs"]}
    helper=import_file("_pft_frozen_unit_trigram",CANDIDATE/"trigram_unit_bridge.py",pins["candidate/trigram_unit_bridge.py"])
    fixtures=import_file("_pft_frozen_trigram_cases",CANDIDATE/"fixed_cases.py",pins["candidate/fixed_cases.py"])
    records=load_records(protocol,helper)
    sys.path.insert(0,str(PRIOR_SCOPE/"compiler/Hepta"))
    descriptor,image,function,native_raw,inventory=old.load_native(previous)
    if digest(native_raw)!=PRIOR_NATIVE_SHA:
        os.close(descriptor);raise ValueError("cached native image changed")
    if function.restype is not ctypes.c_uint64 or function.argtypes!=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]:
        os.close(descriptor);raise ValueError("packed native ABI declaration differs")
    invoker=NativeInvoker(function,48)
    try:
        with (destination/"PROGRESS.private.jsonl").open("xb") as journal:
            qualification=run_qualification(helper,fixtures,invoker,destination,journal)
            parents=run_measurements(records,helper,fixtures,invoker,destination,journal)
            if invoker.count!=48 or len(invoker.records)!=48:
                raise ValueError("new invocation tally differs")
            if os.pread(descriptor,len(native_raw)+1,0)!=native_raw:
                raise ValueError("held native image changed across cost profile")
            event(journal,{"state":"ALL_48_NEW_NATIVE_CALLS_COMPLETE","confirmed_native_calls":48})
        return {"status":"UNIT_TRIGRAM_124_QUALIFIED_AND_PAIRED_COST_COMPLETE",
            "qualification":qualification,"parents":parents,"native_invocations":48,
            "synthetic_native_invocations":18,"warmup_native_invocations":6,"measured_native_invocations":24,
            "direct_bigint_Gram_evaluations":32,"native_artifact_sha256":digest(native_raw),
            "native_artifact_bytes":len(native_raw),"new_HIA_compile_calls":0,
            "new_model_loads":0,"new_model_forwards":0,"new_training_steps":0,
            "binary_inventory":inventory,"output_schema":"pft.host-wide-unit-Gram-den248.v1",
            "unit_weights_only":True,"denominator_exponent":248,
            "old_48_plus_4_qualification_repeated":False,
            "physical_prior_complete":False,"Typed_source_admission_replaced":False,
            "sample_size":4,"warmups_reported_separately":True,
            "timing_scope":"In-process bounded same-source paths; outer process records initialization, source checks and raw artifact writes; later packaging measured separately.",
            "native_path_includes":["validate","signed split","three encodings","three live guarded FFI calls","three canonical decodes","wide composition","bounds"],
            "common_serialization_reported_separately_and_in_total":True,
            "timers_exclude":["primary source I/O and hash bookends","cached ELF load","durable audit journal and final artifact writes"],
            "compile_cost":"Cached original SO reused; original build recursive CPU0.642603s / observer wall0.695933810s kept separate, no new compilation."}
    finally:
        try:invoker.save(destination)
        finally:os.close(descriptor)

def artifact_budget_before_result(destination,result,limit):
    files=[]
    for path in sorted(destination.iterdir()):
        state=path.lstat()
        if not stat.S_ISREG(state.st_mode) or state.st_size>(4<<20):
            raise ValueError("artifact is not a bounded regular file")
        files.append({"path":path.name,"bytes":state.st_size})
    # The yet unwritten result is counted at its exact current JSON size.
    # Reserve 1 MiB for budget metadata, final stdout, terminal and observer.
    result_bytes=len((json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    total=sum(item["bytes"] for item in files)+result_bytes
    if result_bytes>(4<<20) or total+(1<<20)>limit:
        raise ValueError("aggregate artifact budget with final-metadata reserve exceeded")
    return {"existing_bytes":sum(item["bytes"] for item in files),
            "result_bytes_before_budget_metadata":result_bytes,
            "reserved_final_metadata_bytes":1<<20,"limit_bytes":limit,
            "enforcement":"post-write prefix plus conservative final metadata reservation",
            "file_count_before_result":len(files)}

def child(phase,expected_parent):
    started=time.monotonic();protocol_raw=read(CANDIDATE/"protocol.private.json")
    protocol=json.loads(protocol_raw);process=constrain(protocol["phases"][phase],expected_parent)
    destination=RUN/phase;durable_json(destination/"process.private.json",process)
    try:
        old,previous=validate(protocol)
        result=science(protocol,destination,old,previous)
        validate(protocol)
        if read(CANDIDATE/"protocol.private.json")!=protocol_raw:
            raise ValueError("new protocol changed during run")
        usage=resource.getrusage(resource.RUSAGE_SELF)
        result.update({"schema":"pft.hia-unit-trigram-cost-observation.v1","phase":phase,
            "protocol_sha256":digest(protocol_raw),"process":process,
            "cpu_seconds":usage.ru_utime+usage.ru_stime,"wall_seconds":time.monotonic()-started,
            "peak_rss_bytes":usage.ru_maxrss*1024,"execution_admission":protocol["execution_admission"],
            "old_unknown_requests_modified":False})
        result["artifact_budget"]=artifact_budget_before_result(destination,result,protocol["artifact_total_limit_bytes"])
        durable_json(destination/"result.private.json",result)
        print(json.dumps({key:result[key] for key in ("status","native_invocations","cpu_seconds","wall_seconds")}))
    except BaseException as error:
        usage=resource.getrusage(resource.RUSAGE_SELF)
        failure={"schema":"pft.hia-unit-trigram-cost-failure.v1","phase":phase,"status":"FAILED",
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
    terminal = {"schema": "pft.hia-unit-trigram-cost-terminal.v1", "phase": phase,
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
    parser.add_argument("--phase",choices=("run",),required=True)
    parser.add_argument("--child",action="store_true")
    parser.add_argument("--expected-parent-pid",type=int)
    arguments=parser.parse_args()
    if arguments.child:
        child(arguments.phase,arguments.expected_parent_pid)
    else:
        raise SystemExit(supervise(arguments.phase))
