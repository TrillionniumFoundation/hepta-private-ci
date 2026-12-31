"""Use the actual selected flat linker for full-size windows and a real refusal."""
import argparse
import ctypes
import importlib.util
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys

from native_elf_shared_admission import admit, decode, require, sha
from native_elf_shared_backend import CAPACITY

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    artifacts = args.artifacts.resolve(strict=True)
    args.report = args.report.resolve()
    require(not args.report.is_relative_to(ROOT.parent), "budget evidence must be outside source")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    output = args.report.with_name(args.report.stem + "-evidence")
    output.mkdir()
    build = decode((artifacts / "build.json").read_bytes())
    inputs = admit(artifacts, build)
    require(build["schema"] == "codex.hia.native-build.v6", "budget gate requires actual selected HIA shared build")
    parent = artifacts / "native-elf-shared"
    selected = decode((parent / "selection.json").read_bytes())
    image = parent / "kernel.image.bin"
    runtime = module("selected_shared_runtime", ROOT / "experimental/native_elf_shared_stream/execute.py")
    sys.path.insert(0, str(ROOT / "experimental/native_elf_naming"))
    fixtures = module("shared_budget_input_fixtures", ROOT / "experimental/native_elf_naming/fixtures.py")
    report = {"schema": "codex.hia.native-shared-budget.v1", "passed": False,
              "build_report_sha256": sha((artifacts / "build.json").read_bytes()),
              "selection_sha256": sha((parent / "selection.json").read_bytes()),
              "positive_operations": 0, "native_calls": 0, "refused_operations": 0, "skipped": 0,
              "cases": [], "ld_role": "independent expected-output oracle only"}
    try:
        ld_path = Path(shutil.which("ld") or "").resolve(strict=True)
        ld_bytes = ld_path.read_bytes()
        version = subprocess.run([str(ld_path), "--version"], capture_output=True, timeout=60)
        require(version.returncode == 0, "independent GNU oracle identity failed")
        report["gnu_oracle"] = {
            "executable": str(ld_path), "executable_sha256": sha(ld_bytes),
            "version_command": [str(ld_path), "--version"],
            "version_stdout": version.stdout.decode("utf-8", errors="strict"),
            "version_stdout_sha256": sha(version.stdout),
            "version_stderr_sha256": sha(version.stderr), "hash_style": "gnu",
        }
        text = b"\x31\xc0" + b"\x90" * (CAPACITY - 579) + b"\xc3"
        original = fixtures.source_object(text, 1)
        require(len(original) == CAPACITY, "maximum raw object fixture differs")
        raw_path = output / "input.o"; raw_path.write_bytes(original)
        named = output / "named.o"
        symbol = "codex_hia_" + "z" * 239
        command = ["/usr/bin/objcopy", "--redefine-sym=f0=" + symbol, str(raw_path), str(named)]
        result = subprocess.run(command, capture_output=True, timeout=60)
        require(result.returncode == 0, "independent GNU naming oracle failed")
        for label, source, export in [("raw", raw_path, "f0"), ("long-named", named, symbol)]:
            expected = output / (label + "-expected.so")
            command = [str(ld_path), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                       "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=gnu", str(source), "-o", str(expected)]
            result = subprocess.run(command, capture_output=True, timeout=60)
            require(result.returncode == 0, "independent GNU shared oracle failed")
            driver, data = runtime.invoke(image, selected["kernel_image_sha256"], source, output / (label + "-call"))
            require(data == expected.read_bytes() and len(data) > CAPACITY and driver["chunks"] == 2,
                    "selected shared full-size window output differs")
            path = output / (label + "-actual.so");path.write_bytes(data)
            handle = ctypes.CDLL(str(path), mode=os.RTLD_NOW | os.RTLD_LOCAL)
            function = getattr(handle, export)
            function.argtypes, function.restype = [], ctypes.c_uint64
            require(function() == 0, "actual full-size shared fixture call differs")
            report["positive_operations"] += 1;report["native_calls"] += driver["chunks"]
            report["cases"].append({"name": label, "input_bytes": source.stat().st_size,
                                    "output_bytes": len(data), "output_sha256": sha(data),
                                    "chunks": driver["chunks"], "invocation_sha256": driver["invocation_sha256"],
                                    "oracle_command": command, "actual_loaded_fixture_return": 0})
        damaged = output / "invalid-magic.o"
        damaged.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        failed = output / "invalid-call"
        try:
            runtime.invoke(image, selected["kernel_image_sha256"], damaged, failed)
        except RuntimeError as error:
            require("native stream refused or returned invalid status" in str(error), "wrong shared refusal")
        else:
            raise RuntimeError("selected shared linker accepted invalid ELF")
        require((failed / "output.partial.bin").read_bytes() == b"" and
                not (failed / "invocation.json").exists(), "refused shared input returned complete output")
        report["refused_operations"] = 1;report["native_calls"] += 1
        report["cases"].append({"name": "invalid-ELF-refusal", "complete_output_returned": False,
                                "failed_driver_sha256": sha((failed / "driver.json").read_bytes())})
        from native_elf_shared_fd_cases import run_fd_cases
        run_fd_cases(artifacts, output, runtime, image, selected, ld_path, fixtures, report)
        require(all(sha(path.read_bytes()) == digest for path, digest in inputs.items()),
                "shared admitted inputs changed during budget gate")
        require(ld_path.read_bytes() == ld_bytes, "GNU oracle changed during qualification")
        report["passed"] = True
    finally:
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "cases"}), flush=True)


if __name__ == "__main__":
    main()
