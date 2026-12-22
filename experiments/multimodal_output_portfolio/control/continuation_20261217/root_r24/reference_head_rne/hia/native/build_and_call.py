"""Direct HIA reference-head build and calls from one immutable portable source tree.

The installed MCP worker and its selected owners are outside this profile.
No environment selection is removed, no official source is modified, and no
failed verification or native call is replaced by the independent JS oracle.
"""
import base64
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-hia-reference-head-native-v1")
SCOPE = "tools/research/hia_reference_head_rne_v1"
FOREIGN_EXPORTS = (("reference_head_rne", 208896), ("reference_primitive_rne", 12))
START = time.monotonic()
CPU_START = time.process_time()
MAX_INPUT = 1024 * 1024
MAX_FILE = 16 * 1024 * 1024


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest(),
    }


def exact(row):
    return {name: row[name] for name in ("bytes", "sha256", "git_blob")}


def canonical(value):
    return (
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()


def check():
    need(time.monotonic() < DEADLINE, "shared absolute native work deadline")
    need(time.process_time() - CPU_START < 55, "native worker CPU deadline")


def read(path, maximum=MAX_FILE):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        need(
            stat.S_ISREG(before.st_mode)
            and 0 <= before.st_size <= maximum
            and before.st_uid == os.geteuid()
            and before.st_nlink == 1
            and stat.S_IMODE(before.st_mode) & 0o077 == 0,
            "ordinary private bounded task file",
        )
        data = bytearray()
        while len(data) <= maximum:
            block = os.read(descriptor, min(65536, maximum + 1 - len(data)))
            if not block:
                break
            data.extend(block)
        after = os.fstat(descriptor)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(
            len(data) == before.st_size
            and len(data) <= maximum
            and tuple(getattr(before, x) for x in fields)
            == tuple(getattr(after, x) for x in fields),
            "stable complete task file",
        )
        return bytes(data)
    finally:
        os.close(descriptor)


def save(name, raw):
    need(
        type(name) is str
        and "/" not in name
        and "\\" not in name
        and name not in ("", ".", "..")
        and len(raw) <= MAX_FILE,
        "bounded single worker result",
    )
    path = RUN / name
    descriptor = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
        0o600,
    )
    try:
        with os.fdopen(descriptor, "wb", closefd=False) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(descriptor)
    finally:
        os.close(descriptor)
    need(read(path) == raw, "whole worker publication readback")
    return {"path": str(path.relative_to(ROOT)), **pin(raw)}


def no_selection():
    keys = sorted(key for key in os.environ if key.startswith("HEPTA_HIA_"))
    need(not keys, "portable source profile refuses present HEPTA_HIA_* keys")
    return {"all_HEPTA_HIA_keys_absent": True, "environment_modified": False}


def source_state():
    check()
    actual = []
    for directory, subdirectories, filenames in os.walk(COMPILER, followlinks=False):
        need(len(subdirectories) <= 2 and len(filenames) <= 300, "bounded source layout")
        for name in subdirectories:
            path = Path(directory) / name
            info = path.lstat()
            need(
                stat.S_ISDIR(info.st_mode)
                and not path.is_symlink()
                and info.st_uid == os.geteuid()
                and stat.S_IMODE(info.st_mode) & 0o077 == 0,
                "private source directory without aliases",
            )
        for name in filenames:
            path = Path(directory) / name
            relative = path.relative_to(COMPILER).as_posix()
            need(relative in SOURCE_PINS, "no extra compiler file or cached bytecode")
            actual.append({"path": relative, **pin(read(path, 1024 * 1024))})
    actual.sort(key=lambda row: row["path"])
    wanted = [{"path": row["path"], **exact(row)} for row in MANIFEST["files"]]
    need(actual == wanted and len(actual) == 298, "all fixed compiler source bytes")
    need(not (COMPILER / "hepta" / "_data").exists(), "original portable checkout has no package bundle")
    need(not list(COMPILER.glob("*.dist-info")), "source profile is not an installed wheel")
    check()
    return actual


def loaded_sources():
    rows = []
    for name, module in sorted(sys.modules.items()):
        if name != "hepta" and not name.startswith("hepta."):
            continue
        source = Path(module.__file__)
        need(
            source.is_absolute()
            and source.resolve(strict=True) == source
            and source.suffix == ".py"
            and type(module.__loader__).__name__ == "SourceFileLoader"
            and module.__spec__.origin == str(source),
            "actual ordinary HIA source-module origin",
        )
        relative = source.relative_to(COMPILER).as_posix()
        need(relative in SOURCE_PINS, "loaded HIA module belongs to frozen checkout")
        observed = pin(read(source, 1024 * 1024))
        need(observed == exact(SOURCE_PINS[relative]), "loaded HIA module source unchanged")
        rows.append({"module": name, "source": relative, **observed})
    need(rows and rows[0]["module"] == "hepta", "actual source package loaded")
    return rows


