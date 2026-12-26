"""One preparation: pin sources/inputs and record actual runtime. No binder/tap call."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent/"neuron_semantic_sidecar_reference_v81"
OLD_SOURCES = {
    "artifact_binding.py": (7728, "3f0c232f962464009927b2f9a1e3d605c83138b3f04aca9cf04aaa1ddcda884a"),
    "exact_words.py": (5627, "058a33dc6dac8bf07dcf184fde393b3e8bf05dff5ecb222572aaf5085296420d"),
    "semantic_policy.py": (12374, "b02b0d42f0bf23fcefd3a35e946676099bd336f204a203c6c59c52b883c16bdb"),
    "semantic_taps.py": (3624, "8d7324054d6b9f718c4b323e7f1d0d835c7ab9d69238d78806f30f32eb439b52"),
    "full_tap_binder.py": (15159, "f982d56e53f366eda31558d0ffeba3660be82bae1e16851e82bf408fb084e446"),
}


def stop(signum, frame):
    raise TimeoutError("bounded source/runtime preparation")


def main():
    cpu, wall = time.process_time_ns(), time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    signal.signal(signal.SIGXCPU, stop); signal.signal(signal.SIGALRM, stop); signal.alarm(15)
    sys.path.insert(0, str(ROOT))
    import full_tap_once as entry
    entry.need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
               "actual source-only preparation interpreter")
    paths = sorted(entry.source_paths())
    sources = []
    for path in paths:
        raw = entry.read(path, 1 << 16)
        sources.append({"path": path, **entry.pin(raw)})
        if Path(path).parent == OLD/"source":
            entry.need((len(raw), hashlib.sha256(raw).hexdigest()) == OLD_SOURCES[Path(path).name],
                       "unchanged previously qualified reference and binder")
    # This imports definitions and verifies code closure, never runs bind/evaluate.
    output, runtime, policy, binder = entry.preload()
    receipt = policy.verify_loaded_program(entry.PROGRAM_SHA)
    entry.need(not (ROOT/"actual").exists(), "full-table science has not been invoked")
    def descriptor(path, cap=1 << 20):
        path = str(Path(path).resolve(strict=True))
        return {"path": path, **entry.pin(entry.read(path, cap))}
    spec_item = descriptor(OLD/"FULL_TAP_INPUTS_FROZEN.private.json")
    entry.need(spec_item["sha256"] == "e5bf2ef138024d849a11b2dc48c78fa7acd1244220d6969e4a29c09f025c97a3",
               "same already reviewed input specification")
    spec = json.loads(entry.check(spec_item, 1 << 16))
    entry.need(spec["expected"] == binder.EXPECTED, "same fixed counts")
    original_pins = []
    for role, item in sorted(spec["inputs"].items()):
        entry.check(item, 16 << 20)
        original_pins.append({"role": role, **item})
    qualification = descriptor(OLD/"qualification_actual"/"RESULT.json")
    cases = descriptor(OLD/"qualification_actual"/"CASES.jsonl")
    review = descriptor(OLD/"ROOT_FINAL_SOURCE_REVIEW.json")
    entry.need(qualification["sha256"] == "2e11446222defecb5c48a98f1cfe8a180784baa43aa9ab46072f547995e13f9d"
               and cases["sha256"] == "865adcb01012b0d13444285fbd4f9197fdf9234fa02d9d6a00069a728b2c177e"
               and review["sha256"] == "96388348658c9b1cd358179a07b22a9618c006b6a3df212899d03975c8ccb1fd",
               "actual previously reviewed 32-case qualification originals")
    profile = runtime.inventory((ROOT, OLD/"source"))
    entry.need(not profile["numpy_loaded"], "no model backend during preparation")
    def save(name, value):
        path = ROOT/name
        identity = output.write_raw(path, output.encoded(value), 1 << 20)
        return {"path": str(path), **identity}
    profile_item = save("RUNTIME_PROFILE_FROZEN.private.json", profile)
    request = {"schema": "q147-full177-tap-execution-v82", "key": entry.KEY,
        "scope": "fixed177_original_public_taps_and_group_constancy_only",
        "source_files": sources, "input_spec": spec_item,
        "interpreter": runtime.file_identity(sys.executable),
        "runtime_profile": profile_item, "resources": entry.RESOURCES,
        "reference_program_sha256": entry.PROGRAM_SHA,
        "qualification_result": qualification, "qualification_cases": cases,
        "qualification_root_review": review, "protocol": descriptor(ROOT/"PROTOCOL_ZH.md"),
        "output_directory": str(ROOT/"actual"), "no_auto_retry": True,
        "feature_definitions_unchanged": True, "coefficient_selection": False,
        "model_or_LP_or_rank_execution": False, "production": False}
    request_item = save("REQUEST_FROZEN.json", request)
    timeout = runtime.file_identity("/usr/bin/timeout")
    execution = {"request": request_item, "argv": [timeout["path"], "--signal=TERM", "--kill-after=2s",
        "35s", request["interpreter"]["path"], "-I", "-S", "-B", str(ROOT/"full_tap_once.py"),
        str(ROOT/"REQUEST_FROZEN.json")], "cwd": str(ROOT.parent), "outer_supervisor": timeout,
        "single_execution": True, "no_auto_retry": True, "status": "not executed; pending root review"}
    execution_item = save("EXECUTION_REQUEST_FROZEN.json", execution)
    for item in sources:
        entry.check(item, 1 << 16)
    freeze = {"source_files": sources, "protocol": request["protocol"], "request": request_item,
              "execution_request": execution_item, "runtime_profile": profile_item,
              "unchanged_input_spec": spec_item, "original_input_pins_verified": original_pins,
              "qualified_result": qualification, "qualified_cases": cases, "qualified_root_review": review,
              "unchanged_v81_science_sources": sorted(OLD_SOURCES), "new_science_sources": [],
              "new_execution_support": ["full_tap_once.py", "output_sink.py", "runtime_inventory.py", "freeze_source.py"]}
    freeze_item = save("SOURCE_FREEZE.json", freeze)
    result = {"schema": "q147-v82-source-runtime-preparation-result-v1", "identity": entry.process_identity(),
              "definition_imports_performed": True, "AST_only": False,
              "full_binder_calls": 0, "world_gzip_decompressions": 0, "tap_evaluations": 0,
              "model_calls": 0, "coefficient_candidates": 0, "LP_or_rank_or_training_calls": 0,
              "program_closure": receipt, "runtime_files": len(profile["files"]),
              "runtime_file_bytes": profile["total_bytes"], "numpy_loaded": False,
              "source_freeze": freeze_item, "request": request_item,
              "input_archives_only_hashed": True, "cpu_seconds": (time.process_time_ns()-cpu)/1e9,
              "wall_seconds": (time.monotonic_ns()-wall)/1e9,
              "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    result_item = save("SOURCE_PREPARATION_RESULT.json", result)
    print(json.dumps({"prepared": True, "source_files": len(sources), "runtime_files": len(profile["files"]),
                      "runtime_bytes": profile["total_bytes"], "result": result_item}), flush=True)


if __name__ == "__main__":
    main()
