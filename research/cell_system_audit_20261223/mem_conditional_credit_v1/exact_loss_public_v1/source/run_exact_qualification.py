"""One admitted exact-loss native child, followed by byte-only verification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from exact_custody import sha, source_guard
from exact_native import library_identity, save_json

MAX_SECONDS = 120
INNER_SECONDS = 30
CHECK_SECONDS = 30
MAX_RETAINED = 8 << 20
FORBIDDEN_ENV = ("LD_PRELOAD", "LD_LIBRARY_PATH", "PYTHONHOME", "PYTHONPATH",
                 "PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONOPTIMIZE")


def require(value, label):
    if not value:
        raise RuntimeError(label)


def json_original(path, digest):
    require(sha(path) == digest, "original metadata identity")
    return json.loads(Path(path).read_bytes())


def retained(root):
    count, total = 0, 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), "directory link/special")
        for name in files:
            state = (Path(directory) / name).lstat()
            require(stat.S_ISREG(state.st_mode) and state.st_nlink == 1, "original file kind/link")
            count += 1
            total += state.st_size
            require(count <= 254 and total <= MAX_RETAINED - (64 << 10), "retained-output plus final-report reserve")
    return {"files": count, "bytes": total, "logical_limit": MAX_RETAINED}


def command_once(argv, output, label, timeout, deadline):
    remaining = (deadline - time.monotonic_ns()) / 1_000_000_000
    require(remaining > 0, "original wrapper deadline before child")
    timeout = min(timeout, remaining)
    began = time.monotonic_ns()
    record = {"argv": [str(x) for x in argv], "timeout_seconds": timeout,
              "started_monotonic_ns": began}
    save_json(output / (label + ".BEGIN.json"), record)
    with (output / (label + ".stdout")).open("xb") as stdout, (output / (label + ".stderr")).open("xb") as stderr:
        try:
            completed = subprocess.run(argv, cwd=output, stdout=stdout, stderr=stderr,
                                       timeout=timeout, check=False)
            record.update(exit_code=completed.returncode, timeout=False)
        except subprocess.TimeoutExpired:
            # The direct child is killed and waited by subprocess.run; no retry.
            record.update(exit_code=None, timeout=True)
        finally:
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    record["observed_monotonic_ns"] = time.monotonic_ns()
    for name in ("stdout", "stderr"):
        path = output / (label + "." + name)
        record[name] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    save_json(output / (label + ".RETURN.json"), record)
    require(record["timeout"] is False and record["exit_code"] == 0, "single command failed: " + label)
    return record


def count_originals(science, launched, source_intact):
    if not launched:
        return {"begin": 0, "confirmed_return": 0, "total_call_interval": [0, 0]}
    if not source_intact:
        return {"begin": None, "confirmed_return": None, "total_call_interval": [0, None],
                "scope": "source identity unavailable; no finite upper claim"}
    begun, confirmed = 0, 0
    root = science / "native"
    if root.exists():
        for case in sorted(root.iterdir()):
            require(stat.S_ISDIR(case.lstat().st_mode), "native record directory")
            if (case / "BEGIN.json").exists():
                begin = json.loads((case / "BEGIN.json").read_bytes())
                require(begin["case_id"] == case.name, "begin case binding")
                begun += 1
                if (case / "RETURN.json").exists():
                    returned = json.loads((case / "RETURN.json").read_bytes())
                    require(all(returned.get(k) == v for k, v in begin.items()), "return/begin binding")
                    require(returned["return_confirmed"] is True and returned["native_calls"] == 1
                            and type(returned["status_u32"]) is int
                            and 0 <= returned["status_u32"] < (1 << 32), "original returned ABI")
                    frames = [(case / (n + ".after.bin")).read_bytes()
                              for n in ("input", "output", "workspace")]
                    require([hashlib.sha256(x).hexdigest() for x in frames] == returned["after_sha256"],
                            "confirmed raw return bytes")
                    confirmed += 1
    require(0 <= confirmed <= begun <= 14, "finite native record count")
    return {"begin": begun, "confirmed_return": confirmed,
            "total_call_interval": [confirmed, 14],
            "scope": "failure upper is fixed roster, not a claim of 14 executed calls"}


def main():
    started = time.monotonic_ns()
    deadline = started + MAX_SECONDS * 1_000_000_000
    cpu0 = time.process_time_ns()
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    parser = argparse.ArgumentParser()
    for name in ("source-manifest", "library", "build-result", "artifact-admission", "execution-go", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("source-manifest-sha256", "library-sha256", "build-result-sha256",
                 "artifact-admission-sha256", "execution-go-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    require(__debug__ and platform.system() == "Linux" and platform.machine() == "x86_64",
            "unoptimized Linux x86-64 required")
    args.output = args.output.resolve()
    args.output.mkdir()
    source_before, lib_before, launched = None, None, False
    source_intact = False
    result = {"schema": "hepta.mem.exact-loss.execution.v1", "status": "FAIL",
              "execution_go_sha256": args.execution_go_sha256,
              "source_manifest_sha256": args.source_manifest_sha256,
              "application_roster": {"native": 14, "host": 0}}
    try:
        require(not [k for k in FORBIDDEN_ENV if os.environ.get(k)], "unreviewed environment override")
        source_before = source_guard(args.source_manifest, args.source_manifest_sha256)
        source_intact = True
        go = json_original(args.execution_go, args.execution_go_sha256)
        build = json_original(args.build_result, args.build_result_sha256)
        admission = json_original(args.artifact_admission, args.artifact_admission_sha256)
        lib_before = library_identity(args.library)
        python_path = Path(sys.executable).resolve()
        python_sha = sha(python_path)
        require(go["schema"] == "hepta.mem.exact-loss.application-go.v1"
                and go["decision"] == "GO"
                and go["output_directory"] == str(args.output)
                and go["source_manifest_sha256"] == args.source_manifest_sha256
                and go["library_sha256"] == args.library_sha256 == lib_before["sha256"]
                and go["library_bytes"] == lib_before["bytes"]
                and go["build_result_sha256"] == args.build_result_sha256
                and go["artifact_admission_sha256"] == args.artifact_admission_sha256
                and go["python_sha256"] == python_sha
                and go["native_calls"] == 14 and go["host_refusals"] == 0
                and go["maximum_wrapper_seconds"] == MAX_SECONDS, "exact execution GO")
        require(build["status"] == "PASS" and build["stage"] == "build"
                and build["source_manifest_sha256"] == args.source_manifest_sha256
                and build["compiler_f0_call_interval"] == [1, 1]
                and build["application_f0_calls"] == 0
                and build["result"]["library"]["sha256"] == args.library_sha256
                and build["result"]["library"]["bytes"] == lib_before["bytes"],
                "actual one-build lineage")
        require(admission["schema"] == "hepta.mem.exact-loss.elf-admission.v1"
                and admission["decision"] == "GO_STATIC_ACTUAL_ARTIFACT"
                and admission["source_manifest_sha256"] == args.source_manifest_sha256
                and admission["build_result_sha256"] == args.build_result_sha256
                and admission["library_sha256"] == args.library_sha256
                and admission["library_bytes"] == lib_before["bytes"]
                and admission["module"] == "mem_direct_quarter_exact_loss_v1"
                and admission["application_return"] == "u32"
                and admission["native_stack_upper_bytes"] > 0
                and admission["native_stack_upper_bytes"] < (8 << 20)
                and admission["DT_NEEDED"] == [], "actual ELF/frame admission")
        limits = {n: list(resource.getrlimit(getattr(resource, "RLIMIT_" + n)))
                  for n in ("CPU", "AS", "STACK", "FSIZE", "NOFILE", "CORE")}
        require(all(x == resource.RLIM_INFINITY or x >= (1 << 20) for x in limits["FSIZE"]),
                "inherited file limit cannot retain bounded originals")
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        save_json(args.output / "EXECUTION_INPUT.json", {
            "argv": sys.argv, "source_files": source_before, "library": lib_before,
            "python": {"path": str(python_path), "sha256": python_sha, "version": sys.version},
            "platform": platform.platform(), "forbidden_override_keys_present": [],
            "inherited_limits": limits, "go": go, "artifact_admission": admission,
            "clock": "Linux Python monotonic/perf_counter: CLOCK_MONOTONIC",
            "scope": {"Reader": 0, "old_MEM": 0, "old_trace": 0, "official_data": 0, "training": 0},
        })
        science = args.output / "science"
        child_deadline = min(deadline, time.monotonic_ns() + INNER_SECONDS * 1_000_000_000)
        command = [sys.executable, "-I", "-S", "-B",
                   str(Path(__file__).parent / "qualify_exact_loss.py"),
                   "--library", str(args.library.resolve()), "--library-sha256", args.library_sha256,
                   "--output", str(science), "--deadline-ns", str(child_deadline)]
        save_json(args.output / "APPLICATION_DISPATCH_INTENT.json",
                  {"argv": command, "native_upper_bound": 14,
                   "monotonic_ns_before_spawn": time.monotonic_ns()})
        launched = True
        command_once(command, args.output, "QUALIFICATION", INNER_SECONDS, deadline)
        outcome = json.loads((science / "QUALIFICATION_RESULT.json").read_bytes())
        require(outcome["status"] == "PASS" and outcome["native_begin"] == 14
                and outcome["native_confirmed_return"] == 14 and outcome["native_unknown_intervals"] == 0
                and outcome["native_success"] == 8 and outcome["native_refusal"] == 6
                and outcome["host_refusal_cases"] == 0, "actual complete qualification")
        check = args.output / "ARTIFACT_CHECK.json"
        command_once([sys.executable, "-I", "-S", "-B",
                      str(Path(__file__).parent / "check_exact_retained.py"),
                      "--science", str(science), "--library-sha256", args.library_sha256,
                      "--output", str(check)], args.output, "CHECK_RETAINED", CHECK_SECONDS, deadline)
        checked = json.loads(check.read_bytes())
        require(checked["status"] == "PASS" and checked["native"] == 14
                and checked["host_refusal_cases"] == 0 and checked["native_unknown_intervals"] == 0,
                "retained byte checker")
        require(source_guard(args.source_manifest, args.source_manifest_sha256) == source_before,
                "source changed after application/check")
        require(library_identity(args.library) == lib_before, "actual ELF changed")
        require(sha(python_path) == python_sha
                and sha(args.execution_go) == args.execution_go_sha256
                and sha(args.build_result) == args.build_result_sha256
                and sha(args.artifact_admission) == args.artifact_admission_sha256,
                "admitted tools/metadata changed")
        result.update(status="PASS", qualification_sha256=sha(science / "QUALIFICATION_RESULT.json"),
                      artifact_check_sha256=sha(check),
                      call_count={"begin": 14, "confirmed_return": 14, "total_call_interval": [14, 14]})
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    try:
        source_intact = source_before is not None and source_guard(
            args.source_manifest, args.source_manifest_sha256) == source_before
    except BaseException as error:
        source_intact = False
        result["source_guard_error"] = repr(error)
    if not source_intact:
        result["status"] = "FAIL"
    if result["status"] != "PASS":
        try:
            result["call_count"] = count_originals(args.output / "science", launched, source_intact)
        except BaseException as error:
            result["call_count"] = {"total_call_interval": [0, None], "error": repr(error)}
    try:
        result["retained_before_report"] = retained(args.output)
    except BaseException as error:
        result.update(status="FAIL", retained_error=repr(error))
    observed = time.monotonic_ns()
    usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    if observed >= deadline:
        result.update(status="FAIL", wrapper_deadline_exceeded=True)
    result.update(
        source_intact=source_intact, started_monotonic_ns=started, observed_monotonic_ns=observed,
        measured_wrapper_wall_ns=observed - started,
        coordinator_cpu_ns=time.process_time_ns() - cpu0,
        children_cpu_seconds=usage1.ru_utime + usage1.ru_stime - usage0.ru_utime - usage0.ru_stime,
        coordinator_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        maximum_individual_child_peak_rss_bytes=usage1.ru_maxrss * 1024,
        peak_scope="separate peaks, not simultaneous tree RSS",
        final_measurement_tail="report write/print/process exit excluded from this sample; original external terminal required",
        authoritative_external_terminal_required=True)
    require(len((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()) <= (60 << 10),
            "reserved final report size")
    save_json(args.output / "EXECUTION_RESULT.json", result)
    terminal_sample = time.monotonic_ns()
    terminal_status = "PASS" if result["status"] == "PASS" and terminal_sample < deadline else "FAIL"
    observation = {
        "schema": "hepta.mem.exact-loss.execution-observed.v1", "status": terminal_status,
        "execution_result_sha256": sha(args.output / "EXECUTION_RESULT.json"),
        "started_monotonic_ns": started, "original_deadline_monotonic_ns": deadline,
        "observed_monotonic_ns": terminal_sample,
        "tail": "result-pin read, final observation write, print and exit require the original outer terminal",
    }
    require(len((json.dumps(observation, ensure_ascii=False, indent=2) + "\n").encode()) <= (4 << 10),
            "reserved final observation size")
    save_json(args.output / "EXECUTION_OBSERVED.json", observation)
    print(json.dumps({"status": terminal_status, "call_count": result["call_count"]}))
    return 0 if terminal_status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
