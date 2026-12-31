"""One admitted GitHub Actions Schur run. Stdlib parent; no scientific recomputation."""
import hashlib
import json
import os
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

BASE = "research/pft_stable_transport_20261230_9712"
SCIENCE = BASE + "/joint_schur_actual_v1"
ENTRY = SCIENCE + "/actions_once_v1"
ARCHIVE = BASE + "/exact_affine_actual_result_v1/AFFINE_RESULTS_ARCHIVE.zip"
SOURCE_COMMIT = "7dd45d79122ae19cdd0793598ee369973e0c912a"
EXPECTED_BEFORE = "def52d4ba4089e5cc57d8fb5006c577df18f1f0e"
BRANCH = "refs/heads/research/pft-joint-transport-20261229-9712"
REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
FREEZE = (4696, "017ea2d51e1833d03d798545ecbaec3f750f837a98fedad1e784ec74970bff45")
INPUT_PIN = (2765970, "efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa")
DRIVER_SHA = "a6ee5d65428334f64036465bc46e5c5d44762a581bfe81193545609c11668826"
CAPS = {"INTENT.json":32768, "SCHUR_WITNESS.private.json":25165824,
        "SCHUR_TRACE.json":1048576, "SCHUR_SUMMARY.json":131072}
R = {"schema":"pft.schur.actions-receipt.v1", "status":"entered",
     "child_start_attempts":0, "child_handle_observed":False,
     "terminal_confirmed":False, "whole_child":None, "errors":[],
     "cleanup":{"signal_attempted":False,"signal_returned":False,"reaped":False},
     "outer_byte_reads":0, "outer_read_calls":0, "source_before":{}, "source_after":{},
     "automatic_retry":False, "other_science_runs":0, "usd_cost":None}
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
    resource.setrlimit(resource.RLIMIT_CPU,(450,460))
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(25165824,25165824))
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15-os.nice(0))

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
        child_env = {"LANG":"C.UTF-8","LC_ALL":"C.UTF-8","OMP_NUM_THREADS":"1"}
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
            require(time.monotonic()-began <= 500, "OUTER_CHILD_WALL_DEADLINE")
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
                keep = raw[:max(0,65536-entry["bytes_saved"])]
                pos = 0
                while pos < len(keep):
                    count = logs[key.data].write(keep[pos:])
                    require(type(count) is int and count > 0, "LOG_ZERO_WRITE")
                    pos += count
                    entry["bytes_saved"] += count
                require(entry["bytes_received"] <= 65536, "CHILD_LOG_CAP")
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

