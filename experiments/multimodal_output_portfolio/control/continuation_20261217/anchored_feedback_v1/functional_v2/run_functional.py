"""Bounded carrier for the fixed synthetic anchored-feedback checks.
ROOT is the sole launcher. This runner never loads a real model or dataset.
"""
import argparse
import faulthandler
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True
START_WALL = time.monotonic()
START_CPU = time.process_time()
PROGRESS = {"stage": "admission", "checks": 0}
WORK = {"cpu_seconds": 10, "wall_seconds": 20, "checks": 200000,
        "source_file_bytes": 65536, "input_bytes": 16384,
        "input_read_bytes": 262144, "output_file_bytes": 131072,
        "output_total_bytes": 1048576}
READ_BYTES = 0


class Limited(Exception):
    pass


def check():
    if time.process_time()-START_CPU > WORK["cpu_seconds"]:
        raise Limited("fixed functional CPU time")
    if time.monotonic()-START_WALL > WORK["wall_seconds"]:
        raise Limited("fixed functional wall time")
    if PROGRESS["checks"] > WORK["checks"]:
        raise Limited("fixed functional check count")


def need(ok, why):
    PROGRESS["checks"] += 1
    if not ok:
        raise ValueError(why)
    check()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def read_complete(path, cap):
    global READ_BYTES
    need(path.is_file() and not path.is_symlink(), "complete ordinary input file")
    need(path.stat().st_size <= cap, "fixed input file cap")
    raw = path.read_bytes()
    need(len(raw) <= cap, "complete bounded read")
    READ_BYTES += len(raw)
    need(READ_BYTES <= WORK["input_read_bytes"], "two-pass complete input budget")
    return raw


def load_pinned_module(name, path):
    descriptor = importlib.util.spec_from_file_location(name, path)
    need(descriptor is not None and descriptor.loader is not None, "ordinary frozen source loader")
    module = importlib.util.module_from_spec(descriptor)
    sys.modules[name] = module
    descriptor.loader.exec_module(module)
    return module


