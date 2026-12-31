"""Owned-process wrapper for the frozen R9 refined signed-time qualifier."""
import time
START = time.monotonic()
import os
import signal
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.setitimer(signal.ITIMER_REAL, max(0.001, 240.0 - (time.monotonic() - START)))
import resource
MIB = 1024 ** 2
resource.setrlimit(resource.RLIMIT_AS, (256*MIB, 640*MIB))
resource.setrlimit(resource.RLIMIT_CPU, (240, 240))
resource.setrlimit(resource.RLIMIT_FSIZE, (64*MIB, 64*MIB))
CPU = min(os.sched_getaffinity(0))
os.sched_setaffinity(0, {CPU})
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
ROOTS = {
    "local": Path("/workspace/scratch/3c210f35677b"),
    "rog": Path("/home/qian-qi/work/hcsn-audit-3c210f35677b"),
    "colab": Path("/content/hcsn-audit-3c210f35677b"),
    "kaggle": Path("/kaggle/working/hcsn-audit-3c210f35677b"),
}
SCIENTIFIC_COMMIT = "eb8256f6572f4146be4eb4d08a055a7d8a5c2fbe"
EXPECTED_SOURCE_NAMES = {"refined_qualify.py", "model.py", "legacy_signed.py", "arithmetic.py", "THEORY_ZH.md", "PROTOCOL_ZH.md"}
LOST_ORIGINAL_ID = "32d50de2-c99b-478d-9025-05d1c25299fa"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def atomic_json(path, data):
    raw = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    require(len(raw) <= 2*MIB, "Wrapper JSON size limit")
    temp = path.with_name(path.name + ".tmp." + uuid.uuid4().hex)
    with temp.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def digest(path, cap):
    require(path.is_file() and not path.is_symlink(), "Regular non-symlink file: "+str(path))
    before = path.stat()
    require(0 <= before.st_size <= cap, "Input size cap: "+str(path))
    h = hashlib.sha256()
    total = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            total += len(chunk)
            require(total <= cap, "Growing input exceeds cap")
            h.update(chunk)
    after = path.stat()
    require((before.st_ino,before.st_size,before.st_mtime_ns) ==
            (after.st_ino,after.st_size,after.st_mtime_ns) and total == after.st_size,
            "File changed while hashing")
    return {"bytes": total, "sha256": h.hexdigest()}

def mount_for(path):
    matches = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        left, right = line.split(" - ", 1)
        raw = left.split()[4]
        for code, value in (("\\040"," "),("\\011","\t"),("\\012","\n"),("\\134","\\")):
            raw = raw.replace(code, value)
        mount = Path(raw)
        if path == mount or mount in path.parents:
            matches.append((len(mount.parts), str(mount), right.split()[0]))
    require(matches, "Persistent mount must be observable")
    depth = max(x[0] for x in matches)
    best = {x[1:] for x in matches if x[0] == depth}
    require(len(best) == 1, "Ambiguous mount identity")
    name, kind = next(iter(best))
    require(kind in {"ext4","ext3","xfs","btrfs","overlay","fuseblk","zfs","fuse.sshfs"},
            "Unqualified or volatile filesystem: "+kind)
    return {"mount": name, "type": kind,
            "cross_session_cloud_persistence_claimed": False}

def proc_identity(pid):
    raw = Path("/proc/%d/stat" % pid).read_text()
    end = raw.rfind(")")
    fields = raw[end+2:].split()
    return {"pid": pid, "ppid": int(fields[1]),
            "pgid": int(fields[2]), "start_ticks": int(fields[19])}

