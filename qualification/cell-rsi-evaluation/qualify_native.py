"""Run the HIA comparison kernel on Linux x86-64; synthetic qualification only.

The compiler is a pinned, clean Python-hosted Hepta checkout. GNU ld links the
directly emitted ELF object. No C/Rust/LLVM compiler or external assembler is
used for code generation. This does not qualify the whole language or RSI.
"""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import random
import shutil
import signal
import subprocess
import sys

PINNED_TOOLCHAIN = "e63949fb5030ad5f916a6626dc0ed84a0c02c94c"
HERE = Path(__file__).resolve().parent


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def source_hashes():
    return {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
            for name in ("editor_delta.hepta", "evaluate.py", "test_evaluate.py", "qualify_native.py")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--toolchain", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        parser.error("this execution profile requires Linux x86-64")
    linker = shutil.which("ld")
    if not linker:
        parser.error("GNU ld is required")
    toolchain = args.toolchain.resolve()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=toolchain, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=toolchain, text=True)
    if revision != PINNED_TOOLCHAIN or dirty:
        parser.error("pinned clean Hepta toolchain required")
    before = source_hashes()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(toolchain))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import execute_program
    from hepta.hia_program_native import build_program_machine
    from evaluate import SCALE, confidence_gate, evaluate, paired_delta
    from test_evaluate import fixture

    program = assemble_program((HERE / "editor_delta.hepta").read_bytes())
    (output / "editor_delta.core.json").write_bytes(program.canonical_bytes)
    write_json(output / "ADMISSION.json", program.report())
    commands = []
    binary = output / "editor_delta.so"
    build = build_program_machine(program, binary, kind="shared", linker=linker, command_log=commands)
    write_json(output / "BUILD.json", build)
    write_json(output / "LINK_COMMANDS.json", commands)
    if build["toolchain"]["mode"] != "gnu-ld":
        raise AssertionError("unexpected toolchain mode")
    if any(Path(command["argv"][0]).resolve() != Path(linker).resolve() for command in commands):
        raise AssertionError("unexpected external code-generation command")
    library = ctypes.CDLL(str(binary))
    library.paired_delta.argtypes = [ctypes.c_int64] * 2
    library.paired_delta.restype = ctypes.c_int64
    library.crossed_sum.argtypes = [ctypes.c_int64] * 4
    library.crossed_sum.restype = ctypes.c_int64
    library.confidence_gate.argtypes = [ctypes.c_int64] * 3
    library.confidence_gate.restype = ctypes.c_bool
    rng = random.Random(20261213)
    pairs = [(0, 0), (0, SCALE), (SCALE, 0), (SCALE, SCALE)]
    pairs += [(rng.randrange(SCALE + 1), rng.randrange(SCALE + 1)) for _ in range(2048)]
    for base, evolved in pairs:
        if library.paired_delta(base, evolved) != paired_delta(base, evolved):
            raise AssertionError("native paired delta mismatch")
    crossed = [tuple(rng.randrange(SCALE + 1) for _ in range(4)) for _ in range(1024)]
    for base0, evolved0, base1, evolved1 in crossed:
        expected = (evolved0 - base0) + (evolved1 - base1)
        if library.crossed_sum(base0, evolved0, base1, evolved1) != expected:
            raise AssertionError("native editor main effect mismatch")
    boundaries = [(150, 3, 50), (151, 3, 50), (149, 3, 50), (-1, 1, 0), (1, 1, 0),
                  (16384 * SCALE, 16384, SCALE), (0, 16384, 16 * SCALE)]
    for case in boundaries:
        if library.confidence_gate(*case) is not confidence_gate(*case):
            raise AssertionError("native strict threshold mismatch")
    for case in pairs[:36]:
        if execute_program(program, "paired_delta", list(case))["result"] != library.paired_delta(*case):
            raise AssertionError("independent VM/native delta mismatch")
    for case in boundaries:
        if execute_program(program, "confidence_gate", list(case))["result"] is not library.confidence_gate(*case):
            raise AssertionError("independent VM/native gate mismatch")
    invalid = [("paired_delta", [-1, 0]), ("paired_delta", [0, SCALE + 1]),
               ("crossed_sum", [0, 1, 0, -1]), ("confidence_gate", [0, 0, 0]),
               ("confidence_gate", [0, 16385, 0]), ("confidence_gate", [0, 1, -1]),
               ("confidence_gate", [0, 1, 16 * SCALE + 1]),
               ("confidence_gate", [SCALE + 1, 1, 0])]
    child = """import ctypes,json,resource,sys
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
library=ctypes.CDLL(sys.argv[1])
name=sys.argv[2]; values=json.loads(sys.argv[3]); fn=getattr(library,name)
fn.argtypes=[ctypes.c_int64]*len(values)
fn.restype=ctypes.c_bool if name=='confidence_gate' else ctypes.c_int64
fn(*values)
"""
    traps = []
    for name, case in invalid:
        run = subprocess.run([sys.executable, "-B", "-c", child, str(binary), name, json.dumps(case)],
                             capture_output=True, timeout=10)
        if run.returncode != -signal.SIGABRT:
            raise AssertionError(("invalid input did not trap", name, case, run.returncode))
        traps.append({"function": name, "arguments": case, "returncode": run.returncode})
    write_json(output / "TRAPS.json", traps)
    scenarios = {}
    for name, count, effect in (("target_progress_only", 100, 0),
                                ("positive_underpowered", 100, 100000),
                                ("conditional_positive", 1000, 100000),
                                ("negative", 1000, -100000)):
        protocol, rows = fixture(count, effect)
        reference = evaluate(protocol, rows)
        actual = evaluate(protocol, rows, delta=library.paired_delta, gate=library.confidence_gate)
        if reference != actual:
            raise AssertionError("full host/native panel mismatch: " + name)
        by_cell = {(r.cluster_id, r.target_stage, r.editor_digest): r for r in rows}
        total = 0
        for cluster in protocol.cluster_ids:
            values = [by_cell[(cluster, stage, editor)].score_q
                      for stage in protocol.target_stages
                      for editor in (protocol.baseline_editor, protocol.evolved_editor)]
            total += library.crossed_sum(*values)
        if total != sum(pair[-1] for pair in reference["pairing"]):
            raise AssertionError("crossed_sum differs from equal stage host aggregation")
        scenarios[name] = {"synthetic_fixture": True, "host_native_equal": True, **actual}
    write_json(output / "SCENARIOS.json", scenarios)
    after = source_hashes()
    if before != after:
        raise AssertionError("qualification sources changed during execution")
    result = {
        "schema": "hepta.cell-editor-native-qualification.v1", "status": "PASS",
        "source_sha256": before, "toolchain_commit": revision, "toolchain_dirty": False,
        "core_sha256": program.sha256, "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "binary_bytes": binary.stat().st_size, "host": platform.platform(), "python": sys.version,
        "native_paired_cases": len(pairs), "native_crossed_cases": len(crossed),
        "native_threshold_cases": len(boundaries), "independent_vm_cases": 36 + len(boundaries),
        "native_invalid_input_traps": len(traps), "synthetic_panel_scenarios": len(scenarios),
        "direct_machine_code_executed": True, "python_hosted_compiler": True,
        "external_c_rust_llvm_codegen_used": False, "external_assembler_used": False,
        "backend_refinement_proved": False, "real_editor_training_executed": False,
        "general_rsi_demonstrated": False, "production_adoption": False,
        "note": "Fresh reconstruction qualification after transient environment reset; no lost run is relabeled.",
    }
    write_json(output / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