def loaded_binding_checks():
    from hepta import hia_loaded_source

    checks = {}
    for name in (
        "hepta.hia_loaded_source",
        "hepta.hia_native_admission_io",
        "hepta.hia_json_preflight_native",
    ):
        identity = hia_loaded_source.loaded_source_identity(name, ())
        for filename, digest in identity.items():
            need(
                SOURCE_PINS["hepta/" + filename]["sha256"] == digest,
                "official executed-code/source identity",
            )
        checks[name] = identity
    return checks


need(len(sys.argv) == 4 and Path(sys.argv[1]) == ROOT, "fixed worker arguments")
DEADLINE = float(sys.argv[3])
need(math.isfinite(DEADLINE) and 0 < DEADLINE - START <= 180, "bounded absolute deadline")
need(
    sys.flags.isolated == 1
    and sys.flags.no_site == 1
    and sys.flags.dont_write_bytecode == 1
    and sys.pycache_prefix is None,
    "fresh isolated source-only Python process",
)
need(
    sys.platform == "linux"
    and platform.machine().lower() in ("x86_64", "amd64")
    and os.getuid() == os.geteuid()
    and os.geteuid() != 0,
    "ordinary Linux x86_64 account",
)
need(ROOT.resolve(strict=True) == ROOT, "unaliased task root")
raw_input = read(ROOT / "INPUT.json", MAX_INPUT)
need(pin(raw_input)["sha256"] == sys.argv[2], "complete input identity")
CFG = json.loads(raw_input)
need(
    CFG["schema"] == "hepta.hia.reference-head.native-input.v1"
    and CFG["root"] == str(ROOT),
    "fixed new HIA input protocol",
)
RUN = ROOT / "run"
COMPILER = ROOT / "compiler"
raw_manifest = read(ROOT / "COMPILER_MANIFEST.json", 1024 * 1024)
need(pin(raw_manifest) == exact(CFG["source_bundle"]), "complete fixed source manifest")
MANIFEST = json.loads(raw_manifest)
SOURCE_PINS = {row["path"]: row for row in MANIFEST["files"]}
need(len(SOURCE_PINS) == 298, "unique complete source map")
check()
commands = []
record = {
    "schema": "hepta.hia.reference-head.build-call-result.v1",
    "input": pin(raw_input),
    "source_manifest": pin(raw_manifest),
    "official_source_commit": "722e00d07d10ecc9546f5f2ec8a0de9733781fb5",
    "portable_source_profile": True,
    "installed_MCP_owner_qualified": False,
    "old_MKL_uniform_bridge_closed": False,
    "verify_succeeded": False,
    "emit_succeeded": False,
    "compile_succeeded": False,
    "native_calls_succeeded": False,
    "successful": False,
    "commands": commands,
    "full_model_calls": 0,
    "training_calls": 0,
    "package_installs": 0,
}
exit_code = 1

