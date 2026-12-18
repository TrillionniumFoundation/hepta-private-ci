"""Create-only fit plus a separate reader, bounded as one job; neither is retried."""
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def execute():
    here, core = Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent
    receipts, output = core / "execution_v1", core / "training_v1"
    receipts.mkdir(exist_ok=False)
    start, usage = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    write(receipts / "CLAIM.json", {"claimed_utc": stamp(), "pid": os.getpid(),
                                  "no_retry": True, "core": str(core)})
    end = {"complete": False, "fatal": None, "phases": [], "claimed_utc": stamp(),
           "wrapper_exit_code": 4, "new_model_calls": 0}
    child, source_paths = None, {}
    try:
        binding_path = here / "LAUNCH_BINDING.json"
        binding_sha = sha(binding_path)
        binding = json.loads(binding_path.read_text())
        protocol_path = here / "EXECUTION_PROTOCOL.json"
        if (sha(__file__) != binding["wrapper_sha256"]
                or sha(protocol_path) != binding["protocol_sha256"]
                or str(core) != binding["core_directory"]):
            raise AssertionError("The published wrapper or binding differs")
        config = json.loads(protocol_path.read_text())
        if (Path(sys.executable).resolve() != Path(binding["python"]).resolve()
                or platform.python_version() != "3.12.16"
                or importlib.metadata.version("numpy") != "2.3.5"):
            raise AssertionError("The exact frozen runtime is required")
        if output.exists():
            raise FileExistsError("The scientific output namespace already exists")
        source_paths = {core/name: digest for name,digest in config["core_sha256"].items()}
        source_paths.update({here/name: digest for name,digest in config["execution_sha256"].items()})
        source_paths.update({Path(__file__):binding["wrapper_sha256"],
                             protocol_path:binding["protocol_sha256"], binding_path:binding_sha})
        if any(sha(path)!=digest for path,digest in source_paths.items()):
            raise AssertionError("A frozen source is missing or changed")
        env = dict(os.environ)
        thread_keys = ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
                       "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
        env.update({key:"1" for key in thread_keys})
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        commands = {name:[binding["python"],"-B",str(here/script),"--output",str(output)]
                    for name,script in (("fit","run_fit.py"),("audit","run_audit.py"))}
        write(receipts / "START.json", {"utc":stamp(),"core_source_commit":config["core_source_commit"],
              "commands":commands,"runtime":config["runtime"],"threads":{k:env[k] for k in thread_keys},
              "source_sha256":{str(p):d for p,d in source_paths.items()}})
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU,(30,30))
            resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
        for name in ("fit","audit"):
            remaining = 90 - (time.perf_counter()-start)
            if remaining <= 0:
                raise TimeoutError("The complete job exhausted its wall allowance")
            phase = {"name":name,"started_utc":stamp(),"command":commands[name],
                     "started":False,"actual_child_exit_code":None,"timed_out":False}
            end["phases"].append(phase)
            write(receipts / (name.upper()+"_START.json"),phase)
            with (receipts/(name.upper()+"_STDOUT.raw.txt")).open("x") as out, \
                    (receipts/(name.upper()+"_STDERR.raw.txt")).open("x") as err:
                child = subprocess.Popen(commands[name],cwd=core,env=env,stdout=out,stderr=err,
                                         preexec_fn=limits)
                phase.update(started=True,pid=child.pid)
                write(receipts/(name.upper()+"_DISPATCH.json"),phase)
                try:
                    phase["actual_child_exit_code"] = child.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    child.kill()
                    phase["actual_child_exit_code"] = child.wait(timeout=10)
                    phase["timed_out"] = True
                finally:
                    phase["completed_utc"] = stamp()
                    write(receipts/(name.upper()+"_END.json"),phase)
            if phase["timed_out"] or phase["actual_child_exit_code"] != 0:
                raise RuntimeError("The "+name+" phase did not finish successfully; no retry")
            if name == "fit":
                produced = json.loads((output/"TRAINING_RESULT.json").read_text())
                if not produced["complete"] or produced["fit_solves_completed"] != 2:
                    raise AssertionError("Incomplete fit cannot enter independent audit")
            if any(sha(path)!=digest for path,digest in source_paths.items()):
                raise AssertionError("Sources changed between execution phases")
        audit = json.loads((output/"AUDIT_RESULT.json").read_text())
        if not audit["complete"] or audit["checks"] != 4840 or audit["failures"] or audit["fatal"]:
            raise AssertionError("The complete independent audit did not pass")
        if time.perf_counter()-start > 90:
            raise TimeoutError("Successful phases exceeded the total wall bound")
        end.update(complete=True,wrapper_exit_code=0,core_source_commit=config["core_source_commit"],
                   policy_sha256=sha(output/"POLICY.json"),audit_checks=audit["checks"],
                   source_unchanged=True)
    except BaseException:
        end["fatal"] = traceback.format_exc()
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            end["cleanup_child_exit_code"] = child.wait(timeout=10)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        end.update(completed_utc=stamp(),wall_seconds=time.perf_counter()-start,
                   child_user_cpu_seconds=after.ru_utime-usage.ru_utime,
                   child_system_cpu_seconds=after.ru_stime-usage.ru_stime,
                   child_peak_rss_kib=after.ru_maxrss)
        end["source_unchanged"] = bool(source_paths) and all(
            path.is_file() and sha(path)==digest for path,digest in source_paths.items())
        if not end["source_unchanged"]:
            end.update(complete=False,wrapper_exit_code=4)
        write(receipts/"END.json",end)
        manifest = {}
        for directory in (receipts,output):
            if directory.is_dir():
                for path in sorted(directory.iterdir()):
                    if path.is_file():
                        manifest[str(path.relative_to(core))] = {
                            "bytes":path.stat().st_size,"sha256":sha(path)}
        write(receipts/"artifact-manifest.json",manifest)
    print(json.dumps(end,allow_nan=False),flush=True)
    return end["wrapper_exit_code"]


if __name__ == "__main__":
    raise SystemExit(execute())
