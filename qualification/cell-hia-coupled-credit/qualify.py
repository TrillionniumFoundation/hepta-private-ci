"""Native fixed-point approximation of a smooth two-cell sensitivity recurrence."""

import argparse
from collections import Counter
import ctypes
from datetime import datetime, timezone
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
Q, LIMIT, SIZE = 1 << 24, 8 << 24, 112
MAGIC = int.from_bytes(b"HICC24V1", "little")
COMPILER = "1f42d962952a9ab76ac9d09be453d074e587b7fb"
REFERENCE_COMMIT = "616e2c1794badfeca74f1a612eef00a3b04f12ad"
REFERENCE_PATH = "qualification/cell-coupled-credit/coupled_credit.py"
REFERENCE_SHA256 = "fafb93696f52802eb944606bbc3cd4fb039a99e12f17330709cb8854f6952355"
MATRIX = [[F(1, 2), F(3, 8)], [F(-3, 8), F(1, 2)]]
FAMILIES = ("impulse_first", "impulse_second", "constant_opposed", "quarter_turn")
PARAMETERS = ((Q, 0), (0, Q), (Q, -Q))
SOURCE_FILES = ("coupled_q24.hepta", "qualify.py", "PROTOCOL.json", "README.md")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          env=dict(os.environ, GIT_NO_LAZY_FETCH="1"), timeout=30).stdout


def frame(theta=(0, 0), x=(0, 0), state=(0, 0, 0, 0, 0, 0)):
    return struct.pack("<4Q10q", MAGIC, 1, 0, 0, *theta, *x, *state)


def oracle(raw):
    """Independent Fraction step on the supplied quantized state, rounded once."""
    if len(raw) != SIZE or struct.unpack_from("<4Q", raw) != (MAGIC, 1, 0, 0):
        return None
    fields = struct.unpack_from("<10q", raw, 32)
    if any(abs(value) > (Q if i < 4 else LIMIT) for i, value in enumerate(fields)):
        return None
    t0, t1, x0, x1, h0, h1, s00, s01, s10, s11 = [F(v, Q) for v in fields]
    real = [h0 / 2 + 3 * h1 / 8 + t0 * x0, -3 * h0 / 8 + h1 / 2 + t1 * x1,
            s00 / 2 + 3 * s10 / 8 + x0, s01 / 2 + 3 * s11 / 8,
            -3 * s00 / 8 + s10 / 2, -3 * s01 / 8 + s11 / 2 + x1]
    accumulators = [value * Q * Q for value in real]
    require(all(value.denominator == 1 and abs(value) <= 1 << 51 for value in accumulators),
            "oracle Q48 accumulator bound")
    require(all(abs(value) <= 8 for value in real), "oracle real output bound")
    rounded = [round(value * Q) for value in real]
    require(all(abs(value) <= LIMIT for value in rounded), "oracle output bound")
    local_errors = [abs(F(value, Q) - exact) for value, exact in zip(rounded, real)]
    require(all(error <= F(1, 2 * Q) for error in local_errors), "oracle RNE error bound")
    expected = bytearray(raw)
    struct.pack_into("<6q", expected, 64, *rounded)
    return bytes(expected), rounded, real, local_errors, list(map(int, accumulators))


