"""Compile the local update with the existing pinned HIA direct backend."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

from generate_source import G_SHA, MODULE, render

REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
COMPILER_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
SOURCES = ("generate_source.py", "build.py", "check.py", "CONTRACT.md")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler-root", required=True, type=Path)
    parser.add_argument("--compiler-image", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    args.output = args.output.resolve()
    require(source not in args.output.parents and args.output != source, "build outside source")
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    report = dict(schema="hepta.hia-local-lms-build.v1", status="FAIL")

    def command(*argv):
        return subprocess.check_output(argv, cwd=args.compiler_root, text=True).strip()

    try:
        frozen = {name: sha(source / name) for name in SOURCES}
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "target")
        require(command("git", "rev-parse", "HEAD") == REVISION, "compiler revision")
        require(command("git", "status", "--porcelain") == "", "clean compiler source")
        require(sha(args.compiler_image) == COMPILER_SHA, "compiler image identity")
        require(args.compiler_image.stat().st_size == 679927, "compiler image size")
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(args.compiler_root.resolve()))
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import compile_stage, inspect_selfhost_object

        raw = render().encode()
        (args.output / (MODULE + ".hepta")).write_bytes(raw)
        program = assemble_program(raw).as_dict()
        entry = program["functions"][0]
        require(program["module"] == MODULE and entry["name"] == "f0", "entry identity")
        require(entry["returns"] == ["u32"] and [p["type"] for p in entry["params"]]
                == ["readbuf", "mutbuf", "mutbuf"] and program.get("exports", []) == [], "ABI")
        prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + raw.split(b"\n", 1)[1]
        obj, receipt = compile_stage(args.output, MODULE, args.compiler_image, prepared, output_extension=".o")
        library = args.output / ("lib" + MODULE + ".so")
        link = subprocess.run(["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                               "-z", "relro", "-z", "now", "--build-id=none", str(obj), "-o", str(library)],
                              capture_output=True, timeout=30)
        (args.output / "link.stdout").write_bytes(link.stdout)
        (args.output / "link.stderr").write_bytes(link.stderr)
        require(link.returncode == 0, "native link failed")
        require(frozen == {name: sha(source / name) for name in SOURCES}, "source changed")
        require(sha(args.compiler_image) == COMPILER_SHA and command("git", "status", "--porcelain") == "", "compiler changed")
        report.update(status="PASS", compiler_revision=REVISION, compiler_sha256=COMPILER_SHA,
                      driver_sha256=sha(args.compiler_root / "tools/qualify_hia_selfhost.py"),
                      emitter_sha256=G_SHA, source_files=frozen, generated_sha256=hashlib.sha256(raw).hexdigest(),
                      object=inspect_selfhost_object(obj.read_bytes()), compiler_receipt=receipt,
                      library=library.name, library_sha256=sha(library), library_bytes=library.stat().st_size,
                      linker=command("ld", "--version").splitlines()[0])
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_elapsed_ns"] = time.perf_counter_ns() - started
        with (args.output / "BUILD_RESULT.json").open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
        print(json.dumps({k: report[k] for k in ("status", "wall_elapsed_ns")}))


if __name__ == "__main__":
    main()
