"""Explicit native source compilation; Python retains orchestration and custody."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import time

import native_producer_budget as budget

MODE = "native-selfhost-source-bundle-v1"
SCHEMA = "codex.hia.native-build.v2"
SOURCES = {
    "producer_driver_sha256": "native_source_producer.py",
    "producer_batches_driver_sha256": "native_source_batches.py",
    "producer_startup_driver_sha256": "native_source_startup.py",
    "producer_layout_batches_driver_sha256": "native_source_layout_batches.py",
    "producer_native_batches_cargo_helper_sha256": "cargo_native_source_batches.rs",
    "producer_budget_driver_sha256": "native_producer_budget.py",
    "producer_budget_source_sha256": "native_producer_budget.S",
    "producer_cargo_helper_sha256": "cargo_native_producer.rs",
}
EVIDENCE = {
    "config_sha256": "selection.json", "producer_sha256": "producer.elf",
    "producer_manifest_sha256": "manifest.json", "cold_report_sha256": "cold.json",
    "execution_image_sha256": "execution.elf", "source_package_sha256": "sources.hiapack",
    "result_sha256": "result.hiapack",
}

LIMIT, MEMBER_LIMIT = 64 << 20, 1 << 20
def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def package(sources):
    if not 1 <= len(sources) <= 128:
        raise ValueError("requires 1..128 modules")
    data = bytearray(b"HIAREL01" + struct.pack("<QQ", len(sources), 0))
    for name, raw in sources.items():
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,116}", name):
            raise ValueError("invalid module name")
        if type(raw) is not bytes or not 0 < len(raw) <= MEMBER_LIMIT:
            raise ValueError("source exceeds original 1 MiB bound")
        label = (name + ".hepta").encode("ascii")
        data += struct.pack("<QQQ", len(label), 0o400, len(raw)) + label + raw
    if len(data) > LIMIT:
        raise ValueError("package exceeds original 64 MiB bound")
    return bytes(data)

def unpack(raw):
    if not 24 <= len(raw) <= LIMIT or raw[:8] != b"HIAREL01":
        raise ValueError("invalid native package")
    count, reserved = struct.unpack_from("<QQ", raw, 8)
    if reserved or not 1 <= count <= 256:
        raise ValueError("invalid native header")
    at, rows = 24, {}
    for _ in range(count):
        if len(raw) - at < 24:
            raise ValueError("truncated native member")
        n, mode, size = struct.unpack_from("<QQQ", raw, at); at += 24
        if mode != 0o400 or not 1 <= n <= 127 or not 0 < size <= MEMBER_LIMIT or n + size > len(raw) - at:
            raise ValueError("native member outside original bounds")
        name = raw[at:at+n].decode("ascii"); at += n
        if name in rows or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            raise ValueError("invalid or duplicate native name")
        rows[name] = raw[at:at+size]; at += size
    if at != len(raw):
        raise ValueError("trailing native bytes")
    return rows

def select(config_path, compiler):
    from tools.build_hia_json_preflight import admit_cold_build

    config_path = Path(config_path).resolve(strict=True)
    captured = {config_path: config_path.read_bytes()}
    config = json.loads(captured[config_path])
    if set(config) != {"schema", "producer", "manifest", "cold_report"} or config["schema"] != "codex.hia.native-source-selection.v1":
        raise ValueError("explicit native producer selection is required")
    values = {}
    for key in ("producer", "manifest", "cold_report"):
        row = config[key]
        if (set(row) != {"path", "sha256"} or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
                or not Path(row["path"]).is_absolute()):
            raise ValueError("producer selection requires an absolute path and exact SHA256")
        path = Path(row["path"]).resolve(strict=True)
        raw = path.read_bytes()
        if sha(raw) != row["sha256"]:
            raise ValueError("selected " + key + " hash differs")
        captured[path] = values[key] = raw
    sources = admit_cold_build(Path(compiler).read_bytes(), values["cold_report"])
    manifest = json.loads(values["manifest"])
    if (manifest.get("schema") != "hepta.hia.source-build-bootstrap.v1"
            or manifest.get("status") != "NATIVE_SOURCE_BUILDER_BUILT"
            or manifest.get("source_manifest") != sources
            or manifest.get("compiler_sha256") != sha(Path(compiler).read_bytes())
            or manifest.get("executable_sha256") != sha(values["producer"])
            or manifest.get("cold_report_sha256") != sha(values["cold_report"])
            or manifest.get("native_self_repack_equal") is not True):
        raise ValueError("selected producer lacks matching official source and cold qualification")
    values["config"] = captured[config_path]
    return values, captured


def compile_components(config_path, compiler, sources, output, *, text_builder=None, source_framer=None):
    """Compile the complete inventory without enlarging an original package."""
    import native_source_batches as batches
    try:
        groups = batches.partition(sources)
    except ValueError:
        if len(sources) > 128:
            raise
        # Original single-package backends retain malformed-input admission
        # and its error ordering, including the selected HIA layout kernel.
        groups = None
    if groups is None or len(groups) == 1:
        return _compile_one(config_path, compiler, sources, output,
                            text_builder=text_builder, source_framer=source_framer)
    return batches.compile_components(config_path, compiler, sources, output, groups,
                                      compile_one=_compile_one, text_builder=text_builder,
                                      source_framer=source_framer)


def _compile_one(config_path, compiler, sources, output, *, text_builder=None, source_framer=None,
                 deadline_ns=None, shared_startup=None, layout_batch_index=None):
    """Compile a closed batch under the original limits, with no fallback."""
    values, captured = select(config_path, compiler)
    root = Path(__file__).resolve().parent
    captured.update({root / name: (root / name).read_bytes() for name in SOURCES.values()})
    wire = (package(sources) if source_framer is None else
            source_framer.package(sources) if layout_batch_index is None else
            source_framer.package_batch(sources, layout_batch_index))
    directory = output / "native-producer"
    directory.mkdir(mode=0o700)
    for key, name in (("config", "selection.json"), ("producer", "producer.elf"),
                      ("manifest", "manifest.json"), ("cold_report", "cold.json")):
        (directory / name).write_bytes(values[key])
    receipt = {
        "schema": "codex.hia.native-source-producer.v2", "status": "running",
        "compiler_sha256": sha(Path(compiler).read_bytes()), "build_mode": MODE,
        "budget_profile": budget.PROFILE, "limits": budget.LIMITS,
        "budget_scope": "one entire batch; per-member compiler buffers unchanged",
        "host_owner": "Python selection, Core precheck, framing, ELF entry wrapping, custody and receipts; GNU as/objcopy for fixed startup adapter",
        "native_owner": "HIA source package admission and object compilation",
        "startup_adapter_owner": "transitional fixed Linux assembly, not HIA",
        "runtime_python": False, "whole_native_delivery_qualified": False,
        "environment": {"PATH": ""}, "sources": {k: sha(v) for k, v in sources.items()},
    }
    receipt.update({key: sha(captured[root / name]) for key, name in SOURCES.items()})
    receipt.update({"budget_" + key: value for key, value in budget.LIMITS.items()})
    fd = -1
    try:
        if shared_startup is not None:
            from native_source_startup import consume
            image, commands, fields, startup_inputs = consume(shared_startup, values, directory)
            receipt.update(fields)
            captured.update(startup_inputs)
        elif text_builder is None:
            image, commands = budget.wrap(values["producer"], directory)
        else:
            receipt.update(
                schema="codex.hia.native-source-producer.v5",
                entry_packing_backend="native-hia-producer-entry-window-v1",
                startup_text_backend="native-hia-elf-remainders-v1",
                startup_object_backend="native-hia-elf-remainders-v1",
                runtime_startup_assembler=False,
                startup_adapter_owner="HIA fixed Linux startup-budget object emitter",
                host_owner="Python selection, Core precheck, packing transport, custody and receipts",
                native_owner="HIA startup-budget object emission, launcher .text extraction, producer entry packing, source package admission and object compilation")
            image, commands = budget.wrap(values["producer"], directory, text_builder=text_builder,
                                          entry_packer=text_builder)
            receipt["budget_object_recipe_sha256"] = text_builder.rows["budget_object"]
            receipt["budget_object_sha256"] = sha((directory / "budget.o").read_bytes())
            receipt["launcher_text_recipe_sha256"] = text_builder.rows["launcher_text"]
            if commands:
                raise ValueError("selected native startup object used a host assembler")
            receipt["entry_packing_recipe_sha256"] = text_builder.rows["producer_entry_packing"]
            captured.update(text_builder.inputs)
        if source_framer is not None:
            if text_builder is None:
                raise ValueError("native source layout requires the explicit native startup backend")
            receipt.update(
                schema="codex.hia.native-source-producer.v6",
                source_package_framing="native-hia-source-package-layout-v1",
                source_layout_recipe_sha256=source_framer.recipe_sha256,
                source_layout_kernel_receipt_sha256=source_framer.kernel_sha256,
                source_layout_image_sha256=source_framer.config["kernel_image_sha256"],
                legacy_package_called=False,
                host_owner="Python selection, Core precheck, opaque-byte transport, custody and receipts",
                native_owner="HIA source-package validation and layout, startup-budget object emission, launcher .text extraction, producer entry packing, package admission and object compilation")
            captured.update(source_framer.inputs)
        (directory / "execution.elf").write_bytes(image)
        (directory / "sources.hiapack").write_bytes(wire)
        fd = os.memfd_create("codex-hia-native-producer", os.MFD_ALLOW_SEALING)
        with os.fdopen(os.dup(fd), "wb") as stream:
            stream.write(image)
        os.fchmod(fd, 0o500)
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, 15)
        if fcntl.fcntl(fd, fcntl.F_GET_SEALS) != 15 or os.pread(fd, len(image) + 1, 0) != image:
            raise ValueError("captured executable is not sealed and exact")
        argv = ["/proc/self/fd/" + str(fd), "build"]
        started = time.monotonic()
        timeout = budget.LIMITS["wall_seconds"]
        if deadline_ns is not None:
            timeout = min(timeout, (deadline_ns - time.monotonic_ns()) / 1_000_000_000)
            if timeout <= 0:
                raise TimeoutError("complete source batch deadline expired before execution")
        result = subprocess.run(argv, input=wire, capture_output=True, env={"PATH": ""},
                                cwd=directory, pass_fds=(fd,), timeout=timeout)
        receipt.update(command=argv, returncode=result.returncode,
                       elapsed_seconds=time.monotonic() - started, seals=15,
                       startup_commands=commands, stderr_bytes=len(result.stderr))
        (directory / "result.hiapack").write_bytes(result.stdout)
        (directory / "stderr.log").write_bytes(result.stderr)
        if result.returncode or result.stderr:
            raise ValueError("native producer refused input")
        rows = unpack(result.stdout)
        if set(rows) != {k + suffix for k in sources for suffix in (".hepta", ".hepta.bin")}:
            raise ValueError("native result inventory differs")
        objects = {}
        for name, source in sources.items():
            obj = rows[name + ".hepta.bin"]
            if (rows[name + ".hepta"] != source or len(obj) < 64
                    or obj[:7] != b"\x7fELF\x02\x01\x01"
                    or struct.unpack_from("<HH", obj, 16) != (1, 62)):
                raise ValueError("native source or ELF object differs")
            objects[name] = obj
        if any(path.read_bytes() != raw for path, raw in captured.items()):
            raise ValueError("selected producer or local build inputs changed")
        receipt.update({key: sha((directory / name).read_bytes()) for key, name in EVIDENCE.items()})
        receipt.update(status="built", inputs_unchanged=True,
                       objects={name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in objects.items()})
    except BaseException as error:
        receipt.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        if fd >= 0:
            os.close(fd)
        receipt_path = directory / "producer-receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    receipt_sha = sha(receipt_path.read_bytes())

    def stage(directory, name, actual_compiler, source, *, output_extension):
        if (directory != output or output_extension != ".o" or sources.get(name) != source
                or sha(Path(actual_compiler).read_bytes()) != receipt["compiler_sha256"]):
            raise ValueError("native batch differs from requested component")
        obj = objects.pop(name)
        path = output / (name + ".o")
        path.write_bytes(obj)
        (output / (name + ".input.bin")).write_bytes(source)
        return path, {
            "schema": "codex.hia.native-source-compilation.v1", "case": name, "status": "produced",
            "transport": "sealed-native-source-cli", "producer_receipt_sha256": receipt_sha,
            "compiler_sha256": receipt["compiler_sha256"], "source_unchanged": True,
            "source_sha256": sha(source), "input_sha256": sha(source), "input_bytes": len(source),
            "produced_sha256": sha(obj), "produced_bytes": len(obj),
        }
    return stage, receipt_sha, captured
