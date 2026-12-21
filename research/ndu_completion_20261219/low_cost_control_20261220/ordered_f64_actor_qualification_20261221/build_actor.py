"""One HIA build plus one separately identified C fenv capsule; no native calls."""
from pathlib import Path
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualification_common import (COMPILER_IMPLEMENTATION, HERE, PLAN, arguments,
    completed, identity, new_output, read_json, require, save, seal, verify)

EXPORT = "hia_ordered_f64_actor96_v1"
ENTRIES = {"assemble": 1, "verify": 3, "emit": 2, "compile": 1}
C_FLAGS = ["-std=c11", "-O2", "-fPIC", "-frounding-math", "-fno-fast-math",
           "-ffp-contract=off", "-fno-lto", "-fno-builtin"]


def command(argv, output, name, log, timeout=30):
    record = dict(name=name, argv=argv, timeout_seconds=timeout, actual_popen_wait=None,
                  timed_out=False, launched=False, automatic_retry=False)
    log.append(record)
    process, failure = None, None
    started = time.monotonic_ns()
    with (output / (name + ".stdout")).open("xb") as stdout, (output / (name + ".stderr")).open("xb") as stderr:
        try:
            process = subprocess.Popen(argv, stdout=stdout, stderr=stderr)
            record["launched"] = True
            record["actual_popen_wait"] = process.wait(timeout=timeout)
        except BaseException:
            failure = traceback.format_exc()
            record["timed_out"] = isinstance(sys.exception(), subprocess.TimeoutExpired)
        finally:
            if process is not None and process.returncode is None:
                try:
                    process.kill()
                    record["actual_popen_wait"] = process.wait(timeout=5)
                except BaseException:
                    record["cleanup_failure"] = traceback.format_exc()
            stdout.flush(); os.fsync(stdout.fileno())
            stderr.flush(); os.fsync(stderr.fileno())
    record.update(elapsed_ns=time.monotonic_ns() - started,
                  stdout=identity(output / (name + ".stdout")), stderr=identity(output / (name + ".stderr")))
    if failure is not None:
        record["failure"] = failure
    require(failure is None and record["actual_popen_wait"] == 0, "External command really completed: " + name)
    return (output / (name + ".stdout")).read_bytes()


def dependencies(path):
    text = Path(path).read_text().replace("\\\n", " ")
    require(text.startswith("capture:") and "\x00" not in text, "Explicit GCC dependency target")
    names = shlex.split(text[len("capture:"):])
    require(1 <= len(names) <= 256, "Bounded full system-header dependency inventory")
    result = {}
    for name in names:
        spelling = str(Path(name).absolute())
        actual = Path(name).resolve()
        result[spelling] = dict(resolved=str(actual), identity=identity(actual))
    return result


def build_hia(plan, output, record):
    compiler, kernel = Path(plan["compiler"]).resolve(), Path(plan["kernel_source"]).resolve()
    require(not any(name == "hepta" or name.startswith("hepta.") for name in sys.modules)
            and "ordered_actor_codegen" not in sys.modules and "hia_builder" not in sys.modules,
            "Fresh process has no installed or cached HIA/compiler generator")
    sys.path[:0] = [str(kernel), str(compiler)]
    from ordered_actor_codegen import generate
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import emit_program_machine, compile_program_machine
    from hepta.hia_native_byte_abi import MAX_EXTENT
    require(MAX_EXTENT == 1 << 20, "Original normal ABI ceiling is unchanged")
    mapping = {(str(compiler / "hepta" / filename), function): key for filename, function, key in (
        ("hia_agent_assembly.py", "assemble_program", "assemble"),
        ("hia_program.py", "verify_program", "verify"),
        ("hia_program_native.py", "emit_program_machine", "emit"),
        ("hia_program_native.py", "compile_program_machine", "compile"))}
    observed, commands = {key: 0 for key in ENTRIES}, []
    record["hia_entry_observations"] = observed
    record["hia_commands"] = commands
    def observe(frame, event, arg):
        if event == "call":
            key = mapping.get((frame.f_code.co_filename, frame.f_code.co_name))
            if key is not None:
                observed[key] += 1
                require(observed[key] <= ENTRIES[key], "Frozen HIA compiler entry cap")
    require(sys.getprofile() is None, "No inherited profiler")
    sys.setprofile(observe)
    try:
        record["generate_started"] = True
        source = generate().encode()
        record["generate_returned"] = True
        save(output / "source.hia", source, raw=True)
        program = assemble_program(source)
        core = json.loads(program.canonical_bytes)
        require(core["schema"] == "hepta.hia.program.fp64_words_research.v1"
                and [f["name"] for f in core["functions"]] == [EXPORT], "New actor's actual research Core")
        save(output / "CORE_PROGRAM.json", program.canonical_bytes, raw=True)
        image = emit_program_machine(program, foreign_buffer_exports=((EXPORT, 4096),))
        require(image.implementation_sha256 == COMPILER_IMPLEMENTATION
                and list(image.exports) == [EXPORT]
                and image.profile == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1",
                "The recovered compiler and exact chosen borrowed-byte export")
        save(output / "MACHINE_TEXT.bin", image.text_bytes, raw=True)
        save(output / "MACHINE_OBJECT.o", image.object_bytes, raw=True)
        result = compile_program_machine(image, program=program, output=output / "ordered_actor.so",
            linker=plan["tools"]["ld"], timeout_seconds=PLAN["hia_link_timeout_seconds"],
            parent_death_guard=True, command_log=commands)
        require(observed == ENTRIES and result["exports"] == [EXPORT]
                and result["foreign_buffer_exports"] == [[EXPORT, 4096]]
                and set(result["binary_inventory"]["unresolved_imports"]) <= {"abort"}
                and len(commands) == 2 and all(c["status"] == "completed" and c["returncode"] == 0 for c in commands),
                "One actual HIA build, exact entry counts and two actual ld commands")
        require(identity(output / "ordered_actor.so") ==
                {"bytes": result["artifact_bytes"], "sha256": result["artifact_sha256"]},
                "Actual resulting HIA ELF bytes")
        save(output / "HIA_BUILD.json", result)
        record["hia_build"] = result
    finally:
        sys.setprofile(None)
        save(output / "HIA_COMMANDS.json", commands)