try:
    record["selection_before"] = no_selection()
    need(
        not any(name == "hepta" or name.startswith("hepta.") for name in sys.modules),
        "no inherited HIA package in this fresh worker",
    )
    record["source_before"] = save("SOURCE_BEFORE.json", canonical(source_state()))
    inputs = {row["path"]: row for row in CFG["files"]}
    for path, row in inputs.items():
        need(
            pin(read(ROOT / "tested" / path, 1024 * 1024)) == exact(row),
            "complete source/data input before imports",
        )
    need(
        pin(read(Path(__file__), 1024 * 1024))
        == exact(inputs[SCOPE + "/build_and_call.py"]),
        "actual complete build worker source",
    )
    sys.path.insert(0, str(COMPILER))
    import hepta
    from hepta import hia_default_native
    from hepta import hia_default_native_pin
    from hepta.hia_program import verify_program
    from hepta.hia_program_native import compile_program_machine, emit_program_machine

    need(
        Path(hepta.__file__) == COMPILER / "hepta" / "__init__.py"
        and hia_default_native_pin.RELEASE_PIN is None
        and hia_default_native.capture_default_bundle() is None,
        "unchanged official portable-source default admission",
    )
    submitted = read(ROOT / "tested" / SCOPE / "reference_head.core.json", 1024 * 1024)
    program = verify_program(submitted)
    check()
    need(
        program.structured_bytes is None
        and json.loads(program.canonical_bytes) == json.loads(submitted),
        "official primitive-Core verification preserves the exact submitted document",
    )
    verification = program.report()
    need(
        verification["ok"] is True
        and verification["functions_checked"] == 15
        and verification["blocks_checked"] == 128
        and verification["claims"]["linear_resources_and_loan_provenance_checked"] is True,
        "official full Core/type/ownership verification",
    )
    record["submitted_core"] = pin(submitted)
    record["canonical_core_file"] = save("VERIFIED_CORE.json", program.canonical_bytes)
    record["verification_file"] = save("VERIFICATION.json", canonical(verification))
    record["verify_succeeded"] = True
    record["executed_source_bindings_before"] = loaded_binding_checks()
    record["loaded_sources_after_verify"] = loaded_sources()
    check()
    image = emit_program_machine(
        program,
        target="x86_64-unknown-linux-gnu",
        machine_plan=None,
        foreign_buffer_exports=FOREIGN_EXPORTS,
    )
    check()
    need(
        image.profile == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1"
        and image.target == "x86_64-unknown-linux-gnu"
        and image.foreign_buffer_exports == FOREIGN_EXPORTS
        and image.exports == ("reference_head_rne", "reference_primitive_rne")
        and image.machine_plan_sha256 is None,
        "exact official explicit borrowed-byte profile",
    )
    need(
        image.sha256 == hashlib.sha256(image.object_bytes).hexdigest()
        and image.core_sha256 == program.sha256
        and image.input_sha256 == program.input_sha256,
        "actual generated object bound to officially checked Core",
    )
    record["object_file"] = save("GENERATED.o", image.object_bytes)
    record["machine_text_file"] = save("GENERATED.text", image.text_bytes)
    record["image"] = {
        "profile": image.profile,
        "target": image.target,
        "exports": list(image.exports),
        "foreign_buffer_exports": [list(row) for row in image.foreign_buffer_exports],
        "core_sha256": image.core_sha256,
        "input_sha256": image.input_sha256,
        "implementation_sha256": image.implementation_sha256,
        "function_frames": [list(row) for row in image.function_frames],
        "machine_plan_sha256": None,
    }
    need(len(image.function_frames) == 15, "all actual function frames recorded")
    record["emit_succeeded"] = True
    record["loaded_sources_after_emit"] = loaded_sources()
    check()
    library_path = RUN / "reference-head.so"
    receipt = compile_program_machine(
        image,
        program=program,
        output=library_path,
        kind="shared",
        linker=CFG["linker"],
        command_log=commands,
        machine_plan=None,
        parent_death_guard=True,
        timeout_seconds=min(90.0, DEADLINE - time.monotonic()),
    )
    check()
    need(
        receipt["ok"] is True
        and receipt["status"] == "native_emitted_not_executed"
        and receipt["profile"] == image.profile
        and receipt["toolchain"]["mode"] == "gnu-ld"
        and receipt["parent_death_guarded_linker"] is True
        and receipt["claims"]["standalone_core_reverified"] is True
        and receipt["claims"]["native_execution_qualified"] is False
        and receipt["claims"]["fallback_used"] is False
        and receipt["claims"]["llvm_codegen_used"] is False
        and receipt["claims"]["assembler_used"] is False
        and receipt["foreign_buffer_exports"] == [list(row) for row in FOREIGN_EXPORTS],
        "official re-emission/link/publication receipt with unchanged claim boundary",
    )
    need(
        len(commands) == 2
        and all(row["status"] == "completed" and row["returncode"] == 0 for row in commands)
        and all(
            row["stdout_complete"] is True and row["stderr_complete"] is True
            for row in commands
        ),
        "complete successful actual GNU ld version and linkage logs",
    )
    library_bytes = read(library_path)
    library_pin = pin(library_bytes)
    need(
        receipt["artifact_sha256"] == library_pin["sha256"]
        and receipt["artifact_bytes"] == library_pin["bytes"],
        "whole actual shared-library identity",
    )
    record["compile_receipt_file"] = save("COMPILE.json", canonical(receipt))
    record["library"] = {"path": str(library_path.relative_to(ROOT)), **library_pin}
    record["compile_succeeded"] = True
    record["loaded_sources_after_compile"] = loaded_sources()
    no_selection()
    check()

    caller_path = ROOT / "tested" / SCOPE / "native_calls.py"
    need(
        pin(read(caller_path, 1024 * 1024)) == exact(inputs[SCOPE + "/native_calls.py"])
        and inputs[SCOPE + "/native_calls.py"]["git_blob"]
        == "af6875dea600be1a919c562677b92c1bc4840369",
        "unchanged independently reviewed actual native caller",
    )
    caller_spec = importlib.util.spec_from_file_location("hia_reference_native_calls", caller_path)
    need(caller_spec is not None and caller_spec.loader is not None, "ordinary pinned caller loader")
    caller = importlib.util.module_from_spec(caller_spec)
    caller_spec.loader.exec_module(caller)
    parameters = read(ROOT / "tested" / SCOPE / "THETA0_IMAGE_HEAD.f32", 208896)
    primitives = read(ROOT / "tested" / SCOPE / "PRIMITIVES.tsv", 100000).decode()
    activations = read(ROOT / "tested" / SCOPE / "ACTIVATIONS.tsv", 20000).decode()
    heads = json.loads(read(ROOT / "tested" / SCOPE / "HEAD_CASES.json", 100000))
    result = caller.qualify_library(
        library_path,
        library_pin,
        parameters,
        primitives,
        activations,
        heads,
        RUN,
        check,
    )
    check()
    need(
        result["successful"] is True
        and result["native_executed"] is True
        and result["tests_run"] == 5
        and result["counters"] == {
            "native_calls": 3184,
            "primitive_rows": 2580,
            "activation_rows": 583,
            "arithmetic_error_rows": 711,
            "head_cases": 4,
            "core_error_cases": 13,
            "abi_cases": 4,
        },
        "all five actual HIA methods and fixed call inventory",
    )
    for index, head in enumerate(heads):
        actual = read(RUN / ("response-" + str(index) + ".bin"), 12292)
        wanted = base64.b64decode(head["response_base64"].strip(), validate=True)
        need(
            len(actual) == 12292
            and actual == wanted
            and pin(actual) == exact(head["response_pin"]),
            "whole actual response equals independent exact oracle",
        )
    record["call_result"] = result
    record["native_calls_succeeded"] = True
    record["selection_after"] = no_selection()
    record["executed_source_bindings_after"] = loaded_binding_checks()
    need(
        record["executed_source_bindings_after"] == record["executed_source_bindings_before"],
        "official executed source checks unchanged",
    )
    record["loaded_sources_after_calls"] = loaded_sources()
    record["source_after"] = save("SOURCE_AFTER.json", canonical(source_state()))
    need(
        read(RUN / "SOURCE_BEFORE.json") == read(RUN / "SOURCE_AFTER.json"),
        "all compiler source and ABI resources unchanged",
    )
    for path, row in inputs.items():
        need(
            pin(read(ROOT / "tested" / path, 1024 * 1024)) == exact(row),
            "all tested sources/data unchanged after actual calls",
        )
    need(pin(read(library_path)) == library_pin, "actual linked library unchanged")
    check()
    record["successful"] = True
    exit_code = 0
