"""Build the explicit FD platform component without changing pure HIA admission."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import native_archive_backend as archive_backend
from native_elf_shared_fd import emit as emit_shared_fd

from fd_archive import PROFILES, adapter_text, members

PROFILE = "inherited-fd-transfer-v1"
INPUTS = {
    "fd_build_driver_sha256": "fd_build.py",
    "fd_archive_helper_sha256": "fd_archive.py",
    "fd_cargo_helper_sha256": "cargo_fd_build.rs",
    "fd_elf_helper_sha256": "cargo_fd_elf.rs",
    "fd_adapter_source_sha256": "fd_transfer_syscalls.S",
    "fd_contract_sha256": "fd_transfer.contract.json",
    "fd_provenance_sha256": "fd_transfer.provenance.json",
}
FIELDS = (
    "module", "target", "mode", "revision", "profile", "symbol", "policy_symbol",
    "policy_object", "adapter_object", "archive", "policy_member", "adapter_member",
    "source_sha256", "toolchain_lock_sha256", "build_driver_sha256", "cargo_helper_sha256",
    *INPUTS, "policy_object_sha256", "policy_text_sha256", "adapter_object_sha256",
    "adapter_text_sha256", "archive_sha256", "compiler_sha256", "build_report_sha256",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def inputs(module):
    if module not in PROFILES:
        raise ValueError("unknown FD platform component")
    return {key: name.replace("fd_transfer", module) for key, name in INPUTS.items()}


def record_key(module, key):
    return key.replace("fd_", "fd_sync_", 1) if module == "fd_sync" and key in tuple(INPUTS)[4:] else key


def record_inputs(lock):
    components = lock.get("platform_components", [])
    if components not in ([], ["fd_transfer"], ["fd_transfer", "fd_sync"]):
        raise ValueError("unknown platform component inventory")
    result = {}
    for name in components:
        if lock.get(name + "_profile") != PROFILES[name][0]:
            raise ValueError("FD platform profile differs")
        result.update({record_key(name, key): path for key, path in inputs(name).items()})
    return result


def capture(root, lock):
    return {root / name: (root / name).read_bytes() for name in record_inputs(lock).values()}


def build(root, output, compiler, source, checked, compile_stage, inspect_object,
          inspect_symbols, object_source, text_section, *, archive_builder=None, naming_builder=None, shared_builder=None,
          module="fd_transfer"):
    profile, entry_symbol, policy_symbol, _, _ = PROFILES[module]
    if compiler is None:
        raise ValueError("FD platform component requires an actual native compiler")
    functions = checked.as_dict()["functions"]
    entry = functions[0]
    if (entry["name"] != "f0" or
            [v["type"] for v in entry["params"]] != ["readbuf", "mutbuf", "mutbuf"] or
            entry["returns"] != ["u32"] or checked.as_dict().get("exports", [])):
        raise ValueError("FD policy requires the closed borrowed-buffer entry")
    obj, receipt = compile_stage(output, module, compiler,
                                object_source(source, checked.as_dict()), output_extension=".o")
    inspection = inspect_object(obj.read_bytes())
    policy = output / (module + ".namespaced.o")
    adapter = output / (module + ".adapter.o")
    raw_adapter = output / (module + ".adapter.raw.o")
    archive = output / ("lib" + entry_symbol + ".a")
    library = output / ("lib" + entry_symbol + ".so")
    raw_library = output / (module + ".so")
    extra = {}
    commands = [
        ["objcopy", "--redefine-sym=f0=" + policy_symbol, str(obj), str(policy)],
        ["as", "--64", str(root / inputs(module)["fd_adapter_source_sha256"]), "-o", str(raw_adapter)],
        ["objcopy", "--redefine-sym=hia_fd_transfer_v1=" + entry_symbol,
         "--redefine-sym=hia_fd_transfer_policy_v1=" + policy_symbol, str(raw_adapter), str(adapter)],
        ["ld", "-m", "elf_x86_64", "-shared", "-Bsymbolic", "-z", "defs",
         "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
         str(adapter), str(policy), "-o", str(library)],
        ["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
         "-z", "relro", "-z", "now", "--build-id=none", str(obj), "-o", str(raw_library)],
    ]
    if shared_builder is not None:
        del commands[3:]  # HIA emits both complete FD shared libraries after object/archive custody.
    elif archive_builder is not None:
        del commands[3]  # Link the named library from the completed HIA archive below.
    if naming_builder is not None:
        extra["naming_recipe_sha256"] = naming_builder.emit(
            module, policy, obj, policy_symbol, "borrowed-buffers-u32-v1")
        del commands[0]
    executed = []
    for command in commands:
        if naming_builder is not None and command[0] == "as":
            extra["adapter_object_recipe_sha256"] = naming_builder.remainders.emit_fd_object(raw_adapter, module)
        elif module == "fd_sync" and command[:2] == ["objcopy", "--redefine-sym=hia_fd_transfer_v1=" + entry_symbol]:
            # This first-party adapter declares its final symbols in the bound source.
            adapter.write_bytes(raw_adapter.read_bytes())
        elif naming_builder is not None and command[:2] == ["objcopy", "--redefine-sym=hia_fd_transfer_v1=" + entry_symbol]:
            extra["adapter_naming_recipe_sha256"] = naming_builder.remainders.emit_fd_adapter(raw_adapter, adapter)
        else:
            subprocess.run(command, check=True, capture_output=True, timeout=60)
            executed.append(command)
    commands = executed
    policy_raw, adapter_raw = policy.read_bytes(), adapter.read_bytes()
    if (inspect_symbols(policy_raw, "ELF64", 62) !=
            {"defined": frozenset([policy_symbol]), "undefined": frozenset()}):
        raise ValueError("FD HIA policy has unexpected exports/imports")
    if (inspect_symbols(adapter_raw, "ELF64", 62) !=
            {"defined": frozenset([entry_symbol]), "undefined": frozenset([policy_symbol])}):
        raise ValueError("FD platform adapter has unexpected exports/imports")
    policy_text = text_section(policy_raw)
    if policy_text != text_section(obj.read_bytes()):
        raise ValueError("FD policy renaming changed HIA instructions")
    adapter_code = adapter_text(adapter_raw, module)
    if adapter_code != text_section(raw_adapter.read_bytes()):
        raise ValueError("FD adapter renaming changed platform instructions")
    if archive_builder is None:
        with tempfile.TemporaryDirectory(prefix=".fd-archive-", dir=output) as temp:
            parts = [Path(temp) / "adapter.o", Path(temp) / "policy.o"]
            for path, data in zip(parts, (adapter_raw, policy_raw)):
                path.write_bytes(data)
            subprocess.run(["ar", "crsD", str(archive), *map(str, parts)],
                           check=True, capture_output=True, timeout=60)
    else:
        extra["archive_recipe_sha256"] = archive_builder.emit(
            module, archive, [adapter_raw, policy_raw], "fd")
        if shared_builder is None:
            command = ["ld", "-m", "elf_x86_64", "-shared", "-Bsymbolic", "-z", "defs",
                       "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
                       "--undefined=" + entry_symbol, str(archive), "-o", str(library)]
            subprocess.run(command, check=True, capture_output=True, timeout=60)
            commands.append(command)
    archive_raw = archive.read_bytes()
    if members(archive_raw) != {"adapter.o/": adapter_raw, "policy.o/": policy_raw}:
        raise ValueError("FD archive members differ")
    if shared_builder is not None:
        extra["shared_raw_recipe_sha256"] = emit_shared_fd(
            shared_builder, module, "raw", raw_library, obj)
        extra["shared_named_recipe_sha256"] = emit_shared_fd(
            shared_builder, module, "namespaced", library, policy, adapter=adapter,
            archive=archive, archive_backend=archive_backend.MODE if archive_builder else archive_backend.LEGACY,
            archive_recipe=extra.get("archive_recipe_sha256"))
    return {
        **extra,
        "source_sha256": sha(source), "core_sha256": checked.sha256,
        "entry_profile": profile, "compilation": receipt, "object_inventory": inspection,
        "library_sha256": sha(raw_library.read_bytes()), "library_bytes": raw_library.stat().st_size,
        "build_status": "built_not_yet_behaviorally_verified",
        "fd_link_abi": {
            "symbol": entry_symbol, "policy_symbol": policy_symbol,
            "policy_object": policy.name, "adapter_object": adapter.name,
            "archive": archive.name, "library": library.name,
            "policy_member": "policy.o", "adapter_member": "adapter.o",
            "policy_object_sha256": sha(policy_raw), "policy_text_sha256": sha(policy_text),
            "adapter_object_sha256": sha(adapter_raw), "adapter_text_sha256": sha(adapter_code),
            "archive_sha256": sha(archive_raw), "library_sha256": sha(library.read_bytes()),
            "platform_commands": commands,
            **({"shared_recipe_sha256": extra["shared_named_recipe_sha256"]} if shared_builder else {}),
            **({"maximum_syscalls_per_step": 1} if module == "fd_transfer" else
               {"eintr_retry_owner": "HIA", "adapter_naming": "source-symbols-v1"}),
        },
    }


def write_receipt(output, record, report_hash, *, emitter=None):
    for name in record.get("platform_components", {}):
        _write_receipt(output, record, report_hash, name, emitter=emitter)


def receipt_fields(record, report_hash, name):
    """Return the original ordered fields for emission and custody comparison."""
    row = record["platform_components"][name]
    abi = row["fd_link_abi"]
    values = {
        "module": name, "target": record["toolchain"]["target"],
        "mode": record["build_mode"], "revision": record["toolchain"]["revision"],
        "profile": PROFILES[name][0], "source_sha256": row["source_sha256"],
        "build_report_sha256": report_hash,
        **{k: record[record_key(name, k)] for k in ("toolchain_lock_sha256", "build_driver_sha256",
                                  "cargo_helper_sha256", "compiler_sha256", *INPUTS)},
        **{k: abi[k] for k in ("symbol", "policy_symbol", "policy_object", "adapter_object",
                               "archive", "policy_member", "adapter_member", "policy_object_sha256",
                               "policy_text_sha256", "adapter_object_sha256", "adapter_text_sha256",
                               "archive_sha256")},
    }
    extra = archive_backend.link_fields(record, row)
    values.update(extra)
    version = record["schema"].rsplit(".", 1)[1]
    return version, [(key, values[key]) for key in (*FIELDS, *extra)]


def _write_receipt(output, record, report_hash, name, *, emitter=None):
    version, values = receipt_fields(record, report_hash, name)
    if emitter is not None:
        emitter.emit(output, name, version, values, report_hash)
        return
    raw = f"codex.hia.fd-static-link.{version}\n" + "".join(f"{key}={value}\n" for key, value in values)
    (output / (name + ".link")).write_text(raw, encoding="ascii")
