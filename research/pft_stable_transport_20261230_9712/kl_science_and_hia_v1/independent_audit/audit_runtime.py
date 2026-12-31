"""Fixed local audit resource contract, source inventory, and process restrictions."""
import encodings.cp437
import math
import os
from pathlib import Path
import resource
import stat
import sys
import time
from audit_common import CORE_PINS, identity, parse, read_bound, require, sha

PROFILE = {"cpus":1,"address_space_bytes":512*1024**2,"cpu_soft_seconds":60,"cpu_hard_seconds":65,
           "wall_seconds":90,"cleanup_seconds":5,"file_bytes":2*1024**2,"open_files":64,"nice_minimum":15}


def apply_limits():
    available = sorted(os.sched_getaffinity(0))
    if not available:
        raise RuntimeError("empty_cpu_affinity")
    os.sched_setaffinity(0,{available[0]})
    if os.getpriority(os.PRIO_PROCESS,0) < PROFILE["nice_minimum"]:
        os.setpriority(os.PRIO_PROCESS,0,PROFILE["nice_minimum"])
    for which,pair in ((resource.RLIMIT_CPU,(60,65)),(resource.RLIMIT_AS,(512*1024**2,)*2),
                       (resource.RLIMIT_FSIZE,(2*1024**2,)*2),(resource.RLIMIT_NOFILE,(64,64)),
                       (resource.RLIMIT_CORE,(0,0))):
        resource.setrlimit(which,pair)


def observed_limits():
    limits = {name:list(resource.getrlimit(key)) for name,key in
              (("CPU",resource.RLIMIT_CPU),("AS",resource.RLIMIT_AS),("FSIZE",resource.RLIMIT_FSIZE),
               ("NOFILE",resource.RLIMIT_NOFILE),("CORE",resource.RLIMIT_CORE))}
    expected = {"CPU":[60,65],"AS":[512*1024**2]*2,"FSIZE":[2*1024**2]*2,"NOFILE":[64,64],"CORE":[0,0]}
    affinity = sorted(os.sched_getaffinity(0))
    nice = os.getpriority(os.PRIO_PROCESS,0)
    require(limits == expected and len(affinity) == 1 and nice >= 15,"actual_independent_audit_resource_profile")
    return {"rlimits":limits,"affinity":affinity,"nice":nice,"profile":PROFILE}


def read_small(path, cap, trace=None):
    if trace is not None:
        trace["bounded_metadata_reads_attempted"] = trace.get("bounded_metadata_reads_attempted",0)+1
    p = Path(path)
    before = p.lstat()
    require(stat.S_ISREG(before.st_mode) and not p.is_symlink(),"small_metadata_regular_file")
    with p.open("rb") as stream:
        raw = stream.read(cap+1)
    if trace is not None:
        trace["bounded_metadata_reads_returned"] = trace.get("bounded_metadata_reads_returned",0)+1
        trace["bounded_metadata_bytes_returned"] = trace.get("bounded_metadata_bytes_returned",0)+len(raw)
    require(len(raw) <= cap,"small_metadata_read_cap")
    if trace is not None:
        trace["bounded_metadata_reads_validated"] = trace.get("bounded_metadata_reads_validated",0)+1
    return raw


def source_freeze(base, path, wanted_sha, trace):
    require(sha(wanted_sha),"source_freeze_sha_format")
    raw = read_small(path,65536,trace)
    trace["source_freeze_read_calls"] = trace.get("source_freeze_read_calls",0)+1
    trace["source_freeze_returned_bytes"] = trace.get("source_freeze_returned_bytes",0)+len(raw)
    require(identity(raw)["sha256"] == wanted_sha,"audit_source_freeze_pin")
    value = parse(raw)
    require(type(value) is dict and set(value) == {"schema","files"}
            and value["schema"] == "pft.kl-independent-array-audit-source.v1"
            and type(value["files"]) is dict and 1 <= len(value["files"]) <= 32,"audit_source_freeze_schema")
    for name in value["files"]:
        require(type(name) is str and name and "/" not in name and "\\" not in name
                and name not in (".","..",Path(path).name),"audit_source_flat_roster")
    require(all(value["files"].get(k) == p for k,p in CORE_PINS.items()),"qualified_core_bytes_pinned")
    required = {"audit_common.py","audit_wire.py","audit_contract.py","audit_evidence.py","audit_sparse.py",
                "audit_arrays.py","audit_runtime.py","audit_kl_new.py","operator_kl_audit.py","test_new_audit.py"}|set(CORE_PINS)
    require(required.issubset(value["files"])
            and {p.name for p in Path(base).glob("*.py")} == {n for n in value["files"] if n.endswith(".py")},
            "audit_complete_executable_roster")
    require(sum(p["bytes"] for p in value["files"].values()) <= 524288,"audit_source_total_budget")
    return raw,value


def source_inventory(base, freeze, trace):
    result,errors = {},[]
    for name,p in freeze["files"].items():
        try:
            result[name] = identity(read_bound(Path(base)/name,p,trace,65536))
        except BaseException as error:
            errors.append({"path":name,"type":type(error).__name__,"message":str(error)[:512]})
    return result,errors


def install_readonly_guard(reads, output, qualification=False):
    """Trusted same-process Python guard; not a hostile interpreter sandbox."""
    allowed = {str(Path(p).resolve()) for p in reads}
    output = Path(output).resolve()
    require(type(qualification) is bool,"guard_mode")
    write_names = ("CONTROLS.json",) if qualification else ("AUDIT_PRIVATE.json","AUDIT_PUBLIC.json")
    def audit(event,args):
        if event in ("subprocess.Popen","os.system","os.posix_spawn","os.posix_spawnp","os.fork","os.forkpty") \
                or event.startswith("socket."):
            raise RuntimeError("independent_audit_network_or_process_forbidden")
        if event == "open" and not isinstance(args[0],int):
            path = Path(os.fsdecode(args[0])).resolve()
            mode,flags = args[1],args[2]
            writing = (isinstance(mode,str) and any(c in mode for c in "wax+")) or \
                      (isinstance(flags,int) and bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)))
            if writing:
                require(path.parent == output and path.name in write_names,
                        "independent_audit_write_roster")
            else:
                require(str(path) in allowed,"independent_audit_read_roster")
    sys.addaudithook(audit)


def safe_clock(function, record, point):
    try:
        value = function()
        require(type(value) is float and math.isfinite(value) and value >= 0,"invalid_clock")
        return value
    except Exception as error:
        record.setdefault("timing_errors",[]).append({"point":point,"type":type(error).__name__})
        return None


def self_cost(started, cpu, result):
    end = safe_clock(time.monotonic,result,"wall_end")
    ended_cpu = safe_clock(time.process_time,result,"cpu_end")
    def elapsed(a,b,key):
        value = None if a is None or b is None else b-a
        if value is not None and (not math.isfinite(value) or value < 0):
            result.setdefault("timing_errors",[]).append({"point":key,"type":"InvalidInterval"})
            return None
        return value
    values = {"wall_seconds_from_entry":elapsed(started,end,"wall_interval"),
              "cpu_seconds_from_entry":elapsed(cpu,ended_cpu,"cpu_interval"),
              "process_user_seconds":None,"process_system_seconds":None,"peak_rss_kib":None,
              "scope":"through audit result preparation; complete owned child lifetime is outer wait4, not additive"}
    try:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        values.update(process_user_seconds=usage.ru_utime,process_system_seconds=usage.ru_stime,peak_rss_kib=usage.ru_maxrss)
    except Exception as error:
        result.setdefault("timing_errors",[]).append({"point":"rusage","type":type(error).__name__})
    return values
