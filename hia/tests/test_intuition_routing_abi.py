#!/usr/bin/env python3
"""Run the current native route against frozen Rust blocks at O0 and O3."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import traceback

from automation_interval_math_oracle import identity
import intuition_routing_cases as vectors
import intuition_routing_oracle as original

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
GUARD = bytes(range(1, 34))


def require(value, reason):
    if not value:
        raise AssertionError(reason)


class Probe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_intuition_routing
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, capacity, workspace=0, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (source, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * workspace)]
        before = [bytes(body) for body in buffers]
        arrays = [(ctypes.c_ubyte * len(body)).from_buffer(body) for body in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        actual = self.function(pointers[0], len(source), pointers[1], capacity, pointers[2], workspace)
        require(actual == (len(expected) if isinstance(expected, bytes) else expected), "native result length/status")
        require(bytes(buffers[0]) == before[0], "source and guards changed")
        require(bytes(buffers[2]) == before[2], "workspace and guards changed")
        wanted = bytearray(before[1])
        if isinstance(expected, bytes):
            wanted[len(GUARD):len(GUARD) + len(expected)] = expected
        require(buffers[1] == wanted, "output bytes, tail or guards differ")
        return bytes(buffers[1][len(GUARD):len(GUARD) + len(expected)]) if isinstance(expected, bytes) else actual


def execute(command, work, name, report, data=None):
    result = subprocess.run([str(arg) for arg in command], input=data, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, cwd=work, timeout=60, check=False)
    stdout, stderr = work / f"{name}.stdout", work / f"{name}.stderr"
    stdout.write_bytes(result.stdout)
    stderr.write_bytes(result.stderr)
    report.setdefault("commands", []).append({"argv": [str(arg) for arg in command],
        "exit_code": result.returncode, "stdout": identity(stdout), "stderr": identity(stderr),
        "wall_limit_seconds": 60})
    require(result.returncode == 0, f"{name} failed: {result.stderr.decode(errors='replace')[-4000:]}")
    return result.stdout


def split_answers(raw, count):
    answers, at = [], 0
    for _ in range(count):
        require(at + 4 <= len(raw), "short original response header")
        size = struct.unpack_from("<I", raw, at)[0]
        at += 4
        require(at + size <= len(raw), "short original response")
        answers.append(raw[at:at + size])
        at += size
    require(at == len(raw), "trailing original response")
    return answers


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "new independent qualification output required")
    report = {"schema": "codex.hia.intuition-routing-abi.v1", "passed": False,
              "whole_product_qualified": False, "complete_original_rust_oracle_executed": False,
              "reference_cases": 0, "native_calls": 0, "malformed_cases": 0,
              "concurrent_calls": 0, "failed": 0, "skipped": 0, "inputs": {}}
    try:
        root = Path(__file__).resolve().parents[2]
        contract = json.loads((root / "hia/intuition_routing.buffer_contract.json").read_bytes())
        admitted = {}
        for row in contract["qualification_inputs"]:
            relative = Path(row["path"])
            require(not relative.is_absolute() and ".." not in relative.parts, "bounded source path")
            path = (root / relative).resolve(strict=True)
            require(path.is_relative_to(root), "source escaped repository")
            actual = identity(path)
            require(all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")),
                    f"qualification input differs: {relative}")
            admitted[str(path)] = actual["sha256"]
        report["inputs"].update(admitted)
        source_path = root / "hia/intuition_routing.hepta"
        require(identity(source_path)["sha256"] == contract["source_sha256"], "kernel differs")
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", root / "hia/network_host.hepta", args.build_profile, report)
        library = directory / "libcodex_hia_intuition_routing.so"
        component = json.loads((directory / "build.json").read_bytes())["modules"]["intuition_routing"]
        require(component["source_sha256"] == identity(source_path)["sha256"] and
                component["codex_link_abi"]["library_sha256"] == identity(library)["sha256"],
                "source/native producer binding differs")
        report["production_admission"] = True
        report["library"] = identity(library)
        work = report_path.parent / (report_path.stem + "-work")
        work.mkdir(parents=True, exist_ok=False)
        generated, authority = original.source()
        original_path = work / "original.rs"
        original_path.write_bytes(generated)
        report["original_source"] = identity(original_path)
        report["original_source_authority"] = authority
        rustc = Path(args.rustc).absolute()
        require(rustc.is_file(), "explicit existing Rust compiler required")
        version = execute([rustc, "--version", "--verbose"], work, "rustc-version", report).decode()
        require(version.splitlines()[0].split()[1] == "1.96.0", "original Rust compiler version differs")
        report["rustc"] = identity(rustc)
        sysroot = Path(execute([rustc, "--print", "sysroot"], work, "rustc-sysroot", report).decode().strip()).resolve(strict=True)
        paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
        paths.update(path.resolve(strict=True) for path in (sysroot / "lib").glob("*rustc_driver*"))
        paths.update(path.resolve(strict=True) for path in (sysroot / "lib").glob("*LLVM*"))
        require(any("rustc_driver" in str(path) for path in paths), "original compiler driver required")
        report["original_tool_inputs"] = {str(path): identity(path) for path in sorted(paths)}
        report["inputs"].update({str(path): identity(path)["sha256"] for path in paths})
        cases = vectors.cases()
        raw = b"".join(struct.pack("<I", len(case)) + case for case in cases)
        (work / "original-input.bin").write_bytes(raw)
        report["original_input"] = identity(work / "original-input.bin")
        answers = {}
        for name, optimization, overflow in (("checked", "0", "yes"), ("optimized", "3", "no")):
            binary = work / f"original-{name}"
            execute([rustc, "--edition=2024", "--crate-name", "intuition_routing_original",
                     "-C", f"opt-level={optimization}", "-C", f"overflow-checks={overflow}",
                     original_path, "-o", binary], work, f"compile-{name}", report)
            answers[name] = execute([binary], work, f"run-{name}", report, raw)
            report["inputs"][str(binary)] = identity(binary)["sha256"]
        require(answers["checked"] == answers["optimized"], "original O0/O3 answers differ")
        outputs = split_answers(answers["checked"], len(cases))
        probe = Probe(library)
        native_output, routes = bytearray(), set()
        for case, expected in zip(cases, outputs, strict=True):
            count = struct.unpack_from("<Q", case, 8)[0]
            require(len(expected) == 80 + len(case) + 8 * count, "original reply length")
            routes.add(struct.unpack_from("<Q", expected, 16)[0])
            for padding, workspace, fill in ((0, 0, 0), (1, 17, 0xA5), (19, 33, 0xCC)):
                actual = probe.call(case, expected, len(expected) + padding, workspace, fill)
                report["native_calls"] += 1
                if padding == 0:
                    native_output.extend(struct.pack("<I", len(actual)) + actual)
            report["reference_cases"] += 1
        require(routes == {0, 1, 2, 3, 4}, "every reachable original route must execute")
        for index in (0, len(cases) // 2, len(cases) - 1):
            for capacity in sorted({0, 1, 7, 63, len(outputs[index]) - 1}):
                probe.call(cases[index], SHORT, capacity, 29)
                report["native_calls"] += 1
        for case in vectors.malformed():
            for capacity in (0, 96, 5264):
                probe.call(case, INVALID, capacity, 19)
                report["native_calls"] += 1
            report["malformed_cases"] += 1
        for capacity, workspace in ((1048577, 0), (len(outputs[0]), 1048577)):
            probe.call(cases[0], INVALID, capacity, workspace)
            report["native_calls"] += 1
        indices = [index * 17 % len(cases) for index in range(96)]
        with ThreadPoolExecutor(max_workers=8) as executor:
            values = list(executor.map(lambda i: probe.call(cases[i], outputs[i], len(outputs[i]) + 7, 31), indices))
        require(len(values) == len(indices), "all concurrent calls must finish")
        report["native_calls"] += len(indices)
        report["concurrent_calls"] = len(indices)
        require(bytes(native_output) == answers["checked"], "complete native answer stream differs")
        (work / "native-output.bin").write_bytes(native_output)
        report["native_output"] = identity(work / "native-output.bin")
        require(all(identity(Path(path))["sha256"] == digest for path, digest in admitted.items()),
                "source changed during execution")
        require(identity(library) == report["library"], "native library changed")
        require(recheck_inputs(report), "native producer inputs changed")
        report["original_filter_and_route_executed"] = True
        report["original_profiles"] = ["O0-overflow-yes", "O3-overflow-no"]
        report["passed"] = True
    except Exception as error:
        report["failed"] = 1
        report["error"] = str(error)
        report["traceback"] = traceback.format_exc()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "reference_cases", "native_calls", "failed", "skipped")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--rustc", default=os.environ.get("RUSTC") or shutil.which("rustc"))
    parser.add_argument("--report", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
