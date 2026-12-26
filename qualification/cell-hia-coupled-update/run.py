"""Finite native coupled-update qualification; full execution requires a source freeze."""

import argparse
from collections import Counter
import ctypes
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
import tarfile
import time

from oracle import F, FAMILIES, LIMIT, MATRIX, PARAMETERS, Q, SIZE, TARGETS
from oracle import development_cases, encode, frame, invalid_cases, reference, require

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCES = ("terminal_update.hepta", "oracle.py", "run.py", "PROTOCOL.json", "README.md", "DERIVATION.md")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    path.write_text(json.dumps(encode(value), indent=2, sort_keys=True, allow_nan=False) + "\n")


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
        env=dict(os.environ, GIT_NO_LAZY_FETCH="1"), timeout=30).stdout


def sources():
    return {name: sha((HERE / name).read_bytes()) for name in SOURCES}


def dependencies(protocol):
    path = HERE.parent / "cell-hia-coupled-credit/qualify.py"
    require(path.read_bytes() == git(REPO, "show", protocol["recurrence_source_commit"] + ":" + path.relative_to(REPO).as_posix()), "previous qualification source changed")
    spec = importlib.util.spec_from_file_location("frozen_coupled_qualification", path)
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    previous.verify_freeze(REPO, protocol["recurrence_source_commit"], protocol["recurrence_freeze_sha256"])
    return previous, previous.frozen_reference(REPO)


def freeze(args):
    path = HERE / "FREEZE.json"
    require(sha(path.read_bytes()) == args.freeze_sha256, "freeze digest differs")
    require(json.loads(path.read_text())["files"] == sources(), "frozen source differs")
    commit = git(REPO, "rev-parse", "--verify", args.source_commit + "^{commit}").decode().strip()
    for name, expected in {**sources(), "FREEZE.json": args.freeze_sha256}.items():
        require(sha(git(REPO, "show", commit + ":" + (HERE / name).relative_to(REPO).as_posix())) == expected, "published frozen file differs: " + name)
    return commit


def load_function(path, entry):
    library = ctypes.CDLL(str(path))
    function = getattr(library, entry)
    function.argtypes, function.restype = [ctypes.c_void_p, ctypes.c_uint64], ctypes.c_uint64
    return library, function


def build_and_load(compiler, output, protocol, previous, report):
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64 required")
    require(git(compiler, "rev-parse", "HEAD").decode().strip() == protocol["compiler_commit"], "compiler pin differs")
    require(not git(compiler, "status", "--porcelain", "--untracked-files=no"), "dirty compiler")
    require(not any(key.startswith("HEPTA_HIA_") for key in os.environ), "inherited compiler selection")
    linker = Path(shutil.which("ld") or "")
    require(linker.is_file(), "linker missing")
    report["host"] = {"python": sys.version, "platform": platform.platform(), "python_sha256": sha(Path(sys.executable).resolve().read_bytes()), "linker_sha256": sha(linker.read_bytes())}
    archive = HERE.parent / "cell-hia-coupled-credit/EVIDENCE.tar.gz"
    require(sha(archive.read_bytes()) == protocol["recurrence_archive_sha256"], "recurrence archive differs")
    with tarfile.open(archive, "r:gz") as stream:
        for name, key in (("coupled.so", "recurrence_elf_sha256"), ("coupled.core.json", "recurrence_core_sha256")):
            data = stream.extractfile("evidence/formal_03/" + name).read()
            require(sha(data) == protocol[key], "recurrence member differs")
            (output / name).write_bytes(data)
    sys.path.insert(0, str(compiler))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    from hepta.hia_program import verify_program
    program = assemble_program((HERE / "terminal_update.hepta").read_bytes())
    require(verify_program(program).canonical_bytes == program.canonical_bytes, "Core changed during validation")
    (output / "update.core.json").write_bytes(program.canonical_bytes)
    report["core_sha256"] = sha(program.canonical_bytes)
    report["builds"] = {kind: build_core(program, output / ("update." + suffix), backend="native", kind=kind,
        foreign_buffer_exports=(("cell_coupled_terminal_update", SIZE),)) for kind, suffix in (("object", "o"), ("shared", "so"))}
    report["compiler_modules"] = previous.compiler_identity(compiler)
    report["recurrence_artifact_reused"] = True
    return load_function(output / "coupled.so", "cell_coupled_step"), load_function(output / "update.so", "cell_coupled_terminal_update")


