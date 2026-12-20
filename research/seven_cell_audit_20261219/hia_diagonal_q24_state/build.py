"""Build only the Q24-state candidate with the pinned qualified HIA B3."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback


REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
COMPILER_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
MODULES = ("temporal_diag_q24_state_step",)
DEPENDENCIES = {
    "g_generator_sha256": "1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189",
    "g_library_sha256": "16046c97ebefaf8a23c28140b48339b37f569459ff6c44ede269482d4526585b",
    "g_build_result_sha256": "05318c52f54aead6c5a3dd66fa0f9d82c0cd2d473313bfa57934c776f5bbc323",
    "g_freeze_sha256": "a06e9c24cc940514540496ae0257f885e0d4142919f34f1a419d159822e0b3b2",
}
SOURCES = {
    "QUALIFICATION_PLAN.md",
    "buffer_contract.json",
    "build.py",
    "check.py",
    "check_support.py",
    "check_cases.py",
    "paired_precision.py",
    "continuation.py",
    "TEMPORAL_DIAGONAL_Q24.md",
    "generate_source.py",
    *(name + ".hepta" for name in MODULES),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_source(freeze):
    root = Path(__file__).resolve().parent
    record = json.loads(Path(freeze).read_bytes())
    require(
        record["schema"] == "hepta.hia-diagonal-q24-source-freeze.v1", "freeze schema"
    )
    require(set(record["files"]) == SOURCES, "complete fixed source inventory")
    require(
        record["dependencies"] == DEPENDENCIES, "fixed external dependency inventory"
    )
    for name, expected in record["files"].items():
        require(Path(name).name == name, "flat canonical source name")
        require(sha(root / name) == expected, "frozen source changed: " + name)
    return record


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler-root", type=Path, required=True)
    parser.add_argument("--compiler-image", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--g-generator", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    require(
        args.output.resolve() != source and source not in args.output.resolve().parents,
        "build outside frozen source directory",
    )
    require(
        args.compiler_root.resolve() not in args.output.resolve().parents,
        "build outside original compiler tree",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report = {
        "schema": "hepta.hia-diagonal-q24-build.v1",
        "status": "FAIL",
        "modules": [],
    }
    report["started_utc"] = datetime.now(timezone.utc).isoformat()
    try:
        frozen = verify_source(args.freeze)
        from generate_source import render

        require(
            render(args.g_generator).encode()
            == (source / (MODULES[0] + ".hepta")).read_bytes(),
            "generated source exactly matches frozen text",
        )
        require(
            platform.system() == "Linux" and platform.machine() == "x86_64", "target"
        )

        def command(*arguments):
            return subprocess.check_output(
                arguments, cwd=args.compiler_root, text=True
            ).strip()

        require(command("git", "rev-parse", "HEAD") == REVISION, "compiler revision")
        require(command("git", "status", "--porcelain") == "", "compiler must be clean")
        require(sha(args.compiler_image) == COMPILER_SHA, "compiler image pin")
        require(args.compiler_image.stat().st_size == 679927, "compiler image size")
        report.update(
            compiler_revision=REVISION,
            compiler_sha256=COMPILER_SHA,
            freeze_sha256=sha(args.freeze),
            source_files=frozen["files"],
            dependencies=frozen["dependencies"],
        )
        sys.path.insert(0, str(args.compiler_root.resolve()))
        sys.dont_write_bytecode = True
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import compile_stage, inspect_selfhost_object

        report["compile_driver_sha256"] = sha(
            args.compiler_root / "tools/qualify_hia_selfhost.py"
        )
        report["ld_version"] = command("ld", "--version").splitlines()[0]
        for name in MODULES:
            raw = (source / (name + ".hepta")).read_bytes()
            checked = assemble_program(raw).as_dict()
            require(checked["module"] == name, "module identity")
            entry = checked["functions"][0]
            require(
                entry["name"] == "f0"
                and entry["returns"] == ["u32"]
                and [p["type"] for p in entry["params"]]
                == ["readbuf", "mutbuf", "mutbuf"]
                and checked.get("exports", []) == [],
                "borrowed-buffer entry profile",
            )
            first, rest = raw.split(b"\n", 1)
            require(
                first == f"hia-asm.v1 hepta.hia.program.v9 {name}".encode(),
                "source header",
            )
            prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + rest
            obj, receipt = compile_stage(
                args.output, name, args.compiler_image, prepared, output_extension=".o"
            )
            inventory = inspect_selfhost_object(obj.read_bytes())
            library = args.output / ("lib" + name + ".so")
            link = subprocess.run(
                [
                    "ld",
                    "-m",
                    "elf_x86_64",
                    "-shared",
                    "-z",
                    "defs",
                    "-z",
                    "noexecstack",
                    "-z",
                    "relro",
                    "-z",
                    "now",
                    "--build-id=none",
                    str(obj),
                    "-o",
                    str(library),
                ],
                capture_output=True,
                timeout=60,
            )
            (args.output / (name + ".link.stdout.log")).write_bytes(link.stdout)
            (args.output / (name + ".link.stderr.log")).write_bytes(link.stderr)
            require(link.returncode == 0, "link failed: " + name)
            report["modules"].append(
                {
                    "name": name,
                    "source_sha256": hashlib.sha256(raw).hexdigest(),
                    "object": inventory,
                    "compiler_receipt": receipt,
                    "library": library.name,
                    "library_sha256": sha(library),
                    "library_bytes": library.stat().st_size,
                }
            )
        require(verify_source(args.freeze) == frozen, "source freeze changed")
        require(sha(args.compiler_image) == COMPILER_SHA, "compiler changed")
        require(
            sha(args.g_generator) == DEPENDENCIES["g_generator_sha256"],
            "original generator changed",
        )
        require(command("git", "status", "--porcelain") == "", "compiler tree changed")
        report["status"] = "PASS"
    except Exception:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_seconds"] = time.perf_counter() - started
        write(args.output / "BUILD_RESULT.json", report)
        print(
            json.dumps(
                {
                    "status": report["status"],
                    "modules_built": len(report["modules"]),
                    "wall_seconds": report["wall_seconds"],
                },
                sort_keys=True,
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