def alarm(_signum, _frame):
    raise Limited("fixed carrier signal limit")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, WORK["wall_seconds"])
    resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
    faulthandler.enable()
    faulthandler.dump_traceback_later(15, repeat=False)
    output = None
    files, written = [], 0
    admission = None
    normal = False

    def publish(name, value):
        nonlocal written
        raw = (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))+"\n").encode()
        if len(raw) > WORK["output_file_bytes"] or written+len(raw) > WORK["output_total_bytes"]:
            raise Limited("fixed functional publication bytes")
        with (output/name).open("xb") as stream:
            stream.write(raw)
        os.chmod(output/name, 0o600)
        pin = {"name": name, **identity(raw)}
        files.append(pin)
        written += len(raw)
        return pin

    try:
        source_input = Path(args.input)
        need(source_input.is_absolute() and not source_input.is_symlink(), "explicit absolute input")
        source_input = source_input.resolve()
        inputs = source_input.parent
        need(inputs.name == "inputs" and source_input.name == "FUNCTIONAL_INPUT.json",
             "new dedicated task input layout")
        input_raw = read_complete(source_input, WORK["input_bytes"])
        need(hashlib.sha256(input_raw).hexdigest() == args.input_sha256, "complete frozen INPUT")
        spec = json.loads(input_raw)
        need(spec["schema"] == "anchored-feedback-fixed-functional-input.v1"
             and spec["work"] == WORK and spec["expected_requests"] == 14
             and spec["actual_model_or_dataset_allowed"] is False,
             "exact finite functional contract")
        need(set(spec["sources"]) == {"kernel", "tests", "runner"}, "exact three complete sources")
        paths, originals = {}, {}
        for role in ("kernel", "tests", "runner"):
            row = spec["sources"][role]
            name = row["name"]
            need(name in {"anchored_feedback.py", "test_anchored_feedback.py", "run_functional.py"}
                 and Path(name).name == name, "fixed source basename")
            path = inputs/name
            need(path.resolve().parent == inputs, "source stays in new input directory")
            raw = read_complete(path, WORK["source_file_bytes"])
            need(identity(raw) == {k: row[k] for k in ("bytes", "sha256", "git_blob")},
                 "complete source byte identity")
            paths[role], originals[role] = path, raw
        need(Path(__file__).resolve() == paths["runner"].resolve(), "this exact frozen runner")
        need(sys.version.split()[0] == spec["runtime"]["python_version"]
             and str(Path(sys.executable)) == spec["runtime"]["python_executable"],
             "fixed existing Torch Python, no dependency installation")
        need(sorted(os.sched_getaffinity(0)) == [5]
             and os.getpriority(os.PRIO_PROCESS, 0) == 15, "new fixed single CPU5 and nice15")
        output = inputs.parent/"work"/"functional_actual_one"
        output.parent.mkdir(mode=0o700, exist_ok=True)
        output.mkdir(mode=0o700, exist_ok=False)
        admission = {"schema": "anchored-feedback-functional-admission.v1",
                     "input": identity(input_raw), "sources": spec["sources"],
                     "scope": "fourteen fixed synthetic requests only",
                     "source_hashes_checked_before_module_import": True}
        publish("ADMISSION.json", admission)
        PROGRESS["stage"] = "Torch_and_frozen_kernel_import"
        print(json.dumps({"functional_stage": "before_Torch_import", "cpu_seconds": time.process_time()-START_CPU, "wall_seconds": time.monotonic()-START_WALL}), file=sys.stderr, flush=True)
        import torch
        print(json.dumps({"functional_stage": "after_Torch_import", "cpu_seconds": time.process_time()-START_CPU, "wall_seconds": time.monotonic()-START_WALL}), file=sys.stderr, flush=True)
        need(torch.__version__ == spec["runtime"]["torch_version"], "fixed Torch version")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        need(torch.get_num_threads() == torch.get_num_interop_threads() == 1,
             "one intra/inter-op thread")
        load_pinned_module("anchored_feedback", paths["kernel"])
        tests = load_pinned_module("test_anchored_feedback", paths["tests"])
        need(list(tests.MENU) == spec["menu"], "full fixed functional request identities")
        PROGRESS["stage"] = "fixed_synthetic_requests"
        print(json.dumps({"functional_stage": "before_fixed_requests", "cpu_seconds": time.process_time()-START_CPU, "wall_seconds": time.monotonic()-START_WALL}), file=sys.stderr, flush=True)
        result = tests.run_fixed(check, PROGRESS)
        need(result["normal"] is True, "complete declared synthetic check result")
        PROGRESS["stage"] = "complete_input_postimages"
        postimages = {}
        for role in ("kernel", "tests", "runner"):
            raw = read_complete(paths[role], WORK["source_file_bytes"])
            need(raw == originals[role], "source complete postimage unchanged")
            postimages[role] = identity(raw)
        again = read_complete(source_input, WORK["input_bytes"])
        need(again == input_raw, "INPUT complete postimage unchanged")
        result["input_sha256"] = args.input_sha256
        result["source_postimages"] = postimages
        result["input_postimage"] = identity(again)
        result["outer_real_model_driver_executed"] = False
        PROGRESS["stage"] = "fixed_functional_work_complete"
        check()
        signal.setitimer(signal.ITIMER_REAL, 0)
        faulthandler.cancel_dump_traceback_later()
        publish("RESULT.json", result)
        normal = True
    except Exception as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        faulthandler.cancel_dump_traceback_later()
        failure = {"schema": "anchored-feedback-functional-failure.v1", "normal": False,
                   "status": "INCOMPLETE_FIXED_FUNCTIONAL_MENU",
                   "error_type": type(error).__name__, "reason": str(error),
                   "progress": PROGRESS, "traceback": traceback.format_exc(limit=8),
                   "no_real_model_or_feasibility_conclusion": True}
        if output is not None:
            publish("FAILURE.json", failure)
        else:
            print(json.dumps(failure, sort_keys=True, separators=(",", ":")), file=sys.stderr)
    if output is not None:
        runtime = {"schema": "anchored-feedback-functional-runtime.v1", "normal": normal,
                   "cpu_seconds_at_capture": time.process_time()-START_CPU,
                   "wall_seconds_at_capture": time.monotonic()-START_WALL,
                   "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                   "checks": PROGRESS["checks"], "complete_input_read_bytes": READ_BYTES,
                   "work": WORK, "progress": PROGRESS,
                   "memory_cgroup_enforcement_is_launcher_responsibility": True,
                   "no_real_model_dataset_codec_solver_calls": True}
        publish("RUNTIME.json", runtime)
        payloads = list(files)
        publish("MANIFEST.json", {"schema": "anchored-feedback-functional-publication.v1",
                "normal": normal, "publication_complete": True, "files": payloads,
                "input_sha256": args.input_sha256})
    print(json.dumps({"normal": normal,
                      "status": "COMPLETE_FIXED_FUNCTIONAL_MENU" if normal else "INCOMPLETE_FIXED_FUNCTIONAL_MENU"},
                     sort_keys=True, separators=(",", ":")))
    return 0 if normal else 1


if __name__ == "__main__":
    raise SystemExit(main())