def run(args):
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    committed = freeze(args) if args.command == "execute" else None
    require(args.run_name.replace("_", "").isalnum(), "invalid run name")
    output = HERE / "evidence" / args.run_name
    output.mkdir(parents=True, exist_ok=False)
    counts, reference_counts = Counter(), Counter()
    report = {"schema": "hepta.cell.hia_coupled_update.execution.v1", "status": "STARTED",
        "mode": args.command, "source_commit": committed, "source_sha256": sources(), "protocol": protocol,
        "native_calls_started": 0, "native_calls_completed": 0, "counts": counts,
        "remote_publication_verified_by_runner": False,
        "claims": {"arithmetic_candidate_only": True, "conditional_smooth_descent": True,
            "rounded_descent_guaranteed": False, "adoption": False, "RSI": False}}
    wall, cpu, raw_hash = time.perf_counter(), time.process_time(), hashlib.sha256()
    raw_path = output / "RAW.jsonl.gz"
    compiler = args.compiler_root.resolve()
    try:
        write(output / "REPORT.json", report)
        (output / "source").mkdir()
        for name in SOURCES:
            (output / "source" / name).write_bytes((HERE / name).read_bytes())
        sys.dont_write_bytecode = True
        sys.pycache_prefix = str(output / "unused-cold-cache")
        previous, smooth = dependencies(protocol)
        recurrence_pair, terminal_pair = build_and_load(compiler, output, protocol, previous, report)
        recurrence, terminal = recurrence_pair[1], terminal_pair[1]
        with raw_path.open("xb") as disk, gzip.GzipFile(filename="", mode="wb", fileobj=disk, mtime=0) as records:
            def record(value):
                data = (json.dumps(encode(value), sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
                records.write(data)
                records.flush()
                raw_hash.update(data)

            def invoke(function, raw, expected, status, kind, label, repeats):
                calls = []
                for _ in range(repeats):
                    owned = ctypes.create_string_buffer(b"A" + raw + b"Z")
                    report["native_calls_started"] += 1
                    record({"kind": "native_call_started", "ordinal": report["native_calls_started"],
                        "phase": kind, "case": label, "input_hex": raw.hex(), "expected_status": status})
                    result = int(function(ctypes.addressof(owned) + 1, len(raw)))
                    report["native_calls_completed"] += 1
                    counts[kind + "_calls"] += 1
                    calls.append({"status": result, "output_hex": owned.raw[1:1 + len(raw)].hex(),
                        "canaries_intact": owned.raw[:1] == b"A" and owned.raw[-2:-1] == b"Z"})
                    record({"kind": "native_call_completed", "ordinal": report["native_calls_completed"],
                        "phase": kind, "case": label, **calls[-1]})
                record({"kind": kind, "case": label, "input_hex": raw.hex(), "expected_output_hex": expected.hex(),
                        "expected_status": status, "calls": calls})
                require(all(call == calls[0] for call in calls), "terminal replay differs")
                require(calls[0]["status"] == status and calls[0]["canaries_intact"] and calls[0]["output_hex"] == expected.hex(), "native status/bytes/canary mismatch: " + label)
                return bytes.fromhex(calls[0]["output_hex"])

            def forward(theta, sequence, phase, label):
                state = [0] * 6
                for index, x in enumerate(sequence):
                    raw = previous.frame(theta, [int(value * Q) for value in x], state)
                    expected = previous.oracle(raw)
                    actual = invoke(recurrence, raw, expected[0], 0, phase + "_recurrence", label + ":" + str(index), 1)
                    state = list(struct.unpack_from("<6q", actual, 64))
                return state

            def prepare(family, horizon, theta, label):
                sequence = smooth.inputs(family, horizon)
                state = forward(theta, sequence, "source", label)
                h, sensitivity, _, _, _ = smooth.coupled(MATRIX, [F(v, Q) for v in theta], sequence, reference_counts)
                exact = h + sensitivity[0] + sensitivity[1]
                bound = 4 * (1 - F(7, 8) ** horizon) / Q
                require(all(abs(F(a, Q) - b) <= bound for a, b in zip(state, exact)), "source recurrence error bound failed")
                return sequence, state, exact

            def case(theta, target, sequence, state, exact, label, expected_reason="unspecified"):
                raw = frame(theta, target, state, len(sequence))
                if expected_reason is None:
                    invalid = bytearray(raw)
                    struct.pack_into("<q", invalid, 104, LIMIT + 1)
                    raw = bytes(invalid)
                oracle = reference(raw)
                status = 0 if oracle else (1 << 32 if len(raw) > SIZE else 1)
                actual = invoke(terminal, raw, oracle[0] if oracle else raw, status, "terminal", label, 2)
                counts["cases"] += 1
                if oracle is None:
                    counts["invalid"] += 1
                    return
                info = oracle[1]
                if expected_reason != "unspecified":
                    require(info["reason"] == expected_reason, "development reason differs")
                error = exact[1] - F(target, Q)
                gradient = [error * value for value in exact[4:6]]
                gradient_errors = [abs(F(a, Q) - b) for a, b in zip(info["gradient_q24"], gradient)]
                require(all(value < F(69, Q) for value in gradient_errors), "69/Q gradient bound failed")
                old_loss = error * error / 2
                rounded_old_loss = F(info["squared_error_q48"], 2 * Q * Q)
                row = {"kind": "candidate_result", "case": label, "theta_q24": theta, "target_q24": target,
                    "smooth_terminal_state": exact, "native_terminal_state_q24": state, "diagnostics": info,
                    "smooth_gradient": gradient, "gradient_absolute_errors": gradient_errors,
                    "smooth_old_loss": old_loss, "rounded_old_loss": rounded_old_loss, "candidate_recomputed": False}
                counts["reason_" + str(info["reason"])] += 1
                if info["decision"]:
                    proposed = info["proposed_theta_q24"]
                    new_state = forward(proposed, sequence, "candidate", label)
                    new_h, new_s, _, _, _ = smooth.coupled(MATRIX, [F(v, Q) for v in proposed], sequence, reference_counts)
                    bound = 4 * (1 - F(7, 8) ** len(sequence)) / Q
                    require(all(abs(F(a, Q) - b) <= bound for a, b in zip(new_state, new_h + new_s[0] + new_s[1])), "candidate recurrence bound failed")
                    new_loss = (new_h[1] - F(target, Q)) ** 2 / 2
                    upper = F(info["descent_check"], 9 * Q * Q)
                    delta = new_loss - old_loss
                    rounded_delta = F((new_state[1] - target) ** 2, 2 * Q * Q) - rounded_old_loss
                    row.update(candidate_recomputed=True, smooth_new_loss=new_loss, smooth_loss_change=delta,
                        sufficient_descent_upper_bound=upper, rounded_loss_change=rounded_delta,
                        native_candidate_terminal_state_q24=new_state)
                    record(row)
                    require(delta <= upper < 0, "conditional smooth sufficient-descent check failed")
                    counts["arithmetic_candidates"] += 1
                    counts["rounded_decreased" if rounded_delta < 0 else "rounded_increased" if rounded_delta > 0 else "rounded_unchanged"] += 1
                else:
                    counts["no_update"] += 1
                    record(row)

            if args.command == "development":
                for label, family, horizon, theta, target, reason in development_cases():
                    case(theta, target, *prepare(family, horizon, theta, label), label, expected_reason=reason)
                require(tuple(counts[key] for key in ("cases", "terminal_calls", "source_recurrence_calls",
                    "candidate_recurrence_calls", "arithmetic_candidates", "no_update", "invalid"))
                    == (4, 8, 7, 2, 1, 2, 1), "development counts differ")
            else:
                for index, (family, horizon, theta) in enumerate(itertools.product(FAMILIES, range(1, 33), PARAMETERS)):
                    prepared = prepare(family, horizon, theta, "grid:" + str(index))
                    for target in TARGETS:
                        case(theta, target, *prepared, "grid:" + str(index) + ":target:" + str(target))
                for value in (-4096, -10, -6, -2, 2, 6, 10, 4096):
                    theta, label = (0, value), "rounding:" + str(value)
                    case(theta, 0, *prepare("impulse_second", 1, theta, label), label)
                for label, raw in invalid_cases():
                    require(reference(raw) is None, "invalid fixture was valid")
                    invoke(terminal, raw, raw, 1 << 32 if len(raw) > SIZE else 1, "terminal", "invalid:" + label, 2)
                    counts["cases"] += 1
                    counts["invalid"] += 1
                require((counts["cases"], counts["terminal_calls"], counts["source_recurrence_calls"], counts["invalid"])
                    == (1168, 2336, 6344, 8), "formal counts differ")
                require(counts["candidate_recurrence_calls"] <= 19016
                    and report["native_calls_completed"] <= 27696, "formal native-work bound exceeded")
        require(sources() == report["source_sha256"], "source changed during execution")
        require(previous.compiler_identity(compiler) == report["compiler_modules"], "compiler module identity changed")
        require(git(compiler, "rev-parse", "HEAD").decode().strip() == protocol["compiler_commit"], "compiler pin changed")
        require(not git(compiler, "status", "--porcelain", "--untracked-files=no"), "compiler changed")
        for receipt in report["builds"].values():
            require(sha(Path(receipt["output"]).read_bytes()) == receipt["artifact_sha256"], "native artifact changed")
        require(sha((output / "coupled.so").read_bytes()) == protocol["recurrence_elf_sha256"], "recurrence ELF changed")
        require(report["native_calls_started"] == report["native_calls_completed"], "uncompleted native call")
        report["status"] = "PASS_FOUR_DEVELOPMENT_CASES" if args.command == "development" else "PASS_FINITE_COUPLED_ARITHMETIC_CANDIDATES"
    except BaseException as error:
        report.update(status="FAILED", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        report.update(elapsed_wall_seconds=time.perf_counter() - wall,
            elapsed_cpu_seconds=time.process_time() - cpu, reference_operation_counts=reference_counts,
            raw_uncompressed_sha256=raw_hash.hexdigest())
        if raw_path.exists():
            report["raw_compressed_sha256"] = sha(raw_path.read_bytes())
        write(output / "REPORT.json", report)
        print(json.dumps({key: report[key] for key in ("status", "counts", "native_calls_completed")}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("development", "execute"):
        command = commands.add_parser(name)
        command.add_argument("--compiler-root", type=Path, required=True)
        command.add_argument("--run-name", required=True)
        if name == "execute":
            command.add_argument("--source-commit", required=True)
            command.add_argument("--freeze-sha256", required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
