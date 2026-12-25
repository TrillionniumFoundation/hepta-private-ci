"""Build the explicit FD platform component without changing pure HIA admission."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import native_archive_backend as archive_backend

from fd_archive import ENTRY, POLICY, adapter_text, members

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


def capture(root, lock):
    components = lock.get("platform_components", [])
    if components not in ([], ["fd_transfer"]):
        raise ValueError("unknown platform component inventory")
    if not components:
        return {}
    if lock.get("fd_transfer_profile") != PROFILE:
        raise ValueError("FD platform profile differs")
    return {root / name: (root / name).read_bytes() for name in INPUTS.values()}


def build(root, output, compiler, source, checked, compile_stage, inspect_object,
          inspect_symbols, object_source, text_section, *, archive_builder=None, naming_builder=None):
    if compiler is None:
        raise ValueError("FD platform component requires an actual native compiler")
    functions = checked.as_dict()["functions"]
    entry = functions[0]
    if (entry["name"] != "f0" or
            [v["type"] for v in entry["params"]] != ["readbuf", "mutbuf", "mutbuf"] or
            entry["returns"] != ["u32"] or checked.as_dict().get("exports", [])):
        raise ValueError("FD policy requires the closed borrowed-buffer entry")
    obj, receipt = compile_stage(output, "fd_transfer", compiler,
                                object_source(source, checked.as_dict()), output_extension=".o")
    inspection = inspect_object(obj.read_bytes())
    policy = output / "fd_transfer.namespaced.o"
    adapter = output / "fd_transfer.adapter.o"
    raw_adapter = output / "fd_transfer.adapter.raw.o"
    archive = output / ("lib" + ENTRY + ".a")
    library = output / ("lib" + ENTRY + ".so")
    raw_library = output / "fd_transfer.so"
    extra = {}
    commands = [
        ["objcopy", "--redefine-sym=f0=" + POLICY, str(obj), str(policy)],
        ["as", "--64", str(root / INPUTS["fd_adapter_source_sha256"]), "-o", str(raw_adapter)],
        ["objcopy", "--redefine-sym=hia_fd_transfer_v1=" + ENTRY,
         "--redefine-sym=hia_fd_transfer_policy_v1=" + POLICY, str(raw_adapter), str(adapter)],
        ["ld", "-m", "elf_x86_64", "-shared", "-Bsymbolic", "-z", "defs",
         "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
         str(adapter), str(policy), "-o", str(library)],
        ["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
         "-z", "relro", "-z", "now", "--build-id=none", str(obj), "-o", str(raw_library)],
    ]
    if archive_builder is not None:
        del commands[3]  # Link the named library from the completed HIA archive below.
    if naming_builder is not None:
        extra["naming_recipe_sha256"] = naming_builder.emit(
            "fd_transfer", policy, obj, POLICY, "borrowed-buffers-u32-v1")
        del commands[0]
    executed = []
    for command in commands:
        if naming_builder is not None and command[0] == "as":
            extra["adapter_object_recipe_sha256"] = naming_builder.remainders.emit_fd_object(raw_adapter)
        elif naming_builder is not None and command[:2] == ["objcopy", "--redefine-sym=hia_fd_transfer_v1=" + ENTRY]:
            extra["adapter_naming_recipe_sha256"] = naming_builder.remainders.emit_fd_adapter(raw_adapter, adapter)
        else:
            subprocess.run(command, check=True, capture_output=True, timeout=60)
            executed.append(command)
    commands = executed
    policy_raw, adapter_raw = policy.read_bytes(), adapter.read_bytes()
    if (inspect_symbols(policy_raw, "ELF64", 62) !=
            {"defined": frozenset([POLICY]), "undefined": frozenset()}):
        raise ValueError("FD HIA policy has unexpected exports/imports")
    if (inspect_symbols(adapter_raw, "ELF64", 62) !=
            {"defined": frozenset([ENTRY]), "undefined": frozenset([POLICY])}):
        raise ValueError("FD platform adapter has unexpected exports/imports")
    policy_text = text_section(policy_raw)
    if policy_text != text_section(obj.read_bytes()):
        raise ValueError("FD policy renaming changed HIA instructions")
    adapter_code = adapter_text(adapter_raw)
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
            "fd_transfer", archive, [adapter_raw, policy_raw], "fd")
        command = ["ld", "-m", "elf_x86_64", "-shared", "-Bsymbolic", "-z", "defs",
                   "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
                   "--undefined=" + ENTRY, str(archive), "-o", str(library)]
        subprocess.run(command, check=True, capture_output=True, timeout=60)
        commands.append(command)
    archive_raw = archive.read_bytes()
    if members(archive_raw) != {"adapter.o/": adapter_raw, "policy.o/": policy_raw}:
        raise ValueError("FD archive members differ")
    return {
        **extra,
        "source_sha256": sha(source), "core_sha256": checked.sha256,
        "entry_profile": PROFILE, "compilation": receipt, "object_inventory": inspection,
        "library_sha256": sha(raw_library.read_bytes()), "library_bytes": raw_library.stat().st_size,
        "build_status": "built_not_yet_behaviorally_verified",
        "fd_link_abi": {
            "symbol": ENTRY, "policy_symbol": POLICY,
            "policy_object": policy.name, "adapter_object": adapter.name,
            "archive": archive.name, "library": library.name,
            "policy_member": "policy.o", "adapter_member": "adapter.o",
            "policy_object_sha256": sha(policy_raw), "policy_text_sha256": sha(policy_text),
            "adapter_object_sha256": sha(adapter_raw), "adapter_text_sha256": sha(adapter_code),
            "archive_sha256": sha(archive_raw), "library_sha256": sha(library.read_bytes()),
            "platform_commands": commands, "maximum_syscalls_per_step": 1,
        },
    }


def write_receipt(output, record, report_hash):
    if "fd_transfer" not in record.get("platform_components", {}):
        return
    row = record["platform_components"]["fd_transfer"]
    abi = row["fd_link_abi"]
    values = {
        "module": "fd_transfer", "target": record["toolchain"]["target"],
        "mode": record["build_mode"], "revision": record["toolchain"]["revision"],
        "profile": PROFILE, "source_sha256": row["source_sha256"],
        "build_report_sha256": report_hash,
        **{k: record[k] for k in ("toolchain_lock_sha256", "build_driver_sha256",
                                  "cargo_helper_sha256", "compiler_sha256", *INPUTS)},
        **{k: abi[k] for k in ("symbol", "policy_symbol", "policy_object", "adapter_object",
                               "archive", "policy_member", "adapter_member", "policy_object_sha256",
                               "policy_text_sha256", "adapter_object_sha256", "adapter_text_sha256",
                               "archive_sha256")},
    }
    extra = archive_backend.link_fields(record, row)
    values.update(extra)
    version = record["schema"].rsplit(".", 1)[1]
    raw = f"codex.hia.fd-static-link.{version}\n" + "".join(f"{k}={values[k]}\n" for k in (*FIELDS, *extra))
    (output / "fd_transfer.link").write_text(raw, encoding="ascii")
