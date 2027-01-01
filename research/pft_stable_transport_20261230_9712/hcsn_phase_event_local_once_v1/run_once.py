"""One local Phase4 probe; unchanged science; no dependency install or retry."""
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath

FREEZE = (2564,"cb021c58a9aecec0650fc7423fc183dde207cb1e152674bd8a8ddbb33933cc20")
VERSIONS = {"numpy":"2.2.4","scipy":"1.15.3"}
PYTHON = (3,13,5)
LOG_CAPS = {"child.stdout":1048576,"child.stderr":65536}
R = {"schema":"pft.phase-event.local-terminal.v1","status":"entered","errors":[],
     "child_start_attempts":0,"child_handle_observed":False,
     "terminal_confirmed":False,"terminal_unknown":False,"whole_child":None,
     "source_before":{},"source_after":{},"automatic_retry":False,
     "cleanup":{"signal_attempted":False,"signal_returned":False,"reaped":False},
     "outer_byte_reads":0,"outer_read_calls":0,
     "parent_science_imports":0,"network_calls":0,"dependency_installs":0,
     "complete_outer_process_cost":None}
START = time.monotonic()
CPU = time.process_time()

def require(ok, code):
    if not ok:
        raise ValueError(code)

def error(stage, exc):
    code = str(exc)
    if not code or len(code) > 96 or not all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789" for c in code):
        code = "DETAIL_REDACTED"
    R["errors"].append({"stage":stage,"type":type(exc).__name__,"code":code})

def parse(raw):
    def pairs(items):
        out = {}
        for k,v in items:
            require(k not in out, "DUPLICATE_KEY")
            out[k] = v
        return out
    def bad(value):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def raw_file(path, cap):
    R["outer_read_calls"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "FILE_TYPE_OR_CAP")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(cap+1)
            R["outer_byte_reads"] += len(raw)
        after = os.fstat(fd)
        fields = ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
        require(len(raw) == before.st_size and all(getattr(before,k)==getattr(after,k) for k in fields),
                "FILE_CHANGED")
        return raw
    finally:
        os.close(fd)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def pinned(path, expected, cap):
    raw = raw_file(path, cap)
    require((len(raw),hashlib.sha256(raw).hexdigest()) == tuple(expected), "PIN_MISMATCH")
    return raw

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode()

def create(path, raw, cap):
    require(len(raw) <= cap, "WRITE_CAP")
    fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW, 0o600)
    try:
        pos = 0
        while pos < len(raw):
            count = os.write(fd,raw[pos:])
            require(count > 0, "ZERO_WRITE")
            pos += count
    finally:
        os.close(fd)
    return identity(raw)

def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU,(90,95))
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(0,0))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})

def wait_observation(proc, began):
    pid, status, usage = os.wait4(proc.pid,os.WNOHANG)
    if not pid:
        return False
    proc.returncode = os.waitstatus_to_exitcode(status)
    R["terminal_confirmed"] = True
    R["whole_child"] = {"pid":pid,"raw_wait_status":status,"returncode":proc.returncode,
        "user_seconds":usage.ru_utime,"system_seconds":usage.ru_stime,
        "maxrss_kib":usage.ru_maxrss,"elapsed_parent_observation_seconds":time.monotonic()-began,
        "scope":"whole direct scientific process; includes its startup, final serialization and exit"}
    return True

