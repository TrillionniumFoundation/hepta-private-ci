"""Build the separately published IV192 source capsule using pinned native B3."""

import argparse
import hashlib
import json
import platform
import resource
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path
from types import ModuleType


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def capsule_helper(source, manifest_path, external_pin):
    raw = manifest_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != external_pin:
        raise ValueError("external manifest pin before project helper execution")
    entry = json.loads(raw)["files"]["source_capsule.py"]
    path = source / "source_capsule.py"
    helper_bytes = path.read_bytes()
    if (
        hashlib.sha256(helper_bytes).hexdigest() != entry["sha256"]
        or len(helper_bytes) != entry["bytes"]
    ):
        raise ValueError("capsule helper bytes before execution")
    module = ModuleType("iv_build_capsule")
    module.__file__ = str(path)
    exec(compile(helper_bytes, str(path), "exec"), module.__dict__)  # noqa: S102 -- external manifest and same helper bytes verified
    return module


def compile_once(compile_stage, output, label, bootstrap, prepared, child_pin):
    """A retained driver intent; missing terminal receipt remains unknown."""
    intent = {
        "driver_entry": "tools.qualify_hia_selfhost.compile_stage",
        "label": label,
        "bootstrap_sha256": hashlib.sha256(bootstrap.read_bytes()).hexdigest(),
        "source_sha256": hashlib.sha256(prepared).hexdigest(),
        "source_bytes": len(prepared),
        "child_runner_sha256": child_pin,
        "target_native_calls": 0,
    }
    save(output / "COMPILER_INTENT.json", intent)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    outcome = {
        "status": "FAIL",
        "driver_call_started": True,
        "driver_returned_successfully": False,
        "compiler_receipt_status": "unknown",
    }
    failure = None
    try:
        obj, receipt = compile_stage(
            output, label, bootstrap, prepared, output_extension=".o"
        )
        outcome["driver_returned_successfully"] = True
        if receipt.get("runner_sha256") != child_pin:
            raise ValueError("actual compiler child source differs")
        outcome["status"] = "PASS"
    except BaseException as exc:  # noqa: BLE001 -- preserve actual failed compiler attempt before re-raising
        failure = exc
        outcome["error"] = traceback.format_exc()
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        outcome.update(
            wall_ns=time.perf_counter_ns() - started,
            parent_cpu_ns=time.process_time_ns() - cpu,
            child_user_seconds=after.ru_utime - child_before.ru_utime,
            child_system_seconds=after.ru_stime - child_before.ru_stime,
        )
        artifacts, read_errors = {}, []
        for suffix in (
            ".input.bin",
            ".output.bin",
            ".request.json",
            ".stdout.log",
            ".stderr.log",
            ".receipt.json",
            ".o",
        ):
            path = output / (label + suffix)
            try:
                if path.exists():
                    raw = path.read_bytes()
                    artifacts[path.name] = {
                        "sha256": hashlib.sha256(raw).hexdigest(),
                        "bytes": len(raw),
                    }
                    if suffix == ".receipt.json":
                        decoded = json.loads(raw)
                        if not isinstance(decoded, dict):
                            raise ValueError("compiler receipt object")
                        outcome["compiler_receipt_status"] = decoded.get(
                            "status", "unknown"
                        )
            except BaseException as exc:  # noqa: BLE001 -- preserve original compile error and all retention errors
                read_errors.append(traceback.format_exc())
                failure = failure or exc
                outcome["status"] = "FAIL"
        outcome["retained_driver_artifacts"] = artifacts
        outcome["artifact_read_errors"] = read_errors
        try:
            save(output / "COMPILER_OUTCOME.json", outcome)
        except BaseException as retention_error:
            if failure is not None:
                raise BaseExceptionGroup(
                    "compile and attempt retention failed", [failure, retention_error]
                ) from None
            raise
    if failure is not None:
        raise failure
    return obj, receipt


