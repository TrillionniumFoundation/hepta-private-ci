"""One scalar qualification worker: all prescribed calls, then no retry."""
from collections import Counter
import ctypes as C
import datetime
import gzip
import io
import itertools
import json
from pathlib import Path
import resource
import sys
sys.dont_write_bytecode = True
import time
import traceback

from common import (HERE, HEPTA_COMMIT, HEPTA_TREE, LINKER_SHA, PLAN, bound_json, complete_files,
                    dump, environment, forwarded, identity, members, parser, require, scalar_module, verify)
from scalar_buffers import OwnedBuffers


def load_build(args):
    root, completion_path = args.build.resolve(), args.build_completion.resolve()
    completion = bound_json(completion_path, args.build_completion_sha256)
    require(completion["schema"] == "hepta.raw-f64-scalar.child-exit.v1"
            and completion["stage"] == "build" and completion["actual_exit_code"] == 0
            and completion["validated"] is True and completion["output_directory"] == str(root),
            "Build has no successful actual parent wait receipt")
    expected_command = [sys.executable, "-B", str(HERE / "build_scalar.py"), *forwarded(args), "--output", str(root)]
    require(completion["command"] == expected_command, "Build receipt is for another invocation")
    for label in ("stdout", "stderr"):
        require(identity(completion_path.parent / ("build." + label + ".log")) == completion[label], "Build log identity differs")
    files = complete_files(root, args.build_manifest_sha256)
    require(completion["manifest"] == identity(root / "MANIFEST.json")
            and completion["result"] == identity(root / "RESULT.json"), "Build completion/result identity differs")
    built = json.loads((root / "RESULT.json").read_bytes())
    require(built["schema"] == "hepta.raw-f64-scalar.build.v1" and built["passed"] is True
            and built["exit_code"] == 0 and built["generated_code_executed"] is False
            and built["source_freeze_sha256"] == args.freeze_sha256, "Build did not pass with this freeze")
    require(built["identity_before"] == built["identity_after"] == verify(args)
            and built["hepta_before"] == built["hepta_after"] and not built["hepta_before"]["git_status"]
            and built["hepta_before"]["head"] == HEPTA_COMMIT and built["hepta_before"]["tree"] == HEPTA_TREE
            and built["linker_before"] == built["linker_after"]
            and built["linker_before"]["sha256"] == LINKER_SHA, "Build/compiler/input custody mismatch")
    require(identity(root / "SOURCE_FREEZE.json")["sha256"] == args.freeze_sha256, "Copied freeze changed")
    codegen = scalar_module("scalar_codegen")
    require(json.loads((root / "scalar.core.json").read_bytes()) == codegen.program(), "Core differs from frozen codegen")
    for key, name in (("object", "scalar.o"), ("shared", "scalar.so"), ("core", "scalar.core.json")):
        require(identity(root / name) == built["artifacts"][key], "Build artifact differs")
    for kind, key in (("object", "object"), ("shared", "shared")):
        receipt = json.loads((root / (kind + ".receipt.json")).read_bytes())
        require(receipt["ok"] and receipt["claims"]["direct_machine_code"] and not receipt["claims"]["self_hosted"]
                and receipt["artifact_sha256"] == built["artifacts"][key]["sha256"]
                and receipt["object_sha256"] == built["artifacts"]["object"]["sha256"]
                and set(receipt["exports"]) == {codegen.export_name(s) for s in PLAN["scales"]}, "Build receipt mismatch")
    library = C.CDLL(str(root / "scalar.so"))
    functions = {}
    for scale in PLAN["scales"]:
        function = getattr(library, codegen.export_name(scale))
        function.argtypes = [C.c_void_p, C.c_uint64, C.c_void_p, C.c_uint64]
        function.restype = C.c_uint64
        functions[scale] = function
    return library, functions, files