def build_capture(plan, output, record):
    log, cc = [], plan["tools"]["cc"]
    record["c_commands"] = log
    version = command([cc, "--version"], output, "cc_version", log, 10)
    target = command([cc, "-dumpmachine"], output, "cc_target", log, 10).decode().strip()
    require(b"gcc" in version.lower() and target in ("x86_64-linux-gnu", "x86_64-pc-linux-gnu"),
            "The frozen GNU C toolchain targets this exact ABI family")
    source = HERE / "fenv_capture.c"
    try:
        with tempfile.TemporaryDirectory(prefix="owned-cc-tools-", dir=output) as prefix:
            # No global tool modification: these temporary task-owned names point
            # exclusively to the already authenticated binaries.
            for role in ("cc1", "collect2", "as", "ld"):
                os.symlink(plan["tools"][role], Path(prefix) / role)
            selection = ["-B", prefix + os.sep]
            command([cc, *selection, *C_FLAGS, "-M", "-MT", "capture", "-MF",
                     str(output / "capture.pre.d"), str(source)], output, "cc_dependencies", log)
            before = dependencies(output / "capture.pre.d")
            needed = {str(source.resolve()), *[str(Path(p).resolve()) for p in plan["headers"].values()]}
            require(needed <= {v["resolved"] for v in before.values()}, "Actual C source and fenv headers present")
            save(output / "C_DEPENDENCIES_BEFORE.json", before)
            command([cc, *selection, *C_FLAGS, "-v", "-MD", "-MT", "capture", "-MF",
                str(output / "capture.compiled.d"), "-shared", str(source), "-lm",
                "-Wl,-z,defs,-z,noexecstack,-z,relro,-z,now,--build-id=none",
                "-o", str(output / "fenv_capture.so")], output, "cc_build", log)
            after = dependencies(output / "capture.compiled.d")
            require(before == after and all(str((Path(prefix) / role).resolve()) ==
                    str(Path(plan["tools"][role]).resolve()) for role in ("cc1", "collect2", "as", "ld")),
                    "Full actual header dependency graph/bytes and selected binaries unchanged")
            save(output / "C_DEPENDENCIES_AFTER.json", after)
        require(len(log) == 4 and all(v["actual_popen_wait"] == 0 and not v["timed_out"] for v in log),
                "Exactly four successful C tool commands")
        raw = (output / "fenv_capture.so").read_bytes()
        require(raw[:6] == b"\x7fELF\x02\x01"
                and int.from_bytes(raw[16:18], "little") == 3
                and int.from_bytes(raw[18:20], "little") == 62, "Actual ELF64 little-endian x86_64 shared helper")
        record["capture_elf"] = identity(output / "fenv_capture.so")
    finally:
        save(output / "C_COMMANDS.json", log)


def main():
    args = arguments()
    plan = read_json(args.plan)
    output = new_output(args.output, plan)
    record = dict(schema="hepta.ordered-f64-actor.build.v1", publication=args.publication,
        source_freeze_sha256=args.freeze_sha256, automatic_retry=False, native_calls=0,
        model_calls=0, passed=False, exit_code=1)
    save(output / "START.json", record)
    started = time.monotonic_ns()
    try:
        require(shutil.disk_usage(output).free >= PLAN["output_reserve_bytes"], "Actual build/evidence disk reserve")
        plan, frozen, before = verify(args)
        record["identity_before"] = before
        build_hia(plan, output, record)
        build_capture(plan, output, record)
        _, _, after = verify(args)
        record["identity_after"] = after
        require(before == after, "All published sources/host/retained inputs unchanged through both builds")
        record.update(passed=True, exit_code=0)
    except BaseException:
        record["first_failure"] = traceback.format_exc()
    record["elapsed_ns"] = time.monotonic_ns() - started
    save(output / "RESULT.json", record)
    seal(output, record["passed"])
    print(json.dumps({"passed": record["passed"], "exit_code": record["exit_code"]}), flush=True)
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())