except BaseException as error:
    record["error"] = {"type": type(error).__name__, "message": str(error)}
    traceback.print_exc()
finally:
    record["worker_wall_seconds"] = time.monotonic() - START
    record["worker_cpu_seconds"] = time.process_time() - CPU_START
    record["limits"] = {
        name: list(resource.getrlimit(getattr(resource, name)))
        for name in ("RLIMIT_AS", "RLIMIT_CPU", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_CORE")
    }
    if time.monotonic() >= DEADLINE or time.process_time() - CPU_START >= 55:
        record["successful"] = False
        record["deadline_exhausted_before_publication"] = True
        exit_code = 1
    record["exit_code"] = exit_code
    record["linker_log_files"] = []
    for index, command in enumerate(commands):
        for stream in ("stdout", "stderr"):
            key = stream + "_hex"
            if key not in command:
                continue
            raw = bytes.fromhex(command[key])
            need(len(raw) <= 1024 * 1024, "bounded complete or marked-partial linker log")
            row = save("linker-" + str(index) + "." + stream, raw)
            row["complete"] = command[stream + "_complete"]
            row["declared_total_bytes"] = command[stream + "_total_bytes"]
            record["linker_log_files"].append(row)
    record["commands_file"] = save("LINKER_COMMANDS.json", canonical(commands))
    result_file = save("BUILD_CALL_RESULT.json", canonical(record))
    print(
        json.dumps(
            {"result": result_file, "successful": record["successful"], "exit_code": exit_code},
            sort_keys=True,
        ),
        flush=True,
    )
    need(time.monotonic() < DEADLINE, "shared native deadline after final result flush")
    need(time.process_time() - CPU_START < 55, "native worker CPU deadline after final flush")
raise SystemExit(exit_code)
