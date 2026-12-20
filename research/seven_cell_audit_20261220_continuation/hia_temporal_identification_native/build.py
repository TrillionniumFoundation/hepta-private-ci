"""Published-source-gated build with the already qualified native B3 compiler."""

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path
from types import ModuleType

REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
COMPILER_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
DRIVER_SHA = "09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "compiler-root", "bootstrap", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--emitter", type=Path)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    if output == source or output.is_relative_to(source):
        raise ValueError("build results must be outside published source")
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    report = dict(
        schema="hepta.temporal-identification.native-build.v1",
        status="FAIL",
        argv=sys.argv,
        source_pin=args.source_pin,
    )
    helper_path = source / "source_capsule.py"
    manifest_bytes = args.manifest.read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != args.source_pin:
        raise ValueError("external manifest pin before helper execution")
    helper_entry = json.loads(manifest_bytes)["files"]["source_capsule.py"]
    helper_bytes = helper_path.read_bytes()
    if (
        hashlib.sha256(helper_bytes).hexdigest() != helper_entry["sha256"]
        or len(helper_bytes) != helper_entry["bytes"]
    ):
        raise ValueError("helper source pin before execution")
    helper = ModuleType("wide_build_capsule")
    helper.__file__ = str(helper_path)
    exec(compile(helper_bytes, str(helper_path), "exec"), helper.__dict__)
    capsule = None

    def command(*argv):
        return subprocess.check_output(argv, cwd=args.compiler_root, text=True).strip()

    try:
        helper.require(not sys.flags.optimize, "unoptimized qualification required")
        capsule = helper.read_capsule(source, args.manifest, args.source_pin)
        helper.snapshot(capsule, output / "source_snapshot")
        (output / "SOURCE_MANIFEST.json").write_bytes(capsule["manifest_bytes"])
        generator = helper.load(capsule, "generate_source.py", "wide_build_generator")
        emitter = args.emitter.resolve() if args.emitter else generator.emitter_path()
        helper.require(helper.digest(emitter) == generator.G_SHA, "pinned emitter")
        (output / "pinned_emitter.py").write_bytes(emitter.read_bytes())
        helper.save(
            output / "BUILD_INPUT.json",
            dict(
                argv=sys.argv,
                source_pin=args.source_pin,
                publication_commit=capsule["manifest"]["publication_commit"],
                compiler_revision=REVISION,
                compiler_sha256=COMPILER_SHA,
                driver_sha256=DRIVER_SHA,
                emitter_sha256=generator.G_SHA,
                source_files=capsule["manifest"]["files"],
                intended_target="Linux x86_64",
            ),
        )
        helper.require(
            platform.system() == "Linux" and platform.machine() == "x86_64",
            "native target",
        )
        helper.require(
            command("git", "rev-parse", "HEAD") == REVISION, "compiler revision"
        )
        helper.require(
            command("git", "status", "--porcelain") == "", "clean compiler source"
        )
        helper.require(
            helper.digest(args.bootstrap) == COMPILER_SHA
            and args.bootstrap.stat().st_size == 679927,
            "B3 identity",
        )
        helper.require(
            helper.digest(args.compiler_root / "tools/qualify_hia_selfhost.py")
            == DRIVER_SHA,
            "driver identity",
        )
        sys.dont_write_bytecode = True
        sys.pycache_prefix = str(output / "unused_pyc_cache")
        helper.require(
            not Path(sys.pycache_prefix).exists(), "fresh import-cache namespace"
        )
        helper.require(
            not any(
                name == "hepta" or name.startswith(("hepta.", "tools."))
                for name in sys.modules
            ),
            "compiler modules must not be preloaded",
        )
        sys.path.insert(0, str(args.compiler_root.resolve()))
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import compile_stage, inspect_selfhost_object

        compiler_modules = {}
        for name, module in tuple(sys.modules.items()):
            if name == "hepta" or name.startswith(("hepta.", "tools.")):
                path = Path(module.__file__).resolve()
                helper.require(
                    path.is_relative_to(args.compiler_root.resolve()),
                    "actual compiler module origin",
                )
                compiler_modules[
                    str(path.relative_to(args.compiler_root.resolve()))
                ] = helper.digest(path)
        raw = generator.render(emitter).encode()
        helper.require(
            raw == capsule["content"][generator.MODULE + ".hepta"],
            "published generated HIA identity",
        )
        (output / (generator.MODULE + ".hepta")).write_bytes(raw)
        program = assemble_program(raw).as_dict()
        entry = program["functions"][0]
        helper.require(
            program["module"] == generator.MODULE and entry["name"] == "f0",
            "module entry",
        )
        helper.require(
            entry["returns"] == ["u32"]
            and [p["type"] for p in entry["params"]] == ["readbuf", "mutbuf", "mutbuf"]
            and program.get("exports", []) == [],
            "entry ABI",
        )
        prepared = (
            b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + raw.split(b"\n", 1)[1]
        )
        obj, receipt = compile_stage(
            output, generator.MODULE, args.bootstrap, prepared, output_extension=".o"
        )
        library = output / ("lib" + generator.MODULE + ".so")
        linker = [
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
        ]
        helper.save(
            output / "LINK_COMMAND.json",
            dict(argv=linker, linker_sha256=helper.digest(shutil.which("ld"))),
        )
        linked = subprocess.run(linker, capture_output=True, timeout=30)
        (output / "link.stdout").write_bytes(linked.stdout)
        (output / "link.stderr").write_bytes(linked.stderr)
        helper.require(linked.returncode == 0, "native link")
        helper.unchanged(capsule)
        helper.require(
            helper.digest(emitter) == generator.G_SHA
            and helper.digest(args.bootstrap) == COMPILER_SHA,
            "build dependencies changed",
        )
        helper.require(
            command("git", "status", "--porcelain") == "", "compiler source changed"
        )
        helper.require(
            all(
                helper.digest(args.compiler_root / name) == pin
                for name, pin in compiler_modules.items()
            ),
            "loaded compiler module source changed",
        )
        report.update(
            status="PASS",
            publication_commit=capsule["manifest"]["publication_commit"],
            compiler_revision=REVISION,
            compiler_sha256=COMPILER_SHA,
            driver_sha256=DRIVER_SHA,
            compiler_module_sources=compiler_modules,
            generated_sha256=hashlib.sha256(raw).hexdigest(),
            emitter_sha256=generator.G_SHA,
            object=inspect_selfhost_object(obj.read_bytes()),
            compiler_receipt=receipt,
            library=library.name,
            library_sha256=helper.digest(library),
            library_bytes=library.stat().st_size,
            linker=command("ld", "--version").splitlines()[0],
        )
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if capsule is not None:
            try:
                helper.unchanged(capsule)
                report["source_unchanged"] = True
            except BaseException:
                report.update(
                    status="FAIL",
                    source_unchanged=False,
                    source_error=traceback.format_exc(),
                )
        report["wall_elapsed_ns"] = time.perf_counter_ns() - started
        helper.save(output / "BUILD_RESULT.json", report)
        print(json.dumps({key: report[key] for key in ("status", "wall_elapsed_ns")}))
    if report["status"] != "PASS":
        raise ValueError("build closure failed")


if __name__ == "__main__":
    main()
