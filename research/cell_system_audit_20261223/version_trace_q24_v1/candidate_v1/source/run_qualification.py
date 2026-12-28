"""Run the one frozen 220-call qualification in a disposable bounded child."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from native import save_json
from qualify import source_guard, WALL_SECONDS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--build-result", required=True, type=Path)
    parser.add_argument("--build-result-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("optimized orchestration is not admitted")
    args.output.mkdir()
    result = {"status": "FAIL", "automatic_retry": False}
    start, parent_cpu0 = time.perf_counter_ns(), time.process_time_ns()
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        before = source_guard(args.source_manifest, args.source_manifest_sha256)
        build_raw = args.build_result.read_bytes()
        if hashlib.sha256(build_raw).hexdigest() != args.build_result_sha256:
            raise ValueError("actual build receipt differs")
        build = json.loads(build_raw)
        if (build["status"] != "PASS" or build["result"]["stage"] != "build"
                or build["source_manifest_sha256"] != args.source_manifest_sha256):
            raise ValueError("build is not this exact source")
        library = build["result"]["library"]
        local_library = args.library.resolve()
        library_bytes = local_library.read_bytes()
        if len(library_bytes) != library["bytes"] or hashlib.sha256(library_bytes).hexdigest() != library["sha256"]:
            raise ValueError("actual compiled library differs")
        save_json(args.output / "LIBRARY_TRANSPORT.json",
                  {"original_build_path": library["path"], "local_path": str(local_library),
                   "bytes": len(library_bytes), "sha256": library["sha256"]})
        command = [sys.executable, "-I", "-B", str(Path(__file__).parent / "qualify.py"),
                   "--library", str(local_library), "--library-sha256", library["sha256"],
                   "--source-manifest", str(args.source_manifest.resolve()),
                   "--source-manifest-sha256", args.source_manifest_sha256,
                   "--output", str((args.output / "science").resolve())]
        save_json(args.output / "COMMAND_BEGIN.json", {"argv": command, "wall_seconds": WALL_SECONDS})
        launched = time.perf_counter_ns()
        with (args.output / "stdout.log").open("xb") as stdout, (args.output / "stderr.log").open("xb") as stderr:
            try:
                done = subprocess.run(command, cwd=args.output, stdout=stdout, stderr=stderr,
                                      timeout=WALL_SECONDS, check=False)
                code, timeout = done.returncode, False
            except subprocess.TimeoutExpired:
                code, timeout = None, True
        terminated = time.perf_counter_ns()
        command_result = {"exit_code": code, "timed_out": timeout,
                          "wall_ns": terminated - launched, "original_timeout_seconds": WALL_SECONDS}
        save_json(args.output / "COMMAND_RETURN.json", command_result)
        if timeout or code != 0 or terminated - launched >= WALL_SECONDS * 1000000000:
            raise RuntimeError("original qualification child failed or exceeded its deadline")
        science = json.loads((args.output / "science" / "RESULT.json").read_bytes())
        gate = json.loads((args.output / "science" / "TERMINAL_GATE.json").read_bytes())
        result_hash = hashlib.sha256((args.output / "science" / "RESULT.json").read_bytes()).hexdigest()
        if science["status"] != "PASS" or gate["status"] != "PASS" or gate["result_sha256"] != result_hash:
            raise ValueError("child result/gate failed")
        if source_guard(args.source_manifest, args.source_manifest_sha256) != before:
            raise ValueError("source changed during the child")
        result.update(status="PASS", science_result_sha256=result_hash,
                      native_calls=science["summary"]["native_calls"], child=command_result)
    except Exception as exc:
        result["error"] = repr(exc)
    usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    calls = args.output / "science" / "calls"
    intents = list(calls.glob("*/INTENT.json")) if calls.exists() else []
    returns = []
    for path in calls.glob("*/RETURN.json") if calls.exists() else ():
        try:
            receipt = json.loads(path.read_bytes())
            if (type(receipt) is dict and receipt.get("return_confirmed") is True
                    and type(receipt.get("return_u32")) is int and receipt.get("native_calls") == 1):
                returns.append(path)
        except (ValueError, OSError):
            pass
    result.update(retained_intents=len(intents), retained_returns=len(returns),
                  unresolved_dispatch_upper_bound=len(intents) - len(returns),
                  wall_ns_through_result=time.perf_counter_ns() - start,
                  coordinator_cpu_ns=time.process_time_ns() - parent_cpu0,
                  coordinator_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                  rss_scope="separate peaks; not an exact simultaneous process-tree peak",
                  child_cpu_seconds=usage1.ru_utime + usage1.ru_stime - usage0.ru_utime - usage0.ru_stime,
                  child_peak_rss_bytes=usage1.ru_maxrss * 1024,
                  original_build_result_sha256=args.build_result_sha256,
                  source_manifest_sha256=args.source_manifest_sha256,
                  native_count_scope="application f0 only; compiler calls remain in BUILD_RESULT")
    save_json(args.output / "EXECUTION_RESULT.json", result)
    print(json.dumps({"status": result["status"], "retained_returns": len(returns),
                      "unknown_upper": result["unresolved_dispatch_upper_bound"]}))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
