"""One local admitted Schur process; reuses pinned supervision, no GitHub context."""
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import types
from pathlib import Path

HELPER_PIN = (21436, "17550ee59a0423347df4a20178f2e736dd38430b13600f90f19eaaa262ff9295")
SOURCE_COMMIT = "7dd45d79122ae19cdd0793598ee369973e0c912a"
BOOT = {"helper_load_attempted":False,"helper_load_completed":False,
        "reads_attempted":0,"reads_returned":0,"bytes_returned":0}
START = time.monotonic()
CPU = time.process_time()

def boot_read(path, pin):
    BOOT["reads_attempted"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > 32768:
            raise ValueError("BOOT_FILE_TYPE_OR_CAP")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(32769)
            BOOT["reads_returned"] += 1
            BOOT["bytes_returned"] += len(raw)
        after = os.fstat(fd)
        fields = ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
        if (len(raw), hashlib.sha256(raw).hexdigest()) != pin:
            raise ValueError("BOOT_PIN")
        if any(getattr(before,k) != getattr(after,k) for k in fields):
            raise ValueError("BOOT_CHANGED")
        return raw
    finally:
        os.close(fd)

def timeout(signum, frame):
    raise TimeoutError("LOCAL_PARENT_WALL")

def main():
    helper = None
    output = None
    archive = None
    sources = {}
    support = {}
    try:
        if len(sys.argv) != 6 or len(sys.argv[5]) != 64 or any(c not in "0123456789abcdef" for c in sys.argv[5]):
            raise ValueError("LOCAL_ARGUMENTS")
        if not (sys.platform == "linux" and sys.version_info >= (3,11)
                and sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode):
            raise ValueError("LOCAL_RUNTIME")
        os.umask(0o077)
        resource.setrlimit(resource.RLIMIT_AS,(805306368,805306368))
        resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(550)
        science = Path(sys.argv[1]).resolve(strict=True)
        archive = Path(sys.argv[2]).resolve(strict=True)
        requested_output = Path(os.path.abspath(sys.argv[3]))
        helper_path = Path(sys.argv[4]).resolve(strict=True)
        own_path = Path(__file__).resolve(strict=True)
        own = boot_read(own_path,(own_path.stat().st_size,sys.argv[5]))
        helper_raw = boot_read(helper_path,HELPER_PIN)
        candidate = types.ModuleType("pft_schur_local_support")
        candidate.__file__ = str(helper_path)
        sys.modules[candidate.__name__] = candidate
        BOOT["helper_load_attempted"] = True
        exec(compile(helper_raw,str(helper_path),"exec"),candidate.__dict__)
        BOOT["helper_load_completed"] = True
        helper = candidate
        helper.R.update({"schema":"pft.schur.local-receipt.v1","route":"local_executor",
            "github_context_used":False,"science_commit":SOURCE_COMMIT,"bootstrap":BOOT,
            "retention_route":"Root retains local raw bytes in Library/Git; no Actions upload",
            "inherited_manifest_schema":"pft.schur.actions-artifacts.v1",
            "inherited_upload_required_field_scope":"external raw-byte retention; not a GitHub execution claim"})
        helper.R["runtime"] = {"executable":sys.executable,"python":sys.version,
            "implementation":sys.implementation.name,"platform":sys.platform,
            "isolated":sys.flags.isolated,"no_site":sys.flags.no_site,
            "dont_write_bytecode":sys.dont_write_bytecode}
        requested_output.parent.resolve(strict=True)
        requested_output.mkdir(mode=0o700)
        output = requested_output.resolve(strict=True)
        freeze_path = science/"SOURCE_FREEZE_V1.json"
        freeze_raw = helper.pinned(freeze_path,helper.FREEZE,8192)
        freeze = helper.parse(freeze_raw)
        helper.require(freeze["schema"] == "pft.incremental-schur.freeze.v1" and
                       len(freeze["files"]) == 7,"FREEZE_ROSTER")
        python_pins = {}
        for name,record in freeze["files"].items():
            helper.require("/" not in name and "\\" not in name and name not in (".",".."),"SOURCE_BASENAME")
            pin = (record["bytes"],record["sha256"])
            raw = helper.pinned(science/name,pin,65536)
            helper.R["source_before"][name] = helper.identity(raw)
            sources[name] = (science/name,pin)
            if name.endswith(".py"):
                python_pins[name] = helper.identity(raw)
        helper.require(set(python_pins) == {"run_schur_extension.py","affine_contract.py",
            "affine_linear.py","affine_actual_spec.py"},"EXECUTABLE_ROSTER")
        helper.R["input_before"] = helper.identity(helper.pinned(archive,helper.INPUT_PIN,helper.INPUT_PIN[0]))
        helper.R["local_entry"] = helper.identity(own)
        helper.R["support_helper"] = helper.identity(helper_raw)
        helper.R["science_freeze"] = helper.identity(freeze_raw)
        support = {"local_once.py":(own_path,(len(own),sys.argv[5])),
                   "run_once.py":(helper_path,HELPER_PIN),
                   "SOURCE_FREEZE_V1.json":(freeze_path,helper.FREEZE)}
        helper.R["support_source_before"] = {name:{"bytes":pin[0],"sha256":pin[1]}
                                            for name,(path,pin) in support.items()}
        admission = {"schema":"pft.schur.local-admission.v1",
            "request_id":"pft971240-joint-schur-local-once-v1","science_commit":SOURCE_COMMIT,
            "entry":helper.R["local_entry"],"helper":helper.R["support_helper"],
            "input":helper.R["input_before"],"github_context":None,
            "automatic_retry":False,"maximum_child_starts":1}
        helper.create(output/"ADMISSION.json",helper.encode(admission),16384)
        helper.create(output/"SOURCE_FREEZE_V1.json",freeze_raw,8192)
        command = [sys.executable,"-I","-B","-S",str(science/"run_schur_extension.py"),
                   str(archive),str(output/"science"),helper.DRIVER_SHA]
        intent = {"schema":"pft.schur.local-intent.v1","admission":admission,
            "source":helper.R["source_before"],"child_argv":command,
            "child_cpu_seconds":[450,460],"child_wall_seconds":480,
            "outer_observation_seconds":500,"cleanup_wait_seconds":10,
            "parent_alarm_seconds":550,"child_address_space_bytes":536870912,
            "artifact_cap_bytes":33554432,"retry":False}
        helper.create(output/"OUTER_INTENT.json",helper.encode(intent),32768)
        helper.supervise(command,output)
        helper.verify_result(output,python_pins)
        helper.R["status"] = "accepted_scientific_terminal"
    except BaseException as exc:
        if helper is None:
            record = {"schema":"pft.schur.local-bootstrap-failure.v1",
                      "exception_type":type(exc).__name__,"bootstrap":BOOT,
                      "science_start_attempts":0,"automatic_retry":False}
            sys.stdout.write(json.dumps(record,sort_keys=True)+"\n")
            return 1
        helper.error("local_run",exc)
        helper.R["status"] = "failed"
    finally:
        if helper is not None:
            for name,(path,pin) in sources.items():
                try:
                    helper.R["source_after"][name] = helper.identity(helper.pinned(path,pin,65536))
                except BaseException as exc:
                    helper.error("source_after_"+name,exc)
            if sources and helper.R["source_before"] != helper.R["source_after"]:
                helper.R["errors"].append({"stage":"source_after","type":"IdentityError","code":"SOURCE_CHANGED"})
            if "input_before" in helper.R:
                try:
                    helper.R["input_after"] = helper.identity(helper.pinned(archive,helper.INPUT_PIN,helper.INPUT_PIN[0]))
                except BaseException as exc:
                    helper.error("input_after",exc)
            helper.R["support_source_after"] = {}
            for name,(path,pin) in support.items():
                try:
                    helper.R["support_source_after"][name] = helper.identity(helper.pinned(path,pin,32768))
                except BaseException as exc:
                    helper.error("support_source_after",exc)
            helper.R["parent_cutoff"] = {"wall_seconds":time.monotonic()-START,
                "cpu_seconds":time.process_time()-CPU,
                "maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "excludes":"following artifact inventory, final serialization, stdout and external retention"}
            if helper.R["errors"]:
                helper.R["status"] = "failed"
        else:
            signal.alarm(0)
    try:
        return helper.finalize(output)
    finally:
        signal.alarm(0)

if __name__ == "__main__":
    raise SystemExit(main())