def link_once(argv, output):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {"status": "UNKNOWN", "returned": False, "returncode": None}
    failure, stdout, stderr = None, b"", b""
    try:
        linked = subprocess.run(argv, check=False, capture_output=True, timeout=30)
        stdout, stderr = linked.stdout, linked.stderr
        record.update(status="RETURNED", returned=True, returncode=linked.returncode)
    except BaseException as exc:  # noqa: BLE001 -- retain linker outcome and measured cost before re-raising
        failure = exc
        record.update(
            status="TIMEOUT" if isinstance(exc, subprocess.TimeoutExpired) else "ERROR",
            error=traceback.format_exc(),
        )
        if isinstance(exc, subprocess.TimeoutExpired):
            stdout, stderr = exc.stdout or b"", exc.stderr or b""
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(
            wall_ns=time.perf_counter_ns() - started,
            parent_cpu_ns=time.process_time_ns() - cpu,
            child_user_seconds=after.ru_utime - child_before.ru_utime,
            child_system_seconds=after.ru_stime - child_before.ru_stime,
        )
        try:
            (output / "link.stdout").write_bytes(stdout)
            (output / "link.stderr").write_bytes(stderr)
            save(output / "LINK_OUTCOME.json", record)
        except BaseException as retention_error:
            if failure is not None:
                raise BaseExceptionGroup(
                    "link and outcome retention failed", [failure, retention_error]
                ) from None
            raise
    if failure is not None:
        raise failure
    return linked.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "compiler-root", "bootstrap", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--emitter", type=Path)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    if output == source or output.is_relative_to(source):
        raise ValueError("build output must be outside the published source")
    output.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    children_started = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = {
        "schema": "hepta.temporal-iv.native-build.v1",
        "status": "FAIL",
        "argv": sys.argv,
        "source_pin": args.source_pin,
        "new_iv_native_calls": 0,
    }
    save(output / "BUILD_LAUNCH.json", report)
    capsule = helper = compiler = None
    compiler_prepared = False
    failure = None
    try:
        if sys.flags.optimize:
            raise ValueError("unoptimized qualification required")
        helper = capsule_helper(source, args.manifest, args.source_pin)
        capsule = helper.read_capsule(source, args.manifest, args.source_pin)
        helper.snapshot(capsule, output / "source_snapshot")
        (output / "SOURCE_MANIFEST.json").write_bytes(capsule["manifest_bytes"])
        generator = helper.load(capsule, "generate_source.py", "iv_build_generator")
        compiler = helper.load(capsule, "compiler_gate.py", "iv_compiler_gate")
        emitter = args.emitter.resolve() if args.emitter else generator.emitter_path()
        emitter_raw = emitter.read_bytes()
        helper.require(
            hashlib.sha256(emitter_raw).hexdigest() == generator.G_SHA,
            "qualified Function emitter bytes",
        )
        emitter_snapshot = output / "pinned_emitter.py"
        emitter_snapshot.write_bytes(emitter_raw)
        helper.require(
            platform.system() == "Linux" and platform.machine() == "x86_64",
            "native IV target platform",
        )
        bootstrap_raw = compiler.prepare(
            args.compiler_root, args.bootstrap, output / "unused_pyc_cache"
        )
        compiler_prepared = True
        bootstrap = output / "B3.image.bin"
        bootstrap.write_bytes(bootstrap_raw)
        save(
            output / "BUILD_INPUT.json",
            {
                "argv": sys.argv,
                "source_pin": args.source_pin,
                "publication_commit": capsule["manifest"]["publication_commit"],
                "compiler_revision": compiler.REVISION,
                "compiler_sha256": compiler.BOOTSTRAP_SHA,
                "driver_sha256": compiler.DRIVER_SHA,
                "emitter_sha256": generator.G_SHA,
                "source_files": capsule["manifest"]["files"],
                "target": "Linux x86_64",
            },
        )
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import (
            CHILD,
            compile_stage,
            inspect_selfhost_object,
        )

        child_path = CHILD.resolve()
        child_relative = child_path.relative_to(args.compiler_root.resolve()).as_posix()
        child_raw = child_path.read_bytes()
        helper.require(
            child_raw
            == compiler.command(
                args.compiler_root,
                "git",
                "show",
                compiler.REVISION + ":" + child_relative,
            ),
            "actual compiler child equals fixed Git blob",
        )
        child_copy = output / "compiler_source_snapshot" / child_relative
        child_copy.parent.mkdir(parents=True, exist_ok=True)
        child_copy.write_bytes(child_raw)
        child_pin = hashlib.sha256(child_raw).hexdigest()
        report["compiler_child_source"] = {
            "path": child_relative,
            "sha256": child_pin,
            "bytes": len(child_raw),
        }

        raw = generator.render(emitter_snapshot, content=capsule["content"]).encode()
        helper.require(
            raw == capsule["content"][generator.MODULE + ".hepta"],
            "published generated HIA bytes",
        )
        (output / (generator.MODULE + ".hepta")).write_bytes(raw)
        program = assemble_program(raw).as_dict()
        entry = program["functions"][0]
        helper.require(
            program["module"] == generator.MODULE and entry["name"] == "f0",
            "IV module and first-function entry",
        )
        helper.require(
            entry["returns"] == ["u32"]
            and [p["type"] for p in entry["params"]] == ["readbuf", "mutbuf", "mutbuf"]
            and program.get("exports", []) == [],
            "IV ABI",
        )
        assembly_sources = compiler.loaded_sources(
            args.compiler_root, output / "compiler_source_snapshot"
        )
        save(
            output / "ASSEMBLY.json",
            {
                "status": "PASS_CORE_VERIFICATION",
                "module": program["module"],
                "entry": entry["name"],
                "function_count": len(program["functions"]),
                "compiler_module_sources": assembly_sources,
            },
        )
        prepared = (
            b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + raw.split(b"\n", 1)[1]
        )
        obj, receipt = compile_once(
            compile_stage, output, generator.MODULE, bootstrap, prepared, child_pin
        )
        library = output / ("lib" + generator.MODULE + ".so")
        linker_path = shutil.which("ld")
        helper.require(linker_path is not None, "GNU ELF linker available")
        linker = [
            linker_path,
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
        save(
            output / "LINK_COMMAND.json",
            {"argv": linker, "linker_sha256": helper.digest(linker_path)},
        )
        helper.require(link_once(linker, output) == 0, "native IV link")
        object_inspection = inspect_selfhost_object(obj.read_bytes())
        report.update(
            status="PASS",
            publication_commit=capsule["manifest"]["publication_commit"],
            compiler_revision=compiler.REVISION,
            compiler_sha256=compiler.BOOTSTRAP_SHA,
            driver_sha256=compiler.DRIVER_SHA,
            generated_sha256=hashlib.sha256(raw).hexdigest(),
            emitter_sha256=generator.G_SHA,
            object=object_inspection,
            compiler_receipt=receipt,
            library=library.name,
            library_sha256=helper.digest(library),
            library_bytes=library.stat().st_size,
            linker=subprocess.check_output(
                [linker_path, "--version"], text=True
            ).splitlines()[0],
        )
        helper.require(
            emitter.read_bytes() == emitter_raw
            and args.bootstrap.read_bytes() == bootstrap_raw
            and bootstrap.read_bytes() == bootstrap_raw
            and child_path.read_bytes() == child_raw,
            "build dependency bytes changed",
        )
    except BaseException as exc:  # noqa: BLE001 -- retain failure, then re-raise after postchecks
        failure = exc
        report["error"] = traceback.format_exc()
    finally:
        post_errors = []
        if capsule is not None:
            try:
                helper.unchanged(capsule)
                report["source_unchanged"] = True
            except BaseException:  # noqa: BLE001 -- retain postcheck failure and reject build
                post_errors.append(traceback.format_exc())
                report["source_unchanged"] = False
        if compiler_prepared:
            try:
                report["compiler_module_sources"] = compiler.loaded_sources(
                    args.compiler_root, output / "compiler_source_snapshot"
                )
                report["compiler_sources_unchanged"] = True
            except BaseException:  # noqa: BLE001 -- retain postcheck failure and reject build
                post_errors.append(traceback.format_exc())
                report["compiler_sources_unchanged"] = False
        if failure is not None or post_errors:
            report["status"] = "FAIL"
        report["postcheck_errors"] = post_errors
        child_end = resource.getrusage(resource.RUSAGE_CHILDREN)
        report.update(
            wall_elapsed_ns=time.perf_counter_ns() - started,
            host_process_cpu_ns=time.process_time_ns() - cpu_started,
            child_user_seconds=child_end.ru_utime - children_started.ru_utime,
            child_system_seconds=child_end.ru_stime - children_started.ru_stime,
        )
        try:
            save(output / "BUILD_RESULT.json", report)
        except BaseException as logging_error:
            if failure is not None:
                raise BaseExceptionGroup(
                    "build and result retention failed", [failure, logging_error]
                ) from None
            raise
        print(json.dumps({key: report[key] for key in ("status", "wall_elapsed_ns")}))
    if failure is not None:
        raise failure
    if report["status"] != "PASS":
        raise ValueError("build source closure failed")


if __name__ == "__main__":
    main()