def supervise(command, output):
    proc = None
    began = time.monotonic()
    selector = selectors.DefaultSelector()
    logs = {}
    R["logs"] = {}
    try:
        for name in ("child.stdout","child.stderr"):
            logs[name] = open(output/name,"xb",buffering=0)
            R["logs"][name] = {"bytes_received":0,"bytes_saved":0,"eof":False}
        child_env = {"LANG":"C.UTF-8","LC_ALL":"C.UTF-8","OMP_NUM_THREADS":"1",
                     "OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1",
                     "NUMEXPR_NUM_THREADS":"1","VECLIB_MAXIMUM_THREADS":"1"}
        if "RUNNER_TRACKING_ID" in os.environ:
            child_env["RUNNER_TRACKING_ID"] = os.environ["RUNNER_TRACKING_ID"]
        R["child_start_attempts"] = 1
        proc = subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,start_new_session=True,preexec_fn=child_limits,
            env=child_env,
            cwd=output)
        R["child_handle_observed"] = True
        R["child_pid"] = proc.pid
        for stream,name in ((proc.stdout,"child.stdout"),(proc.stderr,"child.stderr")):
            os.set_blocking(stream.fileno(),False)
            selector.register(stream,selectors.EVENT_READ,name)
        while selector.get_map() or not R["terminal_confirmed"]:
            require(time.monotonic()-began <= 130, "OUTER_CHILD_WALL_DEADLINE")
            if not R["terminal_confirmed"]:
                wait_observation(proc,began)
            for key,unused in selector.select(0.05):
                try:
                    raw = os.read(key.fileobj.fileno(),65536)
                except BlockingIOError:
                    continue
                entry = R["logs"][key.data]
                if not raw:
                    entry["eof"] = True
                    selector.unregister(key.fileobj)
                    key.fileobj.close()
                    continue
                entry["bytes_received"] += len(raw)
                keep = raw[:max(0,LOG_CAPS[key.data]-entry["bytes_saved"])]
                pos = 0
                while pos < len(keep):
                    count = logs[key.data].write(keep[pos:])
                    require(type(count) is int and count > 0, "LOG_ZERO_WRITE")
                    pos += count
                    entry["bytes_saved"] += count
                require(entry["bytes_received"] <= LOG_CAPS[key.data], "CHILD_LOG_CAP")
        require(proc.returncode == 0, "CHILD_NONZERO")
    finally:
        if proc is not None and not R["terminal_confirmed"]:
            R["cleanup"]["signal_attempted"] = True
            try:
                os.killpg(proc.pid,signal.SIGKILL)
                R["cleanup"]["signal_returned"] = True
            except ProcessLookupError:
                R["cleanup"]["already_absent_before_reap"] = True
            except BaseException as exc:
                error("cleanup_signal",exc)
            deadline = time.monotonic()+10
            while not R["terminal_confirmed"] and time.monotonic() < deadline:
                try:
                    wait_observation(proc,began)
                except BaseException as exc:
                    error("cleanup_wait4",exc)
                    break
                if not R["terminal_confirmed"]:
                    time.sleep(0.02)
            R["cleanup"]["reaped"] = R["terminal_confirmed"]
        for key in tuple(selector.get_map().values()):
            try:
                selector.unregister(key.fileobj)
                key.fileobj.close()
            except BaseException as exc:
                error("pipe_cleanup",exc)
        try:
            selector.close()
        except BaseException as exc:
            error("selector_close",exc)
        for name,stream in logs.items():
            try:
                stream.close()
            except BaseException as exc:
                error("log_close",exc)
        if R["child_start_attempts"] and not R["child_handle_observed"]:
            R["launch_outcome_unconfirmed"] = True
        if R["child_start_attempts"] and not R["terminal_confirmed"]:
            R["terminal_unknown"] = True

def source_specs(source):
    frozen = parse(pinned(source/"SOURCE_FREEZE_V1.json",FREEZE,65536))
    require(frozen["schema"] == "hepta.hcsn.phase-event-bridge.source-freeze.v1"
            and frozen["prepared_execution_count"] == 0 and len(frozen["files"]) == 13,
            "SOURCE_FREEZE")
    specs = {"SOURCE_FREEZE_V1.json":FREEZE}
    for row in frozen["files"]:
        name = row["path"]
        rel = PurePosixPath(name)
        require(type(name) is str and not rel.is_absolute() and
                "\\" not in name and ".." not in rel.parts and str(rel) == name and
                name not in specs, "SOURCE_PATH")
        specs[name] = (row["bytes"],row["sha256"])
    actual = set()
    for path in source.rglob("*"):
        require(not path.is_symlink(), "SOURCE_SYMLINK")
        if path.is_file():
            actual.add(path.relative_to(source).as_posix())
        else:
            require(path.is_dir(), "SOURCE_NONREGULAR")
    require(actual == set(specs), "EXACT_SOURCE_ROSTER")
    return specs


def verify_sources(source,specs):
    return {name:identity(pinned(source/name,pin,65536)) for name,pin in specs.items()}


