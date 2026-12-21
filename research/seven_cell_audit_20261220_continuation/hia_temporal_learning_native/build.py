"""Build the temporal VJP with the pinned, actual B3 HIA compiler."""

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

from generate_source import F_SHA, G_SHA, MODULE, emitter_path, forward_emitter_path, render

REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
COMPILER_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
DRIVER_SHA = "09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d"
SOURCES = ("generate_source.py", "build.py", "native_runtime.py", "fraction_reference.py",
           "verify_native.py", "CONTRACT.md")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler-root", required=True, type=Path)
    parser.add_argument("--bootstrap", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    require(source not in output.parents and output != source, "build outside source")
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    report = dict(schema="hepta.hia-temporal-vjp-build.v1", status="FAIL")

    def command(*argv):
        return subprocess.check_output(argv, cwd=args.compiler_root, text=True).strip()

    try:
        frozen = {name: sha(source / name) for name in SOURCES}
        snapshot = output / "source_snapshot"
        snapshot.mkdir()
        for name in SOURCES:
            shutil.copyfile(source / name, snapshot / name)
        for path, name in ((emitter_path(), "pinned_emitter.py"),
                           (forward_emitter_path(), "pinned_forward_emitter.py")):
            shutil.copyfile(path, snapshot / name)
        write(output / "BUILD_INPUT.json", dict(argv=sys.argv, source_files=frozen,
              emitter_sha256=G_SHA, forward_emitter_sha256=F_SHA, compiler_revision=REVISION,
              compiler_sha256=COMPILER_SHA, driver_sha256=DRIVER_SHA, intended_target="Linux x86_64"))
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "target")
        require(command("git", "rev-parse", "HEAD") == REVISION, "compiler revision")
        require(command("git", "status", "--porcelain") == "", "clean compiler source")
        require(sha(args.bootstrap) == COMPILER_SHA and args.bootstrap.stat().st_size == 679927, "B3 identity")
        require(sha(args.compiler_root / "tools/qualify_hia_selfhost.py") == DRIVER_SHA, "driver identity")
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(args.compiler_root.resolve()))
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import compile_stage, inspect_selfhost_object

        raw = render().encode()
        (output / (MODULE + ".hepta")).write_bytes(raw)
        program = assemble_program(raw).as_dict()
        entry = program["functions"][0]
        require(program["module"] == MODULE and entry["name"] == "f0", "entry identity")
        require(entry["returns"] == ["u32"] and [p["type"] for p in entry["params"]]
                == ["readbuf", "mutbuf", "mutbuf"] and program.get("exports", []) == [], "ABI")
        prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + raw.split(b"\n", 1)[1]
        obj, receipt = compile_stage(output, MODULE, args.bootstrap, prepared, output_extension=".o")
        library = output / ("lib" + MODULE + ".so")
        linker = ["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                  "-z", "relro", "-z", "now", "--build-id=none", str(obj), "-o", str(library)]
        write(output / "LINK_COMMAND.json", dict(argv=linker, linker_sha256=sha(shutil.which("ld"))))
        linked = subprocess.run(linker, capture_output=True, timeout=30)
        (output / "link.stdout").write_bytes(linked.stdout)
        (output / "link.stderr").write_bytes(linked.stderr)
        require(linked.returncode == 0, "native link")
        require(frozen == {name: sha(source / name) for name in SOURCES}, "source changed during build")
        require(sha(args.bootstrap) == COMPILER_SHA and command("git", "status", "--porcelain") == "", "compiler changed")
        report.update(status="PASS", compiler_revision=REVISION, compiler_sha256=COMPILER_SHA,
                      driver_sha256=DRIVER_SHA, emitter_sha256=G_SHA, forward_emitter_sha256=F_SHA,
                      source_files=frozen, generated_sha256=hashlib.sha256(raw).hexdigest(),
                      object=inspect_selfhost_object(obj.read_bytes()), compiler_receipt=receipt,
                      library=library.name, library_sha256=sha(library), library_bytes=library.stat().st_size,
                      linker=command("ld", "--version").splitlines()[0])
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_elapsed_ns"] = time.perf_counter_ns() - started
        write(output / "BUILD_RESULT.json", report)
        print(json.dumps({key: report[key] for key in ("status", "wall_elapsed_ns")}))


if __name__ == "__main__":
    main()