def child_setup(parent_pid, cpu, handshake_fd):
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        os._exit(124)
    actual = ctypes.c_int()
    if libc.prctl(2, ctypes.byref(actual), 0, 0, 0) != 0 or actual.value != signal.SIGKILL:
        os._exit(124)
    if os.getppid() != parent_pid:
        os._exit(125)
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (384*MIB, 384*MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (185, 190))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32*MIB, 32*MIB))
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.setitimer(signal.ITIMER_REAL, 200.0)
    handshake = (json.dumps({"pid":os.getpid(),"ppid":os.getppid(),"pgid":os.getpgrp(),
        "pdeathsig":actual.value,"affinity":sorted(os.sched_getaffinity(0)),
        "as":list(resource.getrlimit(resource.RLIMIT_AS)),
        "cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
        "fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE))})+"\n").encode()
    if len(handshake)>4096 or os.write(handshake_fd,handshake)!=len(handshake):
        os._exit(124)
    os.close(handshake_fd)

def term_requested(signum, frame):
    raise RuntimeError("Wrapper received owned termination signal %d" % signum)

signal.signal(signal.SIGTERM, term_requested)

def reap_owned(proc, identity, report):
    if proc is None:
        return
    if proc.poll() is None:
        require(identity is not None, "No confirmed worker identity; cleanup UNKNOWN")
        for sig, seconds in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 3.0)):
            if proc.poll() is not None:
                break
            now = proc_identity(proc.pid)
            require(now["start_ticks"] == identity["start_ticks"] and
                    now["pgid"] == proc.pid and now["ppid"] == os.getpid(),
                    "Worker identity changed; refusing unrelated signal")
            os.killpg(proc.pid, sig)
            try:
                proc.wait(timeout=seconds)
            except subprocess.TimeoutExpired:
                pass
    require(proc.poll() is not None, "Owned worker did not terminate")
    proc.wait()
    report["owned_worker_reaped"] = True
    report["worker_returncode"] = proc.returncode

def validate_sources(manifest):
    require(manifest["scientific_source_commit"] == SCIENTIFIC_COMMIT, "Frozen scientific commit")
    own = digest(Path(__file__).resolve(), MIB)
    require(own == manifest["wrapper"], "Wrapper bytes do not match frozen runner manifest")
    sci_path = SOURCE/"SOURCE_MANIFEST.json"
    sci = digest(sci_path, 32768)
    require(sci["sha256"] == manifest["scientific_manifest_sha256"], "Frozen science manifest hash")
    obj = json.loads(sci_path.read_text())
    require(len(obj["files"]) == 6 and {x["path"] for x in obj["files"]} == EXPECTED_SOURCE_NAMES,
            "Exact frozen scientific file set")
    rows = {}
    for row in obj["files"]:
        observed = digest(SOURCE/row["path"], MIB)
        require(observed == {"bytes":row["bytes"],"sha256":row["sha256"]},
                "Frozen scientific file mismatch: "+row["path"])
        rows[row["path"]] = observed
    return {"wrapper": own, "science_manifest": sci, "scientific_files": rows}

def archive_run(root, source_rows, input_path, input_pin, prior_path, prior_pin, report):
    members = [("input/R7R2_RESULTS.json", input_path),
               ("input/R8_RESULTS.json", prior_path),
               ("runner/run_isolated.py", Path(__file__).resolve()),
               ("runner/RUNNER_MANIFEST.json", HERE/"RUNNER_MANIFEST.json"),
               ("source/SOURCE_MANIFEST.json", SOURCE/"SOURCE_MANIFEST.json")]
    members += [("source/"+name, SOURCE/name) for name in sorted(source_rows)]
    for name in ("WRAPPER_STARTED.json","WRAPPER_BEFORE_LAUNCH.json","WRAPPER_WORKER_CREATED.json",
                 "WRAPPER_PRE_ARCHIVE.json","STDOUT.log","STDERR.log"):
        path = root/name
        if path.is_file():
            members.append(("run/"+name, path))
    scientific = root/"science"
    if scientific.exists():
        found = list(scientific.iterdir())
        require(len(found) <= 8, "Unexpected scientific output count")
        for path in sorted(found):
            require(path.is_file() and not path.is_symlink(), "Only owned regular science outputs")
            members.append(("run/science/"+path.name, path))
    rows = []
    total = 0
    archive = root/"R9_SIGNED_REFINED_V1.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, path in members:
            before = digest(path, 32*MIB)
            total += before["bytes"]
            require(total <= 128*MIB, "Archive raw member limit")
            z.write(path, name)
            require(digest(path, 32*MIB) == before, "Archive member changed")
            rows.append({"name":name, **before})
    require(digest(input_path, 16*MIB) == input_pin, "Pinned input changed during archival")
    require(digest(prior_path, 2*MIB) == prior_pin, "Pinned R8 input changed during archival")
    report["archive_members"] = rows
    report["archive"] = {"name":archive.name, **digest(archive,64*MIB)}
    report["archive_complete"] = True

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=sorted(ROOTS), required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--prior-signed-input", required=True)
    parser.add_argument("--runner-manifest-sha256", required=True)
    parser.add_argument("--runner-commit", required=True)
    args = parser.parse_args()
    request = "hcsn-ctmc-signed-refined-r9-20261231-v1"
    report = {
        "schema":"hepta.hcsn.signed-refined-wrapper.v1",
        "request_id":request, "execution_id":str(uuid.uuid4()),
        "provider":args.provider, "runner_commit":args.runner_commit,
        "scientific_source_commit":SCIENTIFIC_COMMIT,
        "status":"started", "accepted":False, "science_accepted":None,
        "worker_creation_attempted":False, "worker_creation_returned":False,
        "worker_creation_unknown":False, "owned_worker_reaped":False,
        "archive_complete":False, "postflight_failures":[],
        "runtime_adopted":False, "parameter_fields_written":0,
        "parent_limits":{"affinity":[CPU], "as":list(resource.getrlimit(resource.RLIMIT_AS)),
                         "cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
                         "fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                         "wall_seconds":240,
                         "concurrent_parent_worker_soft_as_bytes":640*MIB,
                         "external_provider_service_excluded":True},
    }
    root = None
    owned_root = False
    proc, identity, source_before = None, None, None
    input_path, pin, manifest = None, None, None
    prior_path, prior_pin = None, None
    files = []
    read_fd = write_fd = None
    report['popen_call_entered'] = False
    try:
        base = ROOTS[args.provider]
        require(base.is_absolute() and base.resolve(strict=True) == base,
                "Canonical existing persistent provider root")
        report["filesystem"] = mount_for(base)
        report["output_free_bytes_before"] = shutil.disk_usage(base).free
        require(report["output_free_bytes_before"] >= 256*MIB, "At least 256MiB free")
        root = base/request
        root.mkdir(exist_ok=False)
        owned_root = True
        report["output_directory"] = str(root)
        atomic_json(root/"WRAPPER_STARTED.json", report)
        require(len(args.runner_commit) == 40 and
                all(c in "0123456789abcdef" for c in args.runner_commit), "Frozen runner commit")
        manifest_path = HERE/"RUNNER_MANIFEST.json"
        m_identity = digest(manifest_path, 32768)
        require(m_identity["sha256"] == args.runner_manifest_sha256, "Pinned runner manifest")
        manifest = json.loads(manifest_path.read_text())
        require(manifest["schema"] == "hepta.hcsn.signed-refined-runner-manifest.v1"
                and manifest["request_id"] == request, "Frozen runner manifest identity")
        source_before = validate_sources(manifest)
        report["source_before"] = source_before
        report["runner_manifest"] = m_identity
        pin = {k:manifest["input"][k] for k in ("bytes","sha256")}
        input_id = manifest["input"]["execution_id"]
        require(str(uuid.UUID(input_id)) == input_id and input_id != LOST_ORIGINAL_ID,
                "Distinct canonical durable input UUID")
        require(0 < pin["bytes"] <= 16*MIB and len(pin["sha256"]) == 64 and
                all(c in "0123456789abcdef" for c in pin["sha256"]), "Bounded frozen input")
        supplied = Path(args.input)
        input_path = supplied.resolve(strict=True)
        require(supplied.is_absolute() and input_path == supplied and
                base in input_path.parents and root not in input_path.parents,
                "Canonical preexisting input under persistent root")
        require(digest(input_path,16*MIB) == pin, "Exact frozen input bytes")
        report["input"] = {"path":str(input_path), "execution_id":input_id, **pin}
        prior_pin = {k:manifest["prior_signed_input"][k] for k in ("bytes","sha256")}
        prior_id = manifest["prior_signed_input"]["execution_id"]
        require(str(uuid.UUID(prior_id)) == prior_id and prior_id not in {input_id,LOST_ORIGINAL_ID},
                "Distinct canonical R8 execution UUID")
        require(0 < prior_pin["bytes"] <= 2*MIB and len(prior_pin["sha256"]) == 64 and
                all(c in "0123456789abcdef" for c in prior_pin["sha256"]), "Bounded R8 input")
        supplied_prior = Path(args.prior_signed_input)
        prior_path = supplied_prior.resolve(strict=True)
        require(supplied_prior.is_absolute() and prior_path == supplied_prior and
                base in prior_path.parents and root not in prior_path.parents and
                prior_path != input_path, "Canonical distinct R8 input under persistent root")
        require(digest(prior_path,2*MIB) == prior_pin, "Exact frozen R8 input bytes")
        report["prior_signed_input"] = {"path":str(prior_path), "execution_id":prior_id, **prior_pin}
        command = [sys.executable,"-B",str(SOURCE/"refined_qualify.py"),
                   "--input",str(input_path),"--input-sha256",pin["sha256"],
                   "--input-execution-id",input_id,"--prior-signed-input",str(prior_path),
                   "--output",str(root/"science")]
        report["command"] = command
        report["preparation_seconds"] = time.monotonic()-START
        report["worker_creation_attempted"] = True
        report["worker_creation_unknown"] = True
        atomic_json(root/"WRAPPER_BEFORE_LAUNCH.json", report)
        env = dict(os.environ)
        env["HCSN_EXECUTION_PROVIDER"] = args.provider
        out, err = (root/"STDOUT.log").open("xb"), (root/"STDERR.log").open("xb")
        files = [out,err]
        parent_pid = os.getpid()
        read_fd,write_fd = os.pipe2(os.O_CLOEXEC)
        launched = time.monotonic()
        report["popen_call_entered"] = True
        proc = subprocess.Popen(command, stdout=out, stderr=err, cwd=str(SOURCE),
                                env=env, stdin=subprocess.DEVNULL, start_new_session=True,
                                pass_fds=(write_fd,),
                                preexec_fn=lambda:child_setup(parent_pid,CPU,write_fd))
        report["worker_creation_returned"] = True
        report["worker_creation_unknown"] = False
        identity = proc_identity(proc.pid)
        require(identity["ppid"] == parent_pid and identity["pgid"] == proc.pid,
                "Owned worker process/session binding")
        report["worker_identity"] = identity
        os.close(write_fd)
        write_fd = None
        handshake_raw = b""
        while not handshake_raw.endswith(b"\n"):
            require(len(handshake_raw)<4096,"Bounded child handshake")
            chunk = os.read(read_fd,4096-len(handshake_raw))
            require(bool(chunk),"Incomplete child resource handshake")
            handshake_raw += chunk
        os.close(read_fd)
        read_fd = None
        handshake = json.loads(handshake_raw)
        expected_handshake = {"pid":proc.pid,"ppid":parent_pid,"pgid":proc.pid,
            "pdeathsig":signal.SIGKILL,"affinity":[CPU],"as":[384*MIB,384*MIB],
            "cpu":[185,190],"fsize":[32*MIB,32*MIB]}
        require(handshake==expected_handshake,"Actual child resources and PDEATHSIG")
        report["worker_handshake"] = handshake
        atomic_json(root/"WRAPPER_WORKER_CREATED.json", report)
        while proc.poll() is None:
            require(time.monotonic()-launched <= 202.0, "Worker wrapper deadline exceeded")
            try:
                proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                pass
        reap_owned(proc, identity, report)
        report["worker_elapsed_seconds"] = time.monotonic()-launched
        for f in files:
            f.close()
        files = []
        result_path = root/"science"/"RESULTS.json"
        report["original_result"] = digest(result_path,32*MIB)
        result = json.loads(result_path.read_text())
        require(result["schema"] == "hepta.hcsn.ctmc-signed-refined-bound.v1", "Scientific result schema")
        require(str(uuid.UUID(result["execution_id"])) == result["execution_id"]
                and result["execution_id"] not in {input_id,prior_id}, "New scientific execution UUID")
        report["science_execution_id"] = result["execution_id"]
        report["science_status"] = result["status"]
        report["science_accepted"] = result["acceptance"]
        report["science_seconds"] = result.get("science_seconds")
        report["science_error"] = result.get("error")
        report["completed_time_cells"] = result.get("completed_time_cells")
        report["completed_channel_centers"] = result.get("completed_channel_centers")
        report["completed_new_frequency_leaves"] = result.get("completed_new_frequency_leaves")
        report["completed_signed_time_integral_outputs"] = result.get("completed_signed_time_integral_outputs")
        report["new_transform_jets"] = result.get("new_transform_jets")
        report["new_transform_jet_attempts"] = result.get("new_transform_jet_attempts")
        report["new_transform_jet_failed"] = result.get("new_transform_jet_failed")
        report["science_budget_summary"] = {k:v for k,v in result.get("budget",{}).items()
                                             if k not in {"events","failures"}}
        report["science_failure_records"] = len(result.get("budget",{}).get("failures",[]))
        report["channel_gates"] = {r["name"]:r.get("channel_gates") for r in result["rows"]}
        require(type(result["acceptance"]) is bool, "Scientific acceptance must be boolean")
        zero_keys = ("new_whole_cell_jet_requests","new_tail_function_calls","new_ode_solves","new_financial_calls",
                     "new_gaussian_reference_calls","new_trajectory_simulations",
                     "new_ctmc_grid_trajectories","parameter_fields_written")
        require(all(result[k] == 0 for k in zero_keys) and result["runtime_adopted"] is False,
                "Frozen scope and no adoption")
        report["scope_counts"] = {k:result[k] for k in zero_keys}
        report["scope_counts"].update(new_transform_jets=result["new_transform_jets"],
            new_transform_jet_attempts=result["new_transform_jet_attempts"],
            new_transform_jet_failed=result.get("new_transform_jet_failed"))
        if result["acceptance"]:
            require(proc.returncode == 0 and result["status"] == "completed", "Accepted terminal")
            require(result["completed_time_cells"] == 384 and
                    result["completed_channel_centers"] == 768 and
                    result["completed_new_frequency_leaves"] == 466 and
                    result["completed_signed_time_integral_outputs"] == 1536 and
                    result["new_transform_jets"] == 466 and
                    result["new_transform_jet_attempts"] == 466 and
                    result["new_transform_jet_failed"] == 0, "All fixed refined work completed")
            expected_counts = {
                "input_admission":1, "input_row":6, "input_node":1252,
                "configuration":3, "context":3, "refine_parent":233, "refine_leaf":466,
                "jet":466, "time_cell":384, "frequency_cell":59648, "phase":119296,
                "setup":1, "pi_term":80, "coefficient":66,
            }
            actual_counts = result["budget"]["attempts"]
            require(set(result["structural_counts_verified"]) == set(expected_counts) and
                    all(actual_counts[k] == {"started":v,"completed":v,"failed":0} and
                        result["structural_counts_verified"][k] == actual_counts[k]
                        for k,v in expected_counts.items()), "Actual exact fixed work counts")
            require(not result["budget"]["failures"] and
                    all(v["started"] == v["completed"] and v["failed"] == 0 and
                        0 <= v["started"] <= result["budget"]["limits"][k]
                        for k,v in actual_counts.items()), "All actual primitive requests completed")
            require(len(result["rows"]) == 3 and
                    all(r["status"] == "completed" and r["accepted"] and
                        set(r["channel_gates"]) == {"fresh","mixed"} and
                        all(r["channel_gates"].values()) for r in result["rows"]), "Six original gates")
            require(len(result["primitive_checks"]) == 6 and
                    all(v is True for v in result["primitive_checks"].values()),
                    "All six primitive checks")
            require(0 <= result["science_seconds"] <= 180 and
                    not result.get("deadline_exceeded",False), "Original science deadline")
            require(result["input"]["sha256"] == pin["sha256"] and
                    result["input"]["execution_id"] == input_id and
                    result["input"]["unchanged_after"] is True and
                    result["prior_signed_input"]["sha256"] == prior_pin["sha256"] and
                    result["prior_signed_input"]["execution_id"] == prior_id and
                    result["prior_signed_input"]["unchanged_after"] is True and
                    result["sources_unchanged_after"] is True and
                    not result["postflight_failures"], "Scientific inputs/source postflight")
            rt = result["runtime"]
            require(rt["affinity"] == [CPU] and rt["limits"]["as"] == [384*MIB,384*MIB]
                    and rt["limits"]["cpu"] == [185,190]
                    and rt["limits"]["fsize"] == [32*MIB,32*MIB], "Actual worker resources")
            require(result["sources"]["manifest_sha256"] ==
                    manifest["scientific_manifest_sha256"], "Scientific source receipt")
        require(digest(input_path,16*MIB) == pin, "Input postflight bytes")
        require(digest(prior_path,2*MIB) == prior_pin, "R8 input postflight bytes")
        require(validate_sources(manifest) == source_before, "Source postflight bytes")
        report["input_and_source_postflight"] = True
        report["accepted"] = result["acceptance"] and proc.returncode == 0
        report["status"] = "completed" if report["accepted"] else "scientific_gate_not_passed"
    except BaseException as exc:
        report["accepted"] = False
        report["status"] = "wrapper_failed"
        report["error"] = repr(exc)
    finally:
        for fd in (read_fd,write_fd):
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as exc:
                    report['postflight_failures'].append('descriptor_close: '+repr(exc))
        for f in files:
            try:
                f.close()
            except BaseException as exc:
                report["postflight_failures"].append("log_close: "+repr(exc))
        try:
            reap_owned(proc, identity, report)
        except BaseException as exc:
            report["accepted"] = False
            report["postflight_failures"].append("cleanup: "+repr(exc))
            report["cleanup_confirmed"] = False
    if not report["popen_call_entered"]:
        report["worker_creation_unknown"] = False
    report["popen_calls"] = int(report["popen_call_entered"])
    report["owned_output_created"] = owned_root
    report["seconds_before_archive"] = time.monotonic()-START
    if owned_root:
        try:
            atomic_json(root/"WRAPPER_PRE_ARCHIVE.json", report)
            quiescent = (not report["worker_creation_unknown"] and
                         (not report["popen_call_entered"] or report["owned_worker_reaped"]))
            if (source_before is not None and input_path is not None and pin is not None and
                    prior_path is not None and prior_pin is not None and quiescent):
                archive_run(root, source_before["scientific_files"], input_path, pin,
                            prior_path, prior_pin, report)
                require(validate_sources(manifest)==source_before,"Source changed during archival")
                require(digest(HERE/"RUNNER_MANIFEST.json",32768)==report["runner_manifest"],
                        "Runner manifest changed during archival")
                report["source_and_manifest_final"] = True
            else:
                report["archive_skipped"] = "Source/input not fully admitted or process quiescence unknown"
                report["accepted"] = False
        except BaseException as exc:
            report["accepted"] = False
            report["postflight_failures"].append("archive: "+repr(exc))
        usage = resource.getrusage(resource.RUSAGE_SELF)
        child_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["rusage"] = {
            "parent_user_seconds":usage.ru_utime, "parent_system_seconds":usage.ru_stime,
            "parent_maximum_rss_bytes":usage.ru_maxrss*1024,
            "children_user_seconds":child_usage.ru_utime,
            "children_system_seconds":child_usage.ru_stime,
            "child_maximum_rss_bytes":child_usage.ru_maxrss*1024}
        report["seconds_before_final_write"] = time.monotonic()-START
        report["outer_timer_remaining"] = signal.getitimer(signal.ITIMER_REAL)[0]
        if report["postflight_failures"] or not report["archive_complete"]:
            report["accepted"] = False
            report["status"] = "wrapper_failed"
        try:
            atomic_json(root/"WRAPPER_STATUS.json", report)
        except BaseException as exc:
            report["accepted"] = False
            report["final_write_error"] = repr(exc)
    terminal = {
        "request_id":request, "wrapper_execution_id":report["execution_id"],
        "science_execution_id":report.get("science_execution_id"),
        "accepted":report["accepted"], "status":report["status"],
        "worker_creation_unknown":report["worker_creation_unknown"],
        "owned_worker_reaped":report["owned_worker_reaped"],
        "output_directory":str(root) if owned_root else None,
        "owned_output_created":owned_root,
        "original_result":report.get("original_result"),
        "new_transform_jets":report.get("new_transform_jets"),
        "completed_signed_time_integral_outputs":report.get("completed_signed_time_integral_outputs"),
        "archive":report.get("archive"), "archive_complete":report["archive_complete"],
        "seconds_before_terminal_print":time.monotonic()-START,
        "postflight_failures":report["postflight_failures"],
        "error":report.get("error"), "final_write_error":report.get("final_write_error")}
    print(json.dumps(terminal, sort_keys=True), flush=True)
    return 0 if report["accepted"] else 2

if __name__ == "__main__":
    sys.exit(main())