def runtime_binding():
    require(sys.platform == "linux" and sys.version_info[:3] == PYTHON and
            sys.implementation.name == "cpython" and sys.flags.isolated == 1 and
            sys.dont_write_bytecode and sys.flags.no_site == 0, "LOCAL_RUNTIME")
    executable = Path(sys.executable).resolve(strict=True)
    require(executable == Path("/usr/bin/python3").resolve(strict=True), "PYTHON_EXECUTABLE")
    rows = {"interpreter":{"path":str(executable),**identity(raw_file(executable,33554432))}}
    for name,expected in VERSIONS.items():
        dist = importlib.metadata.distribution(name)
        require(dist.version == expected, "DISTRIBUTION_VERSION")
        package = Path(dist.locate_file(name+"/__init__.py")).resolve(strict=True)
        spec = importlib.util.find_spec(name)
        require(spec is not None and spec.origin is not None and
                Path(spec.origin).resolve(strict=True) == package, "PACKAGE_ORIGIN")
        files = {"package_init":package}
        metadata_root = Path(dist._path).resolve(strict=True)
        candidates = [metadata_root/n for n in ("METADATA","PKG-INFO")
                      if (metadata_root/n).is_file()]
        require(len(candidates) == 1, "DISTRIBUTION_METADATA_ROSTER")
        files[candidates[0].name] = candidates[0].resolve(strict=True)
        record = metadata_root/"RECORD"
        record_present = record.is_file()
        if record_present:
            files["RECORD"] = record.resolve(strict=True)
        rows[name] = {"version":expected,"record_present":record_present,"files":{
            label:{"path":str(path),**identity(raw_file(path,4194304))}
            for label,path in files.items()}}
    return {"python":sys.version,"executable":sys.executable,"prefix":sys.prefix,
            "platform":sys.platform,"uname":list(os.uname()),"identities":rows,
            "scope":"Interpreter binary, package init and installed METADATA or PKG-INFO; RECORD only if installed. Not all installed or BLAS files; parent does not import NumPy/SciPy."}


def verify_result(output,expected):
    result = parse(raw_file(output/"child.stdout",1048576))
    require(result["schema"] == "hepta.hcsn.phase-event-bridge.result.v1" and
            result["status"] == "numerically_passed" and
            result["scientific_acceptance"] is True and not result["errors"],
            "SCIENCE_RESULT_STATUS")
    require(result["source_before"] == result["source_after"] == expected and
            result["source_unchanged"] is True, "CHILD_SOURCE_PINS")
    require(result["io"]["runtime_versions"] == VERSIONS, "CHILD_DEPENDENCY_VERSIONS")
    require(result["runtime"]["python"] == sys.version and
            Path(result["runtime"]["executable"]).resolve() == Path(sys.executable).resolve()
            and len(result["runtime"]["affinity"]) == 1, "CHILD_RUNTIME")
    counts = result["ledger"]
    for name,value in {
        "hybrid_attempted":7,"hybrid_returned":7,
        "integrations_attempted":16,"integrations_returned":16,"integrations_validated":16,
        "exact_api_attempted":5,"exact_api_returned":5}.items():
        require(type(counts.get(name)) is int and counts[name] == value, "FIXED_CALL_COUNTS")
    require(len(counts["runs"]) == 7 and len(counts["integrations"]) == 16 and
            len(counts["exact_calls"]) == 5, "RESULT_ROW_COUNTS")
    require(type(counts.get("flow_attempted")) is int and
            0 < counts["flow_attempted"] <= 6000 and
            counts["flow_attempted"] == counts["flow_returned"] == counts["flow_validated"],
            "FLOW_COUNTS")
    checks = result["checks"]
    require(checks["all_passed"] is True and checks["all_16_forward_reverse"] is True
            and checks["clock_omission_detected"] is True and checks["fixed_counts"] is True
            and len(checks["finite_differences"]) == 3
            and all(x["passed"] is True for x in checks["finite_differences"]),
            "REPORTED_NUMERICAL_GATES")
    R["scientific_status"] = result["status"]
    R["scientific_counts"] = {name:counts[name] for name in (
        "hybrid_returned","integrations_validated","exact_api_returned","flow_validated")}
    R["acceptance_scope"] = "One-run source/runtime/terminal and declared numerical-gate acceptance; no extra ODE or gradient recomputation."

