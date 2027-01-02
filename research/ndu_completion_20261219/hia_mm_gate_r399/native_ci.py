"""Run the frozen NDU gate through the ordinary HIA producer and native observer.

This is an isolated Linux CI qualification, separate from the four original
x230 UNKNOWN artifact operations. It never adopts a policy or calls a model.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback

COMPILER_HEAD = "5685e385c87f603c2c4459b4642c40b9243ffe36"
INPUT_PINS = {
    "ndu_mm_gate.core.json": "8d2ac633211124ca17dacc10998923307cc201dbd653c1c1f8dc380bae874850",
    "WORKLOAD.json": "77f48d05dfe5877f6d4a6bedfcc711ef5191ef851104605b199b120781d475ce",
}
OBLIGATIONS = [
    ("caller_contract_nonvacuous", "sat"),
    ("machine_memory_access_bounds", "unsat"),
    ("sysv_stack_alignment_and_preservation", "unsat"),
    ("all_inputs_reach_a_terminal_model_outcome", "unsat"),
    ("core_to_final_image_return_abort_and_caller_bytes", "unsat"),
]


def require(value, message):
    if not value:
        raise ValueError(message)


def keep(root, name, value):
    data = value if type(value) is bytes else (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with (root / name).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def git(source, *args):
    result = subprocess.run(["git", "-C", str(source), *args], stdin=subprocess.DEVNULL,
                            capture_output=True, check=False, timeout=15)
    require(result.returncode == 0, "source Git observation failed: " + result.stderr.decode(errors="replace"))
    require(len(result.stdout) <= 2 << 20, "Git observation bound")
    return result.stdout.decode().strip()


def snapshot(source):
    paths = sorted((source / "hepta").rglob("*.py"))
    paths.append(source / "pyproject.toml")
    paths += [source / "docs" / name for name in (
        "HIA_CORE_LOWERING_ABI.json", "HIA_CORE_EMITTER_ABI.json",
        "HIA_BYTE_WRAPPER_ABI.json", "HIA_MACHINE_OBJECT_ABI.json")]
    require(0 < len(paths) <= 4096, "bounded nonempty HIA source closure")
    total, rows = 0, []
    for path in paths:
        require(path.is_file() and not path.is_symlink(), "regular HIA source required")
        require(0 <= path.stat().st_size <= 8 << 20, "individual HIA source byte bound")
        data = path.read_bytes()
        total += len(data)
        require(total <= 128 << 20, "HIA source closure byte bound")
        rows.append({"path": str(path.relative_to(source)), "bytes": len(data),
                     "sha256": hashlib.sha256(data).hexdigest()})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-source", required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic_ns()
    report = {"schema": "hepta.ndu.hia-mm-native-ci.v1", "status": "STARTING",
              "source_head": args.expected_head, "compiler_head": COMPILER_HEAD,
              "run_id": os.environ.get("GITHUB_RUN_ID"), "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
              "compiler_imported": False, "core_admitted": False, "build_returned": False,
              "proof_returned": False, "native_runner_entries": 0, "native_children_started_confirmed": 0,
              "cases_completed": 0,
              "model_calls": 0, "policy_activation": False, "original_x230_jobs_recovered": False,
              "native_runner_returns_full_raw_streams": False, "failure": None, "secondary_failures": []}
    keep(output, "INTENT.json", report)
    logs, before, compiler = [], None, Path(args.hepta_source).absolute()
    deadline_phase = "original 180-second CI owner deadline"
    sys.dont_write_bytecode = True

    def expired(_signum, _frame):
        raise TimeoutError(deadline_phase)

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(180)
    try:
        resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
        resource.setrlimit(resource.RLIMIT_CPU, (120, 150))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        compiler = compiler.resolve(strict=True)
        require(platform.system() == "Linux" and platform.machine() in ("x86_64", "AMD64"),
                "explicit Linux x86-64 qualification only")
        require(report["run_attempt"] in (None, "1"), "observe original CI attempt instead of replaying it")
        require(not any(name.startswith("HEPTA_") for name in os.environ),
                "preselected HIA installation requires its own qualification")
        private_root = Path(__file__).resolve().parents[3]
        require(git(private_root, "rev-parse", "HEAD") == args.expected_head, "source commit differs")
        require(git(compiler, "rev-parse", "HEAD") == COMPILER_HEAD, "compiler commit differs")
        require(git(compiler, "status", "--porcelain", "--untracked-files=no") == "", "compiler tree changed")
        before = snapshot(compiler)
        keep(output, "SOURCE_BEFORE.json", {"files": before, "python": sys.version,
             "executable": str(Path(sys.executable).resolve()), "platform": platform.platform(),
             "executable_sha256": hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest()})
        inputs = {}
        for name, pin in INPUT_PINS.items():
            data = Path(__file__).with_name(name).read_bytes()
            require(hashlib.sha256(data).hexdigest() == pin, "frozen input differs: " + name)
            keep(output, name, data)
            inputs[name] = data
        workload = json.loads(inputs["WORKLOAD.json"])
        require(len(workload["cases"]) == 12 and workload["warmup_iterations"] == 0
                and workload["repetitions"] == 1, "frozen complete workload required")
        sys.path.insert(0, str(compiler))
        from hepta.hia_program import verify_program
        from hepta.hia_program_native import emit_program_machine, compile_program_machine
        from hepta.hia_safe_core import validate_safe_core_artifact
        from hepta.hia_agent_runner import run_native_batch
        report["compiler_imported"] = True
        keep(output, "CORE_ADMISSION_INTENT.json", {"input_sha256": INPUT_PINS["ndu_mm_gate.core.json"]})
        core = verify_program(inputs["ndu_mm_gate.core.json"])
        keep(output, "ADMITTED.core.json", core.canonical_bytes)
        report["core_admitted"] = True
        keep(output, "EMIT_INTENT.json", {"core_sha256": core.sha256, "target": "x86_64-unknown-linux-gnu"})
        image = emit_program_machine(core)
        keep(output, "candidate.o", image.object_bytes)
        keep(output, "candidate.text.bin", image.text_bytes)
        keep(output, "BUILD_INTENT.json", {"compiler_head": COMPILER_HEAD, "timeout_seconds": 30,
             "object_sha256": hashlib.sha256(image.object_bytes).hexdigest(), "linker": "ld"})
        build = compile_program_machine(image, program=core, output=output / "candidate.so",
                  linker="ld", command_log=logs, parent_death_guard=True, timeout_seconds=30)
        keep(output, "BUILD_RESULT.json", build)
        report["build_returned"] = True
        native_bytes = (output / "candidate.so").read_bytes()
        keep(output, "PROOF_INTENT.json", {"timeout_ms": 45000, "profile_version": 1,
             "core_sha256": core.sha256, "object_sha256": hashlib.sha256(image.object_bytes).hexdigest(),
             "image_sha256": hashlib.sha256(native_bytes).hexdigest()})
        proof = validate_safe_core_artifact(core, image.object_bytes, native_bytes,
                   timeout_ms=45000, query_directory=output / "queries", profile_version=1)
        keep(output, "PROOF_RESULT.json", proof)
        report["proof_returned"] = True
        require(proof["ok"] is True and proof["complete"] is True, "complete independent proof required")
        require([(row["name"], row["result"]) for row in proof["obligations"]] == OBLIGATIONS,
                "all five original obligations must pass")
        fn = core.as_dict()["functions"][0]
        signatures = {fn["name"]: {"params": [p["type"] for p in fn["params"]], "returns": fn["returns"]}}
        for index, case in enumerate(workload["cases"]):
            keep(output, f"CASE_{index:02d}_INTENT.json", {"case": case, "timeout_ms": 2000,
                 "memory_bytes": 512 << 20, "warmup": 0, "repetitions": 1,
                 "image_sha256": hashlib.sha256(native_bytes).hexdigest()})
            report["native_runner_entries"] += 1
            observed = run_native_batch(native_bytes, signatures, [case], warmup=0, repetitions=1,
                         timeout_ms=2000, memory_bytes=512 << 20)
            keep(output, f"CASE_{index:02d}_RESULT.json", observed)
            require(observed["termination_confirmed"] is True and observed["started"] is True,
                    "original native child must reach a confirmed terminal state")
            report["native_children_started_confirmed"] += 1
            expected = case["expected"]
            require(observed["status"] == expected["status"], "native status differs from frozen case")
            if expected["status"] == "returned":
                detail = observed["report"]
                require(detail["complete"] is True and detail["measured_calls"] == 1,
                        "one complete native call required")
                row = detail["observations"][0]
                require(row["mismatch"] is False and row["values"] == expected["values"],
                        "native value differs from frozen case")
            else:
                require(observed["returncode"] == -signal.SIGABRT, "overflow must abort")
            report["cases_completed"] += 1
        report["status"] = "PASS"
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
        report["status"] = "FAILED_OR_INCOMPLETE"
        if getattr(error, "validation", None) is not None:
            try:
                keep(output, "PARTIAL_PROOF.original.json", error.validation)
            except BaseException as retention_error:
                report["secondary_failures"].append({"stage": "partial_proof", "type": type(retention_error).__name__,
                                                     "message": str(retention_error)})
    finally:
        deadline_phase = "original 20-second final-retention grace"
        signal.alarm(20)
        try:
            keep(output, "BUILD_COMMANDS.original.json", logs)
            if before is not None:
                after = snapshot(compiler)
                keep(output, "SOURCE_AFTER.json", {"files": after,
                    "head": git(compiler, "rev-parse", "HEAD"),
                    "tracked_status": git(compiler, "status", "--porcelain", "--untracked-files=no")})
                require(after == before and git(compiler, "rev-parse", "HEAD") == COMPILER_HEAD
                        and git(compiler, "status", "--porcelain", "--untracked-files=no") == "",
                        "compiler source changed during qualification")
        except BaseException as error:
            report["secondary_failures"].append({"stage": "final_retention", "type": type(error).__name__,
                                                 "message": str(error)})
            report["status"] = "FAILED_OR_INCOMPLETE"
        report["elapsed_ns"] = time.monotonic_ns() - started
        keep(output, "RESULT.json", report)
        signal.alarm(0)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