def main():
    options = parser(__doc__)
    for name in ("build", "build-completion", "output"):
        options.add_argument("--" + name, type=Path, required=True)
    for name in ("build-manifest-sha256", "build-completion-sha256"):
        options.add_argument("--" + name, required=True)
    args = options.parse_args()
    output = args.output.resolve()
    require(not output.is_relative_to(args.build.resolve()), "Worker output must be separate from build")
    output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (PLAN["worker_cpu_seconds"],) * 2)
    resource.setrlimit(resource.RLIMIT_AS, (PLAN["worker_address_space_bytes"],) * 2)
    started, code = time.monotonic(), 1
    record = dict(schema="hepta.raw-f64-scalar.worker.v1", command=sys.argv,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), automatic_retry=False,
        source_freeze_sha256=args.freeze_sha256, build_manifest_sha256=args.build_manifest_sha256,
        build_completion_sha256=args.build_completion_sha256, calls_attempted=0, calls_returned=0, calls_verified=0,
        model_executed=False, weights_read=False, data_read=False, python_version=sys.version,
        python_executable=identity(Path(sys.executable).resolve()))
    dump(output / "START.json", record)
    groups, statuses, per_scale, successes, native_ns = (Counter() for _ in range(5))
    try:
        environment()
        require(C.sizeof(C.c_void_p) == C.sizeof(C.c_long) == C.sizeof(C.c_uint64) == 8, "Fixed LP64 ABI required")
        record["identity_before"] = verify(args)
        setup = time.perf_counter_ns()
        library, functions, build_files = load_build(args)
        record["load_and_validation_wall_ns"] = time.perf_counter_ns() - setup
        cases, oracle = scalar_module("scalar_cases"), scalar_module("scalar_reference")
        require(list(cases.SCALES) == list(oracle.SCALES) == PLAN["scales"]
                and cases.TOTAL_CALLS == PLAN["native_calls"], "Frozen scalar inventory differs")
        with (output / "cases.jsonl.gz").open("xb") as raw:
            with gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=1, mtime=0) as compressed:
                with io.TextIOWrapper(compressed, encoding="utf-8", write_through=True) as stream:
                    def emit(value):
                        stream.write(json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n")
                        stream.flush()
                        raw.flush()
                    for index, case in enumerate(itertools.chain(cases.mathematical_cases(), cases.buffer_cases()), 1):
                        scale = case["scale"]
                        if case["kind"] == "buffer":
                            expected, answer = case["expected_return"], None
                            if expected == 0:
                                status, answer = oracle.reference(case["bits"], scale)
                                require(status == 0, "Success buffer case has no finite reference")
                        else:
                            expected, answer = oracle.reference(case["bits"], scale)
                        python_answer = oracle.python_reference(case["bits"], scale) if expected == 0 else None
                        require(expected != 0 or python_answer == answer, "Exact and finite Python RNE references differ")
                        frame = OwnedBuffers(case)
                        emit(dict(phase="before_call", index=index, case=case, expected_return=expected,
                                  exact_answer=answer, python_answer=python_answer, buffers=frame.description()))
                        record["calls_attempted"] += 1
                        observation = frame.call(functions[scale])
                        record["calls_returned"] += 1
                        emit(dict(phase="returned", index=index, observation=observation))
                        frame.verify(observation, expected, oracle.output_bytes(answer) if expected == 0 else None)
                        record["calls_verified"] += 1
                        groups[case["kind"]] += 1
                        statuses[str(expected)] += 1
                        per_scale[str(scale)] += 1
                        successes[str(scale)] += int(expected == 0)
                        native_ns[str(expected)] += observation["native_call_ns"]
        require(record["calls_attempted"] == record["calls_returned"] == record["calls_verified"] == PLAN["native_calls"],
                "Incomplete scalar call inventory")
        require(dict(groups) == PLAN["groups"] and dict(statuses) == PLAN["statuses"]
                and dict(per_scale) == PLAN["per_scale_calls"] and dict(successes) == PLAN["per_scale_success"],
                "Scalar group/status/scale counts differ")
        require(complete_files(args.build, args.build_manifest_sha256) == build_files, "Build files changed during calls")
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    try:
        record["identity_after"] = verify(args)
        require(record["identity_before"] == record["identity_after"], "Worker input identity changed")
        require(identity(args.build_completion)["sha256"] == args.build_completion_sha256, "Build completion changed")
    except BaseException:
        code = 1
        record["identity_after_failure"] = traceback.format_exc()
    record.update(group_counts=dict(groups), status_counts=dict(statuses), per_scale_calls=dict(per_scale),
        per_scale_success=dict(successes), native_call_ns_by_status=dict(native_ns), passed=code == 0, exit_code=code,
        elapsed_seconds=time.monotonic() - started, process_cpu_seconds=time.process_time(),
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", members(output))
    print(json.dumps(dict(passed=code == 0, exit_code=code, calls_verified=record["calls_verified"])), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