def verify_result(output, source_pins):
    require(set(os.listdir(output/"science")) == set(CAPS), "SCIENCE_OUTPUT_ROSTER")
    files = {}
    for name,cap in CAPS.items():
        files[name] = identity(raw_file(output/"science"/name,cap))
    final = parse(raw_file(output/"child.stdout",65536))
    summary = parse(raw_file(output/"science"/"SCHUR_SUMMARY.json",CAPS["SCHUR_SUMMARY.json"]))
    trace = parse(raw_file(output/"science"/"SCHUR_TRACE.json",CAPS["SCHUR_TRACE.json"]))
    accepted = ("completed_compatible","completed_incompatible")
    require(final["schema"] == "pft.incremental-schur.final.v1" and
            final["exit_code_requested"] == 0 and final["status"] in accepted, "FINAL_SCHEMA_STATUS")
    require(final["status"] == summary["status"] == trace["status"], "OUTPUT_STATUS_AGREEMENT")
    require(not final["errors"] and not summary["errors"] and not trace["errors"], "CHILD_REPORTED_ERRORS")
    require(trace["source_before"] == trace["source_after"] == source_pins, "CHILD_SOURCE_PINS")
    require(trace["archive_identity"] == {"bytes":INPUT_PIN[0],"sha256":INPUT_PIN[1]}, "CHILD_INPUT_PIN")
    for name in ("SCHUR_WITNESS.private.json","SCHUR_TRACE.json","SCHUR_SUMMARY.json"):
        require(final["files"][name] == files[name], "FINAL_OUTPUT_HASH")
    for name in ("INTENT.json","SCHUR_WITNESS.private.json","SCHUR_TRACE.json"):
        written = summary["all_output_writes_before_summary"][name]
        require(written["closed"] is True and written["completed"] is True and
                written["bytes_returned"] == files[name]["bytes"] and
                written["sha256"] == files[name]["sha256"], "OUTPUT_WRITE_RECORD")
    compatible = final["status"] == "completed_compatible"
    require(summary["compatible"] is compatible, "COMPATIBLE_FLAG")
    for record in (trace,summary):
        require(record["solver_calls_attempted"] == 7 and
                record["solver_calls_returned"] == (7 if compatible else 6) and
                record["solver_calls_incompatible"] == (0 if compatible else 1), "SOLVER_COUNTS")
    require(trace["integer_mul_attempted"] == trace["integer_mul_returned"] == 276992 and
            trace["integer_add_attempted"] == trace["integer_add_returned"] == 284772, "INTEGER_COUNTS")
    require(trace["f32_attempted"] == trace["f32_returned"] == trace["f32_validated"] == 10496 and
            trace["i64_decoded"] == 3 and trace["dyadics_decoded"] == 36, "RAW_DECODE_COUNTS")
    require(all(trace[k] == 0 for k in ("model_calls","npz_decodes","checkpoint_reads","f32_casts")),
            "FORBIDDEN_SCIENCE_COUNTS")
    require(0 <= trace["global_work_validated"] <= trace["global_work_returned"] <=
            trace["global_work_admitted"] <= trace["global_work_attempted"] <= 3000000, "WORK_RANGE")
    R["scientific_status"] = final["status"]
    R["scientific_result_files"] = files
    R["acceptance_scope"] = "same-run metadata/hash/terminal acceptance; no extra mathematical solve"

