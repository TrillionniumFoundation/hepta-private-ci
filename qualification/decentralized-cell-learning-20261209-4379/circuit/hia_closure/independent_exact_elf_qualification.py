#!/usr/bin/env python3
"""Standalone retained-byte research qualification; never a HIA service receipt."""
from __future__ import annotations

import argparse
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback
import zipfile

PINS = {
    "core.json": "a0c49d8495534e9debb710fee188b7d4909de543aa35a7ac9b4c5d29f3cfceca",
    "row_gain.o": "00258c7ca45982b3fc2b760898ecf1733394e28914547291ce72c5636a9ff4c7",
    "row_gain.so": "fe382a1a0296779b2e2110aa10ce5c68cddca3ffef33b324ebbae5312a97853a",
    "workload.json": "0c1cf3e40616719491a46119334144b1c6411cb551aa60ea40359c26e65c2294",
}
WHEEL_PIN = "7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e"
CHECKER_PIN = "e5b5bc6d495a42b9373270c28b6969e0223c622091220780aa14a2fa5a0e6ba5"
OBLIGATIONS = [
    ("caller_contract_nonvacuous", "sat"),
    ("machine_memory_access_bounds", "unsat"),
    ("sysv_stack_alignment_and_preservation", "unsat"),
    ("all_inputs_reach_a_terminal_model_outcome", "unsat"),
    ("core_to_final_image_return_abort_and_caller_bytes", "unsat"),
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def save(path, value):
    write_new(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def inputs(root):
    values = {}
    for name, digest in PINS.items():
        path = root / name
        require(path.is_file() and not path.is_symlink(), "regular input required: " + name)
        data = path.read_bytes()
        require(sha256(data).hexdigest() == digest, "input identity changed: " + name)
        values[name] = data
    return values


def native(root):
    require(platform.machine() == "x86_64", "x86_64 host required")
    data = inputs(root)
    work = json.loads(data["workload.json"])
    require(work["schema"] == "hepta.hia.agent.workload.v1", "workload schema")
    require(work["repetitions"] == 1 and work["warmup_iterations"] == 0, "repetition policy")
    require(len(work["cases"]) == 35, "frozen case count")
    lib = ctypes.CDLL(str((root / "row_gain.so").resolve()), mode=os.RTLD_NOW | os.RTLD_LOCAL)
    function = lib.row_gain
    function.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint8]
    function.restype = ctypes.c_uint8
    rows = []
    for index, case in enumerate(work["cases"]):
        args = case["arguments"]
        require(case["function"] == "row_gain" and len(args) == 3, "unreviewed call")
        require(all(type(x) is int for x in args), "ABI argument type")
        require(0 <= args[0] < 2**32 and 0 <= args[1] < 2**32 and 0 <= args[2] < 2**8,
                "argument outside exact ABI domain")
        observed = int(function(*args))
        good = case["expected"] == {"status": "returned", "values": [observed]}
        rows.append(dict(index=index, arguments=args, observed=observed,
                         expected=case["expected"], passed=good))
    inputs(root)
    result = dict(cases=rows, passed=sum(x["passed"] for x in rows), total=35,
                  native_execution_observed=True, unseen_semantic_evaluation=False,
                  performance_comparison=False, input_sha256=PINS)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["passed"] == 35 else 3


def qualify(args):
    out = Path(args.output).absolute()
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    result = dict(schema="hepta.research.standalone-native-qualification.v1",
                  status="started", registered_hia_service_receipt=False,
                  required_service_claims_preserved=True, service_objective_satisfied=False,
                  production_adoption=False, global_dependencies_modified=False,
                  program_recompiled=False, source_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    started = time.monotonic()
    try:
        original = Path(args.input_dir).resolve(strict=True)
        data = inputs(original)
        for name, value in data.items():
            write_new(out / name, value)
        private = Path(args.private_z3).resolve(strict=True)
        wheel = private / "z3_solver.whl"
        require(sha256(wheel.read_bytes()).hexdigest() == WHEEL_PIN, "pinned wheel mismatch")
        package = private / "package"
        with zipfile.ZipFile(wheel) as archive:
            for member in archive.namelist():
                if member.startswith("z3/") and not member.endswith("/"):
                    require((package / member).read_bytes() == archive.read(member),
                            "private package differs from official wheel: " + member)
        installed = Path(args.installed_hepta).resolve(strict=True)
        checker_path = installed / "hepta" / "hia_safe_core.py"
        require(sha256(checker_path.read_bytes()).hexdigest() == CHECKER_PIN, "checker changed")
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(installed))
        sys.path.insert(0, str(package))
        import z3
        require(z3.get_version_string() == "4.15.4", "solver version")
        function = z3.z3core.Z3_get_version.__defaults__[0].f
        libraries = [item for item in function._objects.values() if hasattr(item, "_name")]
        require(len(libraries) == 1, "ambiguous solver library")
        loaded = Path(libraries[0]._name).resolve(strict=True)
        require(loaded == (package / "z3/lib/libz3.so").resolve(strict=True), "nonprivate solver")
        import hepta.hia_safe_core as checker
        require(Path(checker.__file__).resolve() == checker_path.resolve(), "wrong checker loaded")
        proof = checker.validate_safe_core_artifact(
            json.loads(data["core.json"]), data["row_gain.o"], data["row_gain.so"],
            foreign_buffer_exports=(), timeout_ms=30000, query_directory=out / "queries")
        save(out / "INDEPENDENT_REFINEMENT.json", proof)
        require(proof["ok"] and proof["complete"] and proof["status"] == "smt_validated",
                "proof did not complete")
        require(proof["validation_mode"] == "independent_supplied_bytes", "proof mode")
        require([(row["name"], row["result"]) for row in proof["obligations"]] == OBLIGATIONS,
                "missing proof obligations")
        require(proof["checker"]["producer_reemission_used"] is False, "producer reused")
        result["independent_refinement_passed"] = True
        result["solver_identity"] = proof["solver"]
        # Native loading is confined to a separately supervised process after proof.
        child = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()),
                                "--native-child", str(out)],
                               capture_output=True, timeout=15, check=False)
        write_new(out / "NATIVE_STDOUT.json", child.stdout)
        write_new(out / "NATIVE_STDERR.txt", child.stderr)
        result["native_child_exit_code"] = child.returncode
        require(child.returncode == 0, "native child failed")
        observed = json.loads(child.stdout)
        require(observed["passed"] == observed["total"] == 35, "workload mismatch")
        inputs(out)
        result["status"] = "standalone_refinement_and_frozen_execution_passed"
        result["frozen_native_cases_passed"] = 35
        code = 0
    except Exception as exc:
        result["status"] = "failed"
        result["error"] = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
        if getattr(exc, "validation", None) is not None:
            result["incomplete_validation"] = exc.validation
        if getattr(exc, "counterexample", None) is not None:
            result["counterexample"] = exc.counterexample
        code = 2
    result["elapsed_seconds"] = time.monotonic() - started
    result["input_sha256"] = PINS
    save(out / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True))
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-child")
    parser.add_argument("--input-dir")
    parser.add_argument("--output")
    parser.add_argument("--private-z3")
    parser.add_argument("--installed-hepta")
    args = parser.parse_args()
    if args.native_child:
        return native(Path(args.native_child).resolve(strict=True))
    require(all((args.input_dir, args.output, args.private_z3, args.installed_hepta)), "all paths required")
    return qualify(args)


if __name__ == "__main__":
    sys.exit(main())