def main():
    source = output = None
    specs = {}
    own_pin = None
    try:
        require(len(sys.argv) == 4 and len(sys.argv[3]) == 64 and
                all(c in "0123456789abcdef" for c in sys.argv[3]), "ARGUMENTS")
        os.umask(0o077)
        resource.setrlimit(resource.RLIMIT_AS,(805306368,805306368))
        resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        source_arg,output_arg = Path(sys.argv[1]),Path(sys.argv[2])
        require(source_arg.is_absolute() and output_arg.is_absolute(), "ABSOLUTE_PATHS")
        source = source_arg.resolve(strict=True)
        require(source.is_dir(), "SOURCE_DIRECTORY")
        candidate_output = output_arg.parent.resolve(strict=True)/output_arg.name
        require(not candidate_output.is_relative_to(source) and
                not source.is_relative_to(candidate_output), "OUTPUT_OUTSIDE_SOURCE")
        candidate_output.mkdir(mode=0o700)
        output = candidate_output
        specs = source_specs(source)
        R["source_before"] = verify_sources(source,specs)
        own_path = Path(__file__).resolve(strict=True)
        own_raw = raw_file(own_path,32768)
        require(hashlib.sha256(own_raw).hexdigest() == sys.argv[3], "OUTER_SOURCE_PIN")
        own_pin = (len(own_raw),sys.argv[3])
        R["outer_source"] = identity(own_raw)
        R["runtime_before"] = runtime_binding()
        command = [sys.executable,"-I","-B",str(source/"run_fixed_probe.py"),
                   "--freeze-sha",FREEZE[1]]
        intent = {"schema":"pft.phase-event.local-intent.v1",
            "source_root":str(source),"source":R["source_before"],"outer":R["outer_source"],
            "runtime":R["runtime_before"],"child_argv":command,"maximum_science_starts":1,
            "child_cpu_seconds":[90,95],"child_address_space_bytes":536870912,
            "child_fsize_bytes":0,"stdout_transport":"PIPE",
            "internal_alarm_seconds":120,"outer_observation_seconds":130,
            "cleanup_wait_seconds":10,"stdout_cap":1048576,"stderr_cap":65536,
            "planned_calls":{"hybrid":7,"integrations":16,"exact_apis":5},
            "retry":False,"network":False,"installation":False}
        R["intent"] = create(output/"INTENT.json",encode(intent),32768)
        supervise(command,output)
        expected = {name:ident for name,ident in R["source_before"].items()
                    if name != "SOURCE_FREEZE_V1.json"}
        verify_result(output,expected)
        R["status"] = "accepted_scientific_terminal"
    except BaseException as exc:
        error("run",exc)
        R["status"] = "failed"
    finally:
        if source is not None:
            for name,pin in specs.items():
                try:
                    R["source_after"][name] = identity(pinned(source/name,pin,65536))
                except BaseException as exc:
                    error("post_source_"+name,exc)
            if specs and R["source_after"] != R["source_before"]:
                error("source_after",ValueError("SOURCE_CHANGED"))
        if own_pin is not None:
            try:
                R["outer_source_after"] = identity(pinned(Path(__file__).resolve(),own_pin,32768))
            except BaseException as exc:
                error("outer_source_after",exc)
        if "runtime_before" in R:
            try:
                R["runtime_after"] = runtime_binding()
                require(R["runtime_after"] == R["runtime_before"], "RUNTIME_CHANGED")
            except BaseException as exc:
                error("runtime_after",exc)
        if output is not None:
            R["artifacts_before_terminal"] = {}
            for name,cap in {"INTENT.json":32768,**LOG_CAPS}.items():
                try:
                    path = output/name
                    R["artifacts_before_terminal"][name] = (
                        identity(raw_file(path,cap)) if path.exists() else {"missing":True})
                except BaseException as exc:
                    error("artifact_"+name,exc)
        try:
            R["outer_cost_cutoff"] = {
                "wall_seconds":time.monotonic()-START,
                "cpu_seconds":time.process_time()-CPU,
                "maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "excludes":"following terminal serialization/file write/stdout/process exit; no claim of complete outer lifetime"}
        except BaseException as exc:
            error("outer_cost",exc)
        if R["errors"] or not R["terminal_confirmed"]:
            R["status"] = "failed"
        if R["child_start_attempts"] and not R["terminal_confirmed"]:
            R["terminal_unknown"] = True
        if not R["child_start_attempts"]:
            R["scientific_start_not_attempted"] = True
    try:
        terminal = encode(R)
        require(len(terminal) <= 65536, "TERMINAL_CAP")
        if output is not None:
            create(output/"TERMINAL.json",terminal,65536)
        sys.stdout.buffer.write(terminal)
        sys.stdout.buffer.flush()
    except BaseException as exc:
        error("final_persistence_or_stdout",exc)
        R["status"] = "failed"
        try:
            sys.stderr.write(json.dumps({"status":"terminal_persistence_failed",
                                        "error":type(exc).__name__})+"\n")
            sys.stderr.flush()
        except BaseException:
            pass
    return 0 if R["status"] == "accepted_scientific_terminal" and not R["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
