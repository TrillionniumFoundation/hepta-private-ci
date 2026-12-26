"""One fixed artificial qualification; exact sources guarded before and after."""
import time
START_WALL = time.monotonic_ns()
START_CPU = time.process_time_ns()
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import traceback

ROOT = Path("/home/alex/work/cell-fcf2-learn-chain-ledger-20261223-v1")
OUT = ROOT / "qualification-chain-v1"

def raw_json(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()

def ordinary(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise RuntimeError("not an original regular file: " + str(path))
    return path.read_bytes()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def put(name, value):
    data = raw_json(value)
    if len(data) > 32 * 1024**2:
        raise RuntimeError("single retained artifact exceeds32MiB")
    current = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    if current + len(data) > 64 * 1024**2:
        raise RuntimeError("retained qualification artifacts exceed64MiB")
    path = OUT / name
    with path.open("xb") as handle:
        handle.write(data); handle.flush(); os.fsync(handle.fileno())
    return {"path":name, "bytes":len(data), "sha256":sha(data)}

def guard(manifest):
    result = {}
    for name, pin in manifest["files"].items():
        data = ordinary(ROOT / name)
        if len(data) != pin["bytes"] or sha(data) != pin["sha256"]:
            raise RuntimeError("source changed: " + name)
        result[name] = {"bytes":len(data), "sha256":sha(data)}
    return result

def main():
    if sys.flags.optimize or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("requires Python -I -B without optimization")
    if Path(__file__).resolve() != ROOT / "qualify_chain.py":
        raise RuntimeError("fixed source path")
    manifest_bytes = ordinary(ROOT / "SOURCE_MANIFEST_V1.json")
    manifest = json.loads(manifest_bytes)
    go = json.loads(ordinary(ROOT / "ROOT_CHAIN_QUALIFICATION_GO_V1.json"))
    if go["status"] != "GO" or go["source_manifest_sha256"] != sha(manifest_bytes):
        raise RuntimeError("exact source GO")
    if go["cases"] != manifest["cases"] or type(go["actual_model_native_data_calls"]) is not int or go["actual_model_native_data_calls"] != 0:
        raise RuntimeError("fixed artificial scope")
    if go["automatic_retry"] is not False:
        raise RuntimeError("no automatic retry")
    before = guard(manifest)
    if sha(ordinary(Path(sys.executable).resolve())) != manifest["python"]["sha256"]:
        raise RuntimeError("Python identity changed")
    OUT.mkdir()
    resource.setrlimit(resource.RLIMIT_CPU, (110,115))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32*1024**2,32*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    put("BEGIN.json", {"source_manifest_sha256":sha(manifest_bytes), "go":go,
                      "sources_before":before, "wall_start":START_WALL,
                      "cpu_start":START_CPU, "actual_model_native_data_calls":0})
    sys.path.insert(0, str(ROOT))
    import qualification_chain_cases as cases
    if list(cases.CASES) != manifest["cases"]:
        raise RuntimeError("case roster changed")
    completed, failure = [], None
    try:
        for name in cases.CASES:
            try:
                result = cases.run_case(name)
                receipt = put(name + ".json", {"case":name, "status":"PASS", "evidence":result})
                completed.append({"case":name, "receipt":receipt})
                print(json.dumps({"case":name, "status":"PASS"}), flush=True)
            except BaseException:
                partial = None if cases.LATEST is None else cases.LATEST.result()
                failure = {"case":name, "traceback":traceback.format_exc(), "partial":partial}
                put("FAILED_CASE.json", failure)
                raise
    finally:
        after = guard(manifest)
        if after != before or ordinary(ROOT/"SOURCE_MANIFEST_V1.json") != manifest_bytes:
            raise RuntimeError("source identity changed during qualification")
        result = {"status":"PASS_ARTIFICIAL_CHAIN_ONLY" if failure is None and len(completed)==38
                          else "FAILED_PARTIAL", "cases":38, "passed":len(completed),
                  "completed":completed, "failure_case":None if failure is None else failure["case"],
                  "sources_unchanged":True, "source_manifest_sha256":sha(manifest_bytes),
                  "wall_ns_before_final_receipt":time.monotonic_ns()-START_WALL,
                  "process_cpu_ns_before_final_receipt":time.process_time_ns()-START_CPU,
                  "process_cumulative_peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                  "actual_reader":0, "actual_hia":0, "actual_UCI":0,
                  "actual_training":0, "actual_adoptions":0, "automatic_retry":False,
                  "original_runtime_covers_final_receipt_and_exit":True}
        put("RESULT.json", result)
    if result["passed"] != 38:
        raise RuntimeError("qualification incomplete")

if __name__ == "__main__":
    main()
