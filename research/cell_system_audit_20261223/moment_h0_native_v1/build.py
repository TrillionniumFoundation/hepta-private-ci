"""Compile frozen exact h=0 moment values with the original recovered B3."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import traceback

from generate_source import MODULE, render

REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
COMPILER_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
DRIVER_SHA = "09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d"
SOURCES = ("CONTRACT_ZH.md", "PROTOCOL.json", "REFERENCE_PINS.json", "emitter.py",
           "generate_source.py", "cell_moment_h0.hepta", "reference.py",
           "verify_cases.py", "verify_native.py", "build.py")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def references(source):
    pins = json.loads((source / "REFERENCE_PINS.json").read_bytes())["files"]
    for name, expected in pins.items():
        path = source.parent / name
        require(path.stat().st_size == expected["bytes"] and sha(path) == expected["sha256"], "frozen reference: " + name)
    return {name: item["sha256"] for name, item in pins.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler-root", required=True, type=Path)
    parser.add_argument("--bootstrap", required=True, type=Path)
    parser.add_argument("--recovery-receipt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    require(source != output and source not in output.parents, "build outside frozen source")
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    report = dict(schema="hepta.moment-h0-native.build.v1", status="FAIL")
    try:
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "CPU target")
        frozen = {name: sha(source / name) for name in SOURCES}
        reference_files = references(source)
        snapshot = output / "source_snapshot"
        snapshot.mkdir()
        for name in SOURCES:
            shutil.copyfile(source / name, snapshot / name)
        for name in reference_files:
            destination = output / "reference_snapshot" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source.parent / name, destination)
        recovery = json.loads(args.recovery_receipt.read_bytes())
        require(recovery["status"] == "PASS" and recovery["compiler_revision"] == REVISION, "original recovery receipt")
        pins = recovery["source_manifest"]
        require(all(sha(args.compiler_root / name) == pin for name, pin in pins.items()), "compiler source export")
        require(args.bootstrap.stat().st_size == 679927 and sha(args.bootstrap) == COMPILER_SHA, "real recovered B3 identity")
        require(sha(args.compiler_root / "tools/qualify_hia_selfhost.py") == DRIVER_SHA, "original build driver")
        raw = (source / (MODULE + ".hepta")).read_bytes()
        require(raw == render().encode(), "frozen generated exact h0 source")
        (output / (MODULE + ".hepta")).write_bytes(raw)
        write(output / "BUILD_INPUT.json", dict(argv=sys.argv, source_files=frozen,
              compiler_revision=REVISION, compiler_source_export_manifest=pins, reference_files=reference_files,
              compiler_sha256=COMPILER_SHA, driver_sha256=DRIVER_SHA,
              recovery_receipt_sha256=sha(args.recovery_receipt), generated_sha256=hashlib.sha256(raw).hexdigest()))
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(args.compiler_root.resolve()))
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import compile_stage, inspect_selfhost_object

        program = assemble_program(raw).as_dict()
        entry = program["functions"][0]
        require(program["module"] == MODULE and entry["name"] == "f0", "module/entry identity")
        require(entry["returns"] == ["u32"] and [item["type"] for item in entry["params"]] == ["readbuf", "mutbuf", "mutbuf"], "original CPU buffer ABI")
        require([item["name"] for item in program["functions"]] == ["f0", "f1", "f2", "f3"], "frozen helper composition")
        prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + raw.split(b"\n", 1)[1]
        (output / "prepared.hepta").write_bytes(prepared)
        obj, receipt = compile_stage(output, MODULE, args.bootstrap, prepared, output_extension=".o")
        library = output / ("lib" + MODULE + ".so")
        command = ["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                   "-z", "relro", "-z", "now", "--build-id=none", str(obj), "-o", str(library)]
        write(output / "LINK_COMMAND.json", dict(argv=command, linker_sha256=sha(shutil.which("ld"))))
        linked = subprocess.run(command, capture_output=True, timeout=30)
        (output / "link.stdout").write_bytes(linked.stdout)
        (output / "link.stderr").write_bytes(linked.stderr)
        require(linked.returncode == 0, "native ELF link")
        require((output / (MODULE + ".hepta")).read_bytes() == raw and (output / "prepared.hepta").read_bytes() == prepared, "native source/prepared bytes changed")
        require(frozen == {name: sha(source / name) for name in SOURCES}, "source changed during build")
        require(all(sha(args.compiler_root / name) == pin for name, pin in pins.items()) and sha(args.bootstrap) == COMPILER_SHA, "compiler changed during build")
        require(references(source) == reference_files, "references changed during build")
        report.update(status="PASS", source_files=frozen, reference_files=reference_files, compiler_revision=REVISION,
                      compiler_sha256=COMPILER_SHA, driver_sha256=DRIVER_SHA,
                      compiler_recovery_receipt_sha256=sha(args.recovery_receipt),
                      generated_sha256=hashlib.sha256(raw).hexdigest(), prepared_sha256=hashlib.sha256(prepared).hexdigest(),
                      object=inspect_selfhost_object(obj.read_bytes()), object_sha256=sha(obj),
                      compiler_receipt=receipt, library=library.name, library_sha256=sha(library), library_bytes=library.stat().st_size)
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_ns"] = time.perf_counter_ns() - started
        write(output / "BUILD_RESULT.json", report)
        print(json.dumps({key: report[key] for key in ("status", "wall_ns", "error") if key in report}))


if __name__ == "__main__":
    main()
