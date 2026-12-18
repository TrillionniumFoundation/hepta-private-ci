"""Run the frozen scalar gate once; no model or NDU computation is performed."""
import argparse
from collections import Counter
import ctypes
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
FROZEN_FILES = {
    "make_gate.py", "gate_cases.py", "muni_cost_gate.hepta", "PROTOCOL_ZH.md",
    "PROOF_ZH.md", "NATIVE_VALIDATION_ZH.md", "SOURCE_BINDINGS.json",
    "PREPARATION.json", "run_native_gate.py",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def check_files(root, files):
    for name, expected in files.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or sha(path) != expected:
            raise ValueError("Frozen source mismatch: " + name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--published-repo", required=True, type=Path)
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--published-prefix", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if len(args.published_commit) != 40 or any(c not in "0123456789abcdef" for c in args.published_commit):
        raise ValueError("Exact published commit required")
    prefix = args.published_prefix.strip("/")
    if not prefix or ".." in Path(prefix).parts:
        raise ValueError("A fixed relative published prefix is required")
    started_utc = datetime.now(timezone.utc).isoformat()
    began, cpu_began = time.monotonic(), time.process_time()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu_began = child_before.ru_utime + child_before.ru_stime
    if args.output.exists():
        raise FileExistsError("Create-only output directory required")
    args.output.mkdir()
    counts = {"native_completed_calls": 0, "vm_completed_calls": 0,
              "reference_completed_calls": 0, "rows_written": 0}

    def published(relative):
        return subprocess.check_output(
            ["git", "show", args.published_commit + ":" + prefix + "/" + relative],
            cwd=args.published_repo, timeout=30)

    try:
        freeze_raw = (ROOT / "RUN_FREEZE.json").read_bytes()
        if published("RUN_FREEZE.json") != freeze_raw:
            raise ValueError("Run freeze differs from the published source")
        freeze = json.loads(freeze_raw)
        if set(freeze["files"]) != FROZEN_FILES:
            raise ValueError("Incomplete or extra frozen source set")
        check_files(ROOT, freeze["files"])
        for name in sorted(FROZEN_FILES):
            if published(name) != (ROOT / name).read_bytes():
                raise ValueError("Published source differs: " + name)

        binding = json.loads((ROOT / "SOURCE_BINDINGS.json").read_bytes())
        snapshot_raw = subprocess.check_output(
            ["git", "show", binding["upstream_snapshot_commit"] + ":" + binding["upstream_snapshot_path"]],
            cwd=args.published_repo, timeout=30)
        if (hashlib.sha256(snapshot_raw).hexdigest() != binding["upstream_snapshot_sha256"]
                or git_blob(snapshot_raw) != binding["upstream_snapshot_git_blob_sha1"]):
            raise ValueError("Upstream snapshot identity differs")
        snapshot = json.loads(snapshot_raw)
        if snapshot["commit"] != binding["upstream_commit"] or len(snapshot["files"]) != 251:
            raise ValueError("Wrong upstream source snapshot")
        check_files(args.source_root, snapshot["files"])
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("This native validation requires Linux x86_64")
        sys.dont_write_bytecode = True

        def local_module(name, file):
            spec = importlib.util.spec_from_file_location(name, ROOT / file)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        maker = local_module("frozen_muni_gate_maker", "make_gate.py")
        cases = local_module("frozen_muni_gate_cases", "gate_cases.py")
        source = (ROOT / "muni_cost_gate.hepta").read_bytes()
        if (maker.serialize(maker.document()) + "\n").encode() != source:
            raise ValueError("Generated Core bytes differ from frozen source")
        if cases.corpus_identity() != freeze["input_corpus"]:
            raise ValueError("Input corpus changed")
        if any(name == "hepta" or name.startswith("hepta.") for name in sys.modules):
            raise ValueError("HIA was imported before source verification")
        sys.path.insert(0, str(args.source_root.resolve()))
        from hepta.hia_core_api import build_core, execute_core, verify_core
        from hepta.hia_program_native import emit_program_machine

        program = verify_core(source)
        document = program.as_dict()
        function = document["functions"][0]
        if (len(document["functions"]) != 1 or function["effects"] != ["trap"]
                or len(function["params"]) != 7 or len(function["blocks"]) != 1
                or len(function["blocks"][0]["ops"]) != 100):
            raise ValueError("Admitted Core shape differs from the registered gate")
        (args.output / "canonical_core.json").write_bytes(program.canonical_bytes)
        image = emit_program_machine(program)
        obj, shared = args.output / "muni_gate.o", args.output / "muni_gate.so"
        commands = []
        object_receipt = build_core(program, obj, backend="native", kind="object", command_log=commands)
        shared_receipt = build_core(program, shared, backend="native", kind="shared",
                                    linker="/usr/bin/ld", command_log=commands)
        if obj.read_bytes() != image.object_bytes:
            raise ValueError("Object differs from the independently emitted image")
        for receipt in (object_receipt, shared_receipt):
            if receipt["ok"] is not True or receipt["core_sha256"] != program.sha256:
                raise ValueError("Native build receipt rejected")
            claims = receipt["claims"]
            if claims["direct_machine_code"] is not True or any(
                    claims[key] is not False for key in
                    ("rust_codegen_used", "c_codegen_used", "llvm_codegen_used", "fallback_used")):
                raise ValueError("Unexpected compiler or fallback route")
        if any("llvm" in name for name in sys.modules if name.startswith("hepta.")):
            raise ValueError("Unexpected LLVM module import")
        write_json(args.output / "build_receipts.json", {
            "object": object_receipt, "shared": shared_receipt, "commands": commands,
            "source_program_sha256": sha(ROOT / "muni_cost_gate.hepta"),
            "canonical_core_sha256": program.sha256,
        })
        for path in (obj, shared):
            (args.output / (path.name + ".hex")).write_text(path.read_bytes().hex() + "\n")
        library = ctypes.CDLL(str(shared.resolve()))
        native = library.select_muni_action
        native.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.c_uint32] + [ctypes.c_int32] * 4
        native.restype = ctypes.c_uint32
        rows_digest, groups, actions, ticks = hashlib.sha256(), Counter(), Counter(), Counter()
        mismatches = []
        corpus_path = args.output / "case_observations.jsonl.gz"
        with corpus_path.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as sink:
            for group, arguments in cases.cases():
                expected = cases.reference(arguments)  # Validates ABI domain before ctypes can narrow it.
                counts["reference_completed_calls"] += 1
                actual = int(native(*arguments))
                counts["native_completed_calls"] += 1
                vm = execute_core(program, "select_muni_action", arguments,
                                  max_steps=128, max_heap_bytes=0, max_call_depth=1)
                counts["vm_completed_calls"] += 1
                row = {"index": counts["rows_written"], "group": group, "arguments": arguments,
                       "reference": expected, "native": actual, "vm_result": vm.get("result"),
                       "vm_status": vm.get("status"), "vm_ticks": vm.get("steps"),
                       "vm_program_sha256": vm.get("program_sha256"),
                       "vm_resources": vm.get("resources")}
                encoded = cases.encode(row)
                sink.write(encoded)
                rows_digest.update(encoded)
                resources = vm.get("resources") or {}
                if (actual != expected or type(vm.get("result")) is not int
                        or vm.get("result") != expected or vm.get("status") != "returned"
                        or vm.get("program_sha256") != program.sha256
                        or type(resources.get("live_owners")) is not int or resources["live_owners"] != 0
                        or type(resources.get("live_local_loans")) is not int or resources["live_local_loans"] != 0):
                    mismatches.append(row)
                counts["rows_written"] += 1
                groups[group] += 1
                actions[str(actual)] += 1
                ticks[str(vm.get("steps"))] += 1
                if counts["rows_written"] % 1024 == 0:
                    print(json.dumps({"completed_cases": counts["rows_written"],
                                      "mismatches": len(mismatches)}), flush=True)
        expected_count = freeze["input_corpus"]["count"]
        if any(value != expected_count for value in counts.values()):
            raise ValueError("Incomplete comparison corpus")
        check_files(ROOT, freeze["files"])
        check_files(args.source_root, snapshot["files"])
        if (ROOT / "RUN_FREEZE.json").read_bytes() != freeze_raw:
            raise ValueError("Run freeze changed during comparison")
        child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = {
            "schema": "hepta.ndu.muni-cost-gate.native-comparison.v1",
            "status": "passed" if not mismatches else "failed",
            "complete_corpus": True, "counts": counts, "mismatches": mismatches,
            "started_utc": started_utc, "completed_utc": datetime.now(timezone.utc).isoformat(),
            "published_source_commit": args.published_commit, "published_prefix": prefix,
            "run_freeze_sha256": hashlib.sha256(freeze_raw).hexdigest(),
            "upstream_commit": snapshot["commit"], "upstream_source_files_checked_before_and_after": 251,
            "source_program_sha256": sha(ROOT / "muni_cost_gate.hepta"),
            "canonical_core_sha256": program.sha256, "object_sha256": sha(obj), "shared_sha256": sha(shared),
            "case_corpus": freeze["input_corpus"], "groups": dict(groups),
            "native_action_histogram": dict(actions), "vm_tick_histogram": dict(ticks),
            "observations_uncompressed_sha256": rows_digest.hexdigest(),
            "observations_gzip_sha256": sha(corpus_path),
            "wall_seconds": time.monotonic() - began,
            "process_cpu_seconds": time.process_time() - cpu_began,
            "child_cpu_seconds": child_after.ru_utime + child_after.ru_stime - child_cpu_began,
            "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "timing_scope": "Main after argument parsing through source checks and comparison; excludes interpreter startup, final result write, and tool transport. Main-process and child CPU are separate. RSS is main-process peak. Not a speed comparison.",
            "host": {"platform": platform.platform(), "machine": platform.machine(), "python": sys.version},
            "claims": {"real_shared_elf_loaded_and_called": True,
                       "finite_three_way_agreement": not mismatches,
                       "native_full_domain_refinement_proof": False, "ndu_executed": False,
                       "native_mlp": False, "scores_are_ndu_q_values": False,
                       "real_generator_connected": False, "model_calls": 0,
                       "performance_improvement_established": False},
        }
        write_json(args.output / "RESULTS.json", result)
        print(json.dumps({"status": result["status"], "counts": counts,
                          "mismatches": len(mismatches), "shared_sha256": result["shared_sha256"]}), flush=True)
        if mismatches:
            raise AssertionError("Native, VM, and independent reference disagree")
    except BaseException as error:
        write_json(args.output / "ERROR.json", {
            "status": "failed", "counts": counts, "error_type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(),
            "published_source_commit": args.published_commit,
        })
        raise


if __name__ == "__main__":
    main()

