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
import native_source_batches as batches

MODE = "native-selfhost-source-bundle-v1"
SCHEMA = "codex.hia.native-build.v2"
SOURCES = {
    "producer_driver_sha256": "native_source_producer.py",
    "producer_batches_driver_sha256": "native_source_batches.py",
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

def _unchanged(captured):
    if any(path.read_bytes() != raw for path, raw in captured.items()):
        raise ValueError("selected producer or local build inputs changed")


def _run_batch(sources, directory, values, captured, image, commands, template):
    """Run one original bounded package in its own sealed native process."""
    wire = package(sources)
    files = {"selection.json": values["config"], "producer.elf": values["producer"],
             "manifest.json": values["manifest"], "cold.json": values["cold_report"],
             "execution.elf": image, "sources.hiapack": wire}
    for name, raw in files.items():
        (directory / name).write_bytes(raw)
    receipt = {**template, "sources": {name: sha(raw) for name, raw in sources.items()}}
    fd = -1
    try:
        fd = os.memfd_create("codex-hia-native-producer", os.MFD_ALLOW_SEALING)
        with os.fdopen(os.dup(fd), "wb") as stream:
            stream.write(image)
        os.fchmod(fd, 0o500)
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, 15)
        if fcntl.fcntl(fd, fcntl.F_GET_SEALS) != 15 or os.pread(fd, len(image) + 1, 0) != image:
            raise ValueError("captured executable is not sealed and exact")
        argv = ["/proc/self/fd/" + str(fd), "build"]
        started = time.monotonic()
        result = subprocess.run(argv, input=wire, capture_output=True, env={"PATH": ""},
                                cwd=directory, pass_fds=(fd,), timeout=budget.LIMITS["wall_seconds"])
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
        _unchanged(captured)
        files["result.hiapack"] = result.stdout
        if any((directory / name).read_bytes() != raw for name, raw in files.items()):
            raise ValueError("native batch captured evidence changed")
        receipt.update({key: sha(files[name]) for key, name in EVIDENCE.items()})
        receipt.update(status="built", inputs_unchanged=True,
                       objects={name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in objects.items()})
    except BaseException as error:
        receipt.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        if fd >= 0:
            os.close(fd)
        receipt_sha = batches.write_receipt(directory / "producer-receipt.json", receipt)
    return objects, receipt_sha


def _component_stage(output, sources, objects, receipt_sha, compiler_sha):
    def stage(directory, name, actual_compiler, source, *, output_extension):
        if (directory != output or output_extension != ".o" or sources.get(name) != source
                or sha(Path(actual_compiler).read_bytes()) != compiler_sha):
            raise ValueError("native batch differs from requested component")
        obj = objects.pop(name)
        path = output / (name + ".o")
        path.write_bytes(obj)
        (output / (name + ".input.bin")).write_bytes(source)
        return path, {
            "schema": "codex.hia.native-source-compilation.v1", "case": name, "status": "produced",
            "transport": "sealed-native-source-cli", "producer_receipt_sha256": receipt_sha,
            "compiler_sha256": compiler_sha, "source_unchanged": True,
            "source_sha256": sha(source), "input_sha256": sha(source), "input_bytes": len(source),
            "produced_sha256": sha(obj), "produced_bytes": len(obj),
        }
    return stage


def compile_components(config_path, compiler, sources, output, *, text_builder=None):
    """Compile the complete inventory as closed original batches, with no fallback."""
    values, captured = select(config_path, compiler)
    root = Path(__file__).resolve().parent
    captured.update({root / name: (root / name).read_bytes() for name in SOURCES.values()})
    parts = batches.plan(sources, package)
    sources = dict(sources)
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
        "environment": {"PATH": ""},
    }
    receipt.update({key: sha(captured[root / name]) for key, name in SOURCES.items()})
    receipt.update({"budget_" + key: value for key, value in budget.LIMITS.items()})
    receipt_path = directory / "producer-receipt.json"
    try:
        if text_builder is None:
            image, commands = budget.wrap(values["producer"], directory)
        else:
            receipt.update(
                schema="codex.hia.native-source-producer.v4",
                entry_packing_backend="native-hia-producer-entry-window-v1",
                startup_text_backend="native-hia-elf-remainders-v1",
                host_owner="Python selection, Core precheck, packing transport, custody and receipts; GNU as for fixed startup adapter",
                native_owner="HIA launcher .text extraction, producer entry packing, source package admission and object compilation")
            image, commands = budget.wrap(values["producer"], directory, text_builder=text_builder,
                                          entry_packer=text_builder)
            receipt["launcher_text_recipe_sha256"] = text_builder.rows["launcher_text"]
            receipt["entry_packing_recipe_sha256"] = text_builder.rows["producer_entry_packing"]
            captured.update(text_builder.inputs)
        (directory / "execution.elf").write_bytes(image)
        receipt.update({key: sha((directory / name).read_bytes()) for key, name in batches.COMMON.items()})
        for name in batches.COMMON.values():
            captured[directory / name] = (directory / name).read_bytes()
        if len(parts) == 1:
            objects, receipt_sha = _run_batch(parts[0], directory, values, captured, image, commands, receipt)
        else:
            objects, receipt_sha = batches.execute(
                parts, sources, directory, receipt,
                lambda part, child: _run_batch(part, child, values, captured, image, commands, receipt),
                captured, lambda: _unchanged(captured), EVIDENCE, package)
        _unchanged(captured)
    except BaseException as error:
        failed = json.loads(receipt_path.read_bytes()) if receipt_path.exists() else receipt
        failed.update(status="failed", inputs_unchanged=False, error=type(error).__name__ + ": " + str(error))
        batches.write_receipt(receipt_path, failed)
        raise
    for name in (*EVIDENCE.values(), "producer-receipt.json") if len(parts) == 1 else ("producer-receipt.json",):
        captured[directory / name] = (directory / name).read_bytes()
    return _component_stage(output, sources, objects, receipt_sha, receipt["compiler_sha256"]), receipt_sha, captured