def main():
    output = None
    science = None
    source_specs = {}
    post_specs = {}
    support_specs = {}
    try:
        require(len(sys.argv) == 2 and len(sys.argv[1]) == 64 and
                all(c in "0123456789abcdef" for c in sys.argv[1]), "ADMISSION_SHA_ARG")
        require(sys.platform == "linux" and sys.version_info >= (3,11) and
                sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
                "PARENT_RUNTIME")
        os.umask(0o077)
        resource.setrlimit(resource.RLIMIT_AS,(805306368,805306368))
        resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        root = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
        output = root/"schur-actions-output"
        output.mkdir(mode=0o700)
        science = root/SCIENCE
        entry = root/ENTRY
        admission_raw = raw_file(entry/"ADMISSION.json",16384)
        require(hashlib.sha256(admission_raw).hexdigest() == sys.argv[1], "ADMISSION_PIN")
        admission = parse(admission_raw)
        require(admission["schema"] == "pft.schur.actions-admission.v1" and
                admission["request_id"] == "pft971240-joint-schur-actions-once-v1" and
                admission["science_commit"] == SOURCE_COMMIT and
                admission["expected_before"] == EXPECTED_BEFORE, "ADMISSION_IDENTITY")
        require(os.environ.get("GITHUB_ACTIONS") == "true" and
                os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and
                os.environ.get("GITHUB_REF") == BRANCH and
                os.environ.get("GITHUB_EVENT_NAME") == "push" and
                os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "GITHUB_ADMISSION_CONTEXT")
        event = parse(raw_file(Path(os.environ["GITHUB_EVENT_PATH"]),1048576))
        require(event["before"] == admission["expected_before"] and
                event["after"] == os.environ["GITHUB_SHA"] and
                event["ref"] == BRANCH and event["forced"] is False and
                event["deleted"] is False and event["repository"]["full_name"] == REPOSITORY,
                "PUSH_IDENTITY")
        R["github"] = {k:os.environ[k] for k in
            ("GITHUB_REPOSITORY","GITHUB_REF","GITHUB_SHA","GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT")}
        R["runtime"] = {"executable":sys.executable,"python":sys.version,
            "implementation":sys.implementation.name,"platform":sys.platform,
            "isolated":sys.flags.isolated,"no_site":sys.flags.no_site,
            "dont_write_bytecode":sys.dont_write_bytecode}
        own = pinned(Path(__file__).resolve(),(admission["parent"]["bytes"],
                     admission["parent"]["sha256"]),32768)
        freeze_raw = pinned(science/"SOURCE_FREEZE_V1.json",FREEZE,8192)
        freeze = parse(freeze_raw)
        require(freeze["schema"] == "pft.incremental-schur.freeze.v1", "SCIENCE_FREEZE_SCHEMA")
        require(len(freeze["files"]) == 7, "SCIENCE_FREEZE_ROSTER")
        for name,record in freeze["files"].items():
            require("/" not in name and "\\" not in name and name not in (".",".."), "SOURCE_BASENAME")
            raw = pinned(science/name,(record["bytes"],record["sha256"]),65536)
            R["source_before"][name] = identity(raw)
            post_specs[str(science/name)] = (record["bytes"],record["sha256"],name)
            if name.endswith(".py"):
                source_specs[name] = identity(raw)
        require(set(source_specs) == {"run_schur_extension.py","affine_contract.py",
                "affine_linear.py","affine_actual_spec.py"}, "EXECUTABLE_ROSTER")
        pinned(root/ARCHIVE,INPUT_PIN,INPUT_PIN[0])
        R["input_before"] = {"bytes":INPUT_PIN[0],"sha256":INPUT_PIN[1]}
        R["parent_source"] = identity(own)
        R["science_freeze"] = identity(freeze_raw)
        support_specs = {str(Path(__file__).resolve()):(len(own),R["parent_source"]["sha256"]),
            str(entry/"ADMISSION.json"):(len(admission_raw),sys.argv[1]),
            str(science/"SOURCE_FREEZE_V1.json"):FREEZE}
        R["support_source_before"] = {Path(k).name:{"bytes":v[0],"sha256":v[1]}
                                      for k,v in support_specs.items()}
        create(output/"ADMISSION.json",admission_raw,16384)
        create(output/"SOURCE_FREEZE_V1.json",freeze_raw,8192)
        command = [sys.executable,"-I","-B","-S",str(science/"run_schur_extension.py"),
                   str(root/ARCHIVE),str(output/"science"),DRIVER_SHA]
        intent = {"schema":"pft.schur.actions-intent.v1","admission":identity(admission_raw),
            "source":dict(R["source_before"]),"input":R["input_before"],"parent":R["parent_source"],
            "github":R["github"],"child_argv":command,"max_science_dispatches":1,
            "child_cpu_seconds":[450,460],"child_wall_seconds":480,"outer_observation_seconds":500,
            "cleanup_wait_seconds":10,"child_address_space_bytes":536870912,
            "artifact_cap_bytes":33554432,"retry":False}
        create(output/"OUTER_INTENT.json",encode(intent),32768)
        supervise(command,output)
        verify_result(output,source_specs)
        R["status"] = "accepted_scientific_terminal"
    except BaseException as exc:
        error("run",exc)
        R["status"] = "failed"
    finally:
        if science is not None:
            for path,(size,sha,name) in post_specs.items():
                try:
                    R["source_after"][name] = identity(pinned(Path(path),(size,sha),65536))
                except BaseException as exc:
                    error("source_after_"+name,exc)
            if post_specs and R["source_before"] != R["source_after"]:
                R["errors"].append({"stage":"source_after","type":"IdentityError","code":"SOURCE_CHANGED"})
            if "input_before" in R:
                try:
                    R["input_after"] = identity(pinned(root/ARCHIVE,INPUT_PIN,INPUT_PIN[0]))
                except BaseException as exc:
                    error("input_after",exc)
        R["support_source_after"] = {}
        for path,pin in support_specs.items():
            try:
                R["support_source_after"][Path(path).name] = identity(pinned(Path(path),pin,32768))
            except BaseException as exc:
                error("support_source_after",exc)
        R["parent_cutoff"] = {"wall_seconds":time.monotonic()-START,
            "cpu_seconds":time.process_time()-CPU,"maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "excludes":"following artifact inventory, final serialization, stdout, upload and Actions overhead"}
        if R["errors"]:
            R["status"] = "failed"
    return finalize(output)

def finalize(output):
    inventory = {}
    public_payloads = {}
    manifest_identity = None
    if output is not None:
        limits = {"ADMISSION.json":16384,"SOURCE_FREEZE_V1.json":8192,"OUTER_INTENT.json":32768,
                  "child.stdout":65536,"child.stderr":65536}
        limits.update({"science/"+name:cap for name,cap in CAPS.items()})
        for name,cap in limits.items():
            try:
                path = output/name
                if path.exists():
                    raw = raw_file(path,cap)
                    inventory[name] = identity(raw)
                    if name in ("child.stdout","science/SCHUR_SUMMARY.json"):
                        public_payloads[name] = raw
                else:
                    inventory[name] = {"missing":True}
            except BaseException as exc:
                error("inventory_"+name,exc)
        try:
            manifest = {"schema":"pft.schur.actions-artifacts.v1","files":inventory,
                "excludes":["ARTIFACT_MANIFEST.json","OUTER_RUN_RECEIPT.json"],
                "receipt_binds_this_manifest":True}
            manifest_identity = create(output/"ARTIFACT_MANIFEST.json",encode(manifest),32768)
        except BaseException as exc:
            error("manifest_write",exc)
    R["artifacts"] = inventory
    R["artifact_manifest"] = manifest_identity
    R["final_process_exit_and_artifact_upload_required"] = True
    if R["errors"] or not R["terminal_confirmed"] or manifest_identity is None:
        R["status"] = "failed"
    try:
        receipt = encode(R)
        require(len(receipt) <= 65536, "RECEIPT_CAP")
        total = sum(x.get("bytes",0) for x in inventory.values()) + len(receipt)
        total += manifest_identity["bytes"] if manifest_identity else 0
        require(total <= 33554432, "ALL_ARTIFACT_BYTES_CAP")
        if output is not None:
            create(output/"OUTER_RUN_RECEIPT.json",receipt,65536)
        public = b"PFT_SCHUR_RUN_RECEIPT_BEGIN\n"+receipt+b"PFT_SCHUR_RUN_RECEIPT_END\n"
        for name,cap,marker in (
            ("child.stdout",65536,"PFT_SCHUR_FINAL_STDOUT"),
            ("science/SCHUR_SUMMARY.json",131072,"PFT_SCHUR_SUMMARY")):
            if name in public_payloads:
                raw = public_payloads[name]
                raw.decode("utf-8")
                public += (marker+"_BEGIN\n").encode()+raw
                if not raw.endswith(b"\n"):
                    public += b"\n"
                public += (marker+"_END\n").encode()
        require(len(public) <= 270336, "PUBLIC_LOG_CAP")
        sys.stdout.buffer.write(public)
        sys.stdout.buffer.flush()
    except BaseException as exc:
        error("final_persistence_or_stdout",exc)
        R["status"] = "failed"
        fallback = encode(R)
        sys.stdout.buffer.write(b"PFT_SCHUR_RUN_RECEIPT_BEGIN\n"+fallback+b"PFT_SCHUR_RUN_RECEIPT_END\n")
        sys.stdout.buffer.flush()
    return 0 if R["status"] == "accepted_scientific_terminal" and not R["errors"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