def numeric_cases():
    yield "zero", frame(), False
    for coordinate in range(6):
        for value in list(range(-8, 0)) + list(range(1, 9)):
            state = [0] * 6
            state[coordinate] = value
            yield f"signed-round:{coordinate}:{value}", frame(state=state), False
    cancel = (3 * Q, -4 * Q, 3 * Q, 3 * Q, -4 * Q, -4 * Q)
    for value in (-Q // 2 - 1, -Q // 2, -Q // 2 + 1, 0, Q // 2 - 1, Q // 2, Q // 2 + 1):
        yield f"cancel:{value}", frame(theta=(1, 0), x=(value, 0), state=cancel), False
    for first, second in itertools.product((-1, 1), repeat=2):
        state = (first * LIMIT, second * LIMIT, first * LIMIT, first * LIMIT, second * LIMIT, second * LIMIT)
        yield f"closed-bound:{first}:{second}", frame((Q, Q), (first * Q, second * Q), state), False
    valid = frame((Q, 0), (0, 0), (Q, 0, Q, 0, 0, Q))
    for index, raw in enumerate((b"", valid[:-1], valid + b"x")):
        yield f"bad-length:{index}", raw, True
    for offset, value in ((0, 0), (8, 0), (8, 2), (16, 1), (24, 2**64 - 1)):
        raw = bytearray(valid)
        struct.pack_into("<Q", raw, offset, value)
        yield f"bad-header:{offset}:{value}", bytes(raw), True
    for coordinate in range(10):
        bound = Q if coordinate < 4 else LIMIT
        for value in (-bound - 1, bound + 1, -(1 << 63), (1 << 63) - 1):
            raw = bytearray(valid)
            struct.pack_into("<q", raw, 32 + 8 * coordinate, value)
            yield f"bad-input:{coordinate}:{value}", bytes(raw), True


def development_cases():
    raw = frame((Q, 0), (0, 0), (Q, 0, Q, 0, 0, Q))
    yield "development:coupled-second-step", raw, False
    late = bytearray(raw)
    struct.pack_into("<q", late, 104, LIMIT + 1)
    yield "development:late-final-sensitivity-rejection", bytes(late), True


def source_identity():
    return {name: sha((HERE / name).read_bytes()) for name in SOURCE_FILES}


def frozen_reference(repo):
    path = repo / REFERENCE_PATH
    require(sha(path.read_bytes()) == REFERENCE_SHA256, "local Fraction reference differs")
    require(sha(git(repo, "show", REFERENCE_COMMIT + ":" + REFERENCE_PATH)) == REFERENCE_SHA256,
            "committed Fraction reference differs")
    spec = importlib.util.spec_from_file_location("frozen_coupled_credit_reference", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_freeze(repo, commit, expected):
    path = HERE / "FREEZE.json"
    require(sha(path.read_bytes()) == expected, "freeze manifest digest differs")
    freeze = json.loads(path.read_text())
    require(freeze["files"] == source_identity(), "frozen sources differ")
    resolved = git(repo, "rev-parse", "--verify", commit + "^{commit}").decode().strip()
    for name, digest in {**freeze["files"], "FREEZE.json": expected}.items():
        relative = (HERE / name).relative_to(repo).as_posix()
        require(sha(git(repo, "show", resolved + ":" + relative)) == digest, "frozen commit differs: " + name)
    return resolved


def compiler_identity(root):
    modules = {Path(module.__file__).resolve() for name, module in sys.modules.items()
               if (name == "hepta" or name.startswith("hepta.")) and getattr(module, "__file__", None)}
    require(all(path.is_relative_to(root) for path in modules), "compiler module root differs")
    identities = {}
    for path in sorted(modules):
        relative = path.relative_to(root).as_posix()
        actual = sha(path.read_bytes())
        require(actual == sha(git(root, "show", COMPILER + ":" + relative)),
                "loaded compiler module differs from pinned blob: " + relative)
        identities[relative] = actual
    return identities


def build_native(root, output, report):
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64 required")
    require(git(root, "rev-parse", "HEAD").decode().strip() == COMPILER, "compiler pin differs")
    require(not git(root, "status", "--porcelain", "--untracked-files=no"), "dirty compiler")
    require(not any(key.startswith("HEPTA_HIA_") for key in os.environ), "inherited compiler helper selection")
    linker = Path(shutil.which("ld") or "")
    require(linker.is_file(), "GNU ld required")
    report["host"] = {"python": sys.version, "platform": platform.platform(),
        "python_executable_sha256": sha(Path(sys.executable).resolve().read_bytes()),
        "linker_path": str(linker), "linker_sha256": sha(linker.read_bytes())}
    sys.path.insert(0, str(root))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    from hepta.hia_program import verify_program
    program = assemble_program((HERE / "coupled_q24.hepta").read_bytes())
    require(verify_program(program).canonical_bytes == program.canonical_bytes, "Core validation changed bytes")
    (output / "coupled.core.json").write_bytes(program.canonical_bytes)
    report["core_sha256"] = sha(program.canonical_bytes)
    report["builds"] = {}
    for kind, suffix in (("object", "o"), ("shared", "so")):
        report["builds"][kind] = build_core(program, output / ("coupled." + suffix), backend="native",
            kind=kind, foreign_buffer_exports=(("cell_coupled_step", SIZE),))
    report["compiler_module_sha256"] = compiler_identity(root)
    report["compiler_modules_verified_against_pinned_blobs"] = True
    library = ctypes.CDLL(str(output / "coupled.so"))
    function = library.cell_coupled_step
    function.argtypes, function.restype = [ctypes.c_void_p, ctypes.c_uint64], ctypes.c_uint64
    return library, function


def run(args):
    repo = Path(git(HERE, "rev-parse", "--show-toplevel").decode().strip())
    require(args.run_name.replace("_", "").isalnum(), "run name must be alphanumeric with underscores")
    output = HERE / "evidence" / args.run_name
    resolved = verify_freeze(repo, args.freeze_commit, args.freeze_sha256) if args.command == "execute" else None
    output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    report = {"schema": "hepta.cell.hia_coupled_credit.execution.v1", "status": "STARTED",
        "mode": args.command, "host_clock_started_utc": datetime.now(timezone.utc).isoformat(),
        "freeze_commit": resolved, "freeze_sha256": getattr(args, "freeze_sha256", None),
        "source_sha256": source_identity(), "compiler_commit": COMPILER,
        "reference_commit": REFERENCE_COMMIT, "reference_source_sha256": REFERENCE_SHA256,
        "remote_publication_verified_by_runner": False, "native_calls_started": 0, "native_calls_completed": 0,
        "counts": {"numeric_cases": 0, "trajectory_steps": 0, "trajectories": 0, "accepted": 0, "rejected": 0},
        "claims": {"native_hia_step": False, "smooth_sensitivity_approximation": True,
            "derivative_of_rounded_program": False, "BPTT": False, "production_owner": False, "RSI": False}}
    raw_hash, reference_cost = hashlib.sha256(), Counter()
    max_error, max_local_error, max_accumulator = F(0), F(0), 0
    corpus_path = output / "STEPS.jsonl.gz"
    root = args.hepta_root.resolve()
    try:
        write_json(output / "REPORT.json", report)
        sys.dont_write_bytecode = True
        sys.pycache_prefix = str(output / "unused-cold-cache")
        reference = frozen_reference(repo)
        library, function = build_native(root, output, report)
        write_json(output / "REPORT.json", report)
        with corpus_path.open("xb") as compressed, gzip.GzipFile(filename="", mode="wb", fileobj=compressed, mtime=0) as records:
            def check(raw, label, reject=False, extra=None):
                nonlocal max_local_error, max_accumulator
                expected = oracle(raw)
                require((expected is None) == reject, "case validity differs: " + label)
                expected_status = (1 << 32 if len(raw) > SIZE else 1) if reject else 0
                calls = []
                for _ in range(2):
                    owned = ctypes.create_string_buffer(b"A" + raw + b"Z")
                    report["native_calls_started"] += 1
                    status = int(function(ctypes.addressof(owned) + 1, len(raw)))
                    report["native_calls_completed"] += 1
                    calls.append({"status": status, "output_hex": owned.raw[1:1 + len(raw)].hex(),
                        "canaries_intact": owned.raw[:1] == b"A" and owned.raw[-2:-1] == b"Z"})
                row = {"case": label, "input_hex": raw.hex(), "expected_rejection": reject,
                    "expected_status": expected_status,
                    "expected_output_hex": (raw if reject else expected[0]).hex(), "calls": calls, "trajectory": extra,
                    "one_step_exact_values": None if reject else list(map(str, expected[2])),
                    "one_step_rounding_errors": None if reject else list(map(str, expected[3])),
                    "q48_accumulators": None if reject else expected[4]}
                encoded = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
                records.write(encoded)
                records.flush()
                raw_hash.update(encoded)
                require(calls[0] == calls[1], "replay differs: " + label)
                require(all(call["canaries_intact"] for call in calls), "adjacent canary differs: " + label)
                require(calls[0]["output_hex"] == row["expected_output_hex"], "native bytes differ: " + label)
                require(calls[0]["status"] == expected_status, "native status differs: " + label)
                report["counts"]["rejected" if reject else "accepted"] += 1
                if reject:
                    return None
                max_local_error = max(max_local_error, *expected[3])
                max_accumulator = max(max_accumulator, *(abs(value) for value in expected[4]))
                return list(struct.unpack_from("<6q", bytes.fromhex(calls[0]["output_hex"]), 64))

            for label, raw, reject in development_cases() if args.command == "development" else numeric_cases():
                check(raw, label, reject)
                report["counts"]["numeric_cases"] += 1
            if args.command == "execute":
                for family, horizon, theta in itertools.product(FAMILIES, range(1, 33), PARAMETERS):
                    sequence = reference.inputs(family, horizon)
                    state = [0] * 6
                    trajectory_id = report["counts"]["trajectories"]
                    for step in range(1, horizon + 1):
                        real_h, real_s, _, _, _ = reference.coupled(MATRIX, [F(v, Q) for v in theta], sequence[:step], reference_cost)
                        exact = real_h + real_s[0] + real_s[1]
                        raw = frame(theta, [int(value * Q) for value in sequence[step - 1]], state)
                        predicted = oracle(raw)[1]
                        errors = [abs(F(value, Q) - real) for value, real in zip(predicted, exact)]
                        bound = 4 * (1 - F(7, 8) ** step) / Q
                        extra = {"trajectory_id": trajectory_id, "family": family, "horizon": horizon,
                            "step": step, "theta_q24": theta, "smooth_exact_state_and_sensitivity": list(map(str, exact)),
                            "global_absolute_errors": list(map(str, errors)), "global_error_bound": str(bound)}
                        state = check(raw, f"trajectory:{trajectory_id}:step:{step}", extra=extra)
                        require(all(error <= bound for error in errors), "global rounding bound failed")
                        require(all(abs(value) <= 8 for value in exact), "smooth state/sensitivity bound failed")
                        require(all(abs(value) <= LIMIT for value in state), "state/sensitivity bound failed")
                        max_error = max(max_error, *errors)
                        report["counts"]["trajectory_steps"] += 1
                    report["counts"]["trajectories"] += 1
        expected_counts = (156, 6336, 384, 12984) if args.command == "execute" else (2, 0, 0, 4)
        actual = tuple(report["counts"][key] for key in ("numeric_cases", "trajectory_steps", "trajectories")) + (report["native_calls_completed"],)
        require(actual == expected_counts, "frozen execution counts differ")
        require(report["native_calls_started"] == report["native_calls_completed"], "incomplete native call")
        require(source_identity() == report["source_sha256"], "source changed during execution")
        require(git(root, "rev-parse", "HEAD").decode().strip() == COMPILER and
                not git(root, "status", "--porcelain", "--untracked-files=no"), "compiler changed during execution")
        require(compiler_identity(root) == report["compiler_module_sha256"], "loaded compiler modules changed")
        for receipt in report["builds"].values():
            require(sha(Path(receipt["output"]).read_bytes()) == receipt["artifact_sha256"], "native artifact changed")
        report["status"] = "PASS_DEVELOPMENT_TWO_CASES" if args.command == "development" else "PASS_FINITE_NATIVE_COUPLED_RECURRENCE"
        report["claims"]["native_hia_step"] = True
    except BaseException as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        report.update(wall_seconds=time.perf_counter() - wall, process_cpu_seconds=time.process_time() - cpu,
            host_clock_finished_utc=datetime.now(timezone.utc).isoformat(), reference_operation_counts=reference_cost,
            maximum_global_absolute_error=str(max_error), maximum_global_error_q24_units=str(max_error * Q),
            maximum_local_rounding_error=str(max_local_error), maximum_absolute_q48_accumulator=max_accumulator,
            raw_steps_sha256=raw_hash.hexdigest())
        if corpus_path.exists():
            report["compressed_steps_sha256"] = sha(corpus_path.read_bytes())
        write_json(output / "REPORT.json", report)
        print(json.dumps({key: report[key] for key in ("status", "counts", "native_calls_completed", "maximum_global_error_q24_units")}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("development", "execute"):
        child = sub.add_parser(command)
        child.add_argument("--hepta-root", required=True, type=Path)
        child.add_argument("--run-name", required=True)
        if command == "execute":
            child.add_argument("--freeze-commit", required=True)
            child.add_argument("--freeze-sha256", required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
