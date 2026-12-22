"""Measure compiler, sysroot and explicit external link/runtime platform inputs."""

import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess

from network_host_predecessor16_source_qualified import platform_environment_selection
from source_qualified_predecessor16_evidence import RUSTC_SHA
from source_qualified_predecessor16_evidence import checked
from source_qualified_predecessor16_evidence import digest
from source_qualified_predecessor16_evidence import recheck
from source_qualified_predecessor16_evidence import regular
from source_qualified_predecessor16_evidence import require
from source_qualified_predecessor16_evidence import tree_files
from source_qualified_predecessor16_evidence import write_new


def dynamic_elf(path):
    with Path(path).open("rb") as stream:
        header = stream.read(64)
        if len(header) < 64 or header[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<H", header, 16)[0] not in (2, 3):
            return False
        offset = struct.unpack_from("<Q", header, 32)[0]
        extent, count = struct.unpack_from("<HH", header, 54)
        require(extent >= 56 and count < 65536, "unsupported ELF program header")
        stream.seek(offset)
        table = stream.read(extent * count)
        require(len(table) == extent * count, "truncated ELF program table")
        return any(struct.unpack_from("<I", table, index * extent)[0] == 2 for index in range(count))


def capture_platform(rustc, link_inputs, output, environment):
    rustc = Path(rustc).resolve(strict=True)
    output = Path(output)
    require(not output.exists(), "select a new platform capture directory")
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "wrong native platform")
    compiler_record = checked(rustc, RUSTC_SHA)
    output.mkdir()
    commands, external = [], {}

    def call(label, argv):
        result = subprocess.run(argv, env=environment, capture_output=True, timeout=30)
        logs = {}
        for name in ("stdout", "stderr"):
            path = output / (label + "." + name)
            with path.open("xb") as stream:
                stream.write(getattr(result, name))
            path.chmod(0o644)
            logs[name] = regular(path)
        row = {"label": label, "command": argv, "returncode": result.returncode,
               "timed_out": False, "timeout_seconds": 30, **logs}
        commands.append(row)
        require(result.returncode == 0, "platform command failed: " + label + ": " + result.stderr.decode(errors="replace"))
        return result.stdout.decode()

    verbose = call("rustc-verbose", [str(rustc), "--version", "--verbose"])
    require("release: 1.96.1\n" in verbose
            and "commit-hash: 31fca3adb283cc9dfd56b49cdee9a96eb9c96ffd\n" in verbose, "compiler version differs")
    sysroot = Path(call("rustc-sysroot", [str(rustc), "--print", "sysroot"]).strip()).resolve(strict=True)
    require(rustc == sysroot / "bin/rustc", "unexpected compiler sysroot")
    sysroot_before = tree_files(sysroot)
    tools = {}
    for name in ("cargo", "cc", "ld", "ar", "nm", "objcopy", "ldd", "bash", "sh"):
        value = str(rustc.with_name("cargo")) if name == "cargo" else shutil.which(name, path=environment["PATH"])
        require(value is not None, "required link/platform tool is absent: " + name)
        path = Path(value).resolve(strict=True)
        row = regular(path)
        tools[name] = row
        if not path.is_relative_to(sysroot):
            external[str(path)] = row
        if name not in ("sh", "bash"):
            call("version-" + name, [str(path), "--version"])
    for name in ("crt1.o", "Scrt1.o", "crti.o", "crtn.o", "crtbegin.o", "crtbeginS.o", "crtend.o", "crtendS.o",
                 "libgcc.a", "libgcc_s.so", "libc.so", "libc_nonshared.a", "libm.so"):
        path = Path(call("crt-" + name, [tools["cc"]["path"], "-print-file-name=" + name]).strip())
        require(path.is_absolute() and path.is_file(), "required CRT/library input was not resolved: " + name)
        path = path.resolve(strict=True)
        external[str(path)] = regular(path)
    for name in ("collect2", "as", "ld"):
        value = call("gcc-tool-" + name, [tools["cc"]["path"], "-print-prog-name=" + name]).strip()
        path = Path(value if Path(value).is_absolute() else shutil.which(value, path=environment["PATH"]) or "")
        require(path.is_absolute() and path.is_file(), "required GCC helper was not resolved")
        path = path.resolve(strict=True)
        external[str(path)] = regular(path)
    targets = {str(rustc), *(row["path"] for row in tools.values()), *(str(Path(path)) for path in link_inputs)}
    dynamic_names, resolution = set(), []
    for name in sorted(targets):
        path = Path(name).resolve(strict=True)
        if not dynamic_elf(path):
            continue
        text = call("ldd-" + digest(str(path).encode())[:20], [tools["ldd"]["path"], str(path)])
        require("not found" not in text, "unresolved actual platform dynamic dependency")
        dependencies = []
        for line in text.splitlines():
            row = line.strip()
            if not row or row == "statically linked":
                continue
            if row.startswith("linux-vdso.so."):
                dynamic_names.add(row.split()[0])
                continue
            match = re.fullmatch(r"(\S+) => (/\S+) \(0x[0-9a-fA-F]+\)", row)
            if match:
                library, location = match.groups()
            else:
                match = re.fullmatch(r"(/\S+) \(0x[0-9a-fA-F]+\)", row)
                require(match is not None, "unreviewed dynamic loader output: " + row)
                location = match.group(1)
                library = Path(location).name
            resolved = Path(location).resolve(strict=True)
            record = regular(resolved)
            dependencies.append({"name": library, "resolved_path": str(resolved), "sha256": record["sha256"]})
            dynamic_names.add(library)
            if not resolved.is_relative_to(sysroot):
                external[str(resolved)] = record
        resolution.append({"elf": str(path), "dependencies": dependencies})
    recheck([compiler_record, *external.values()])
    require(tree_files(sysroot) == sysroot_before, "complete compiler/sysroot changed during capture")
    report = {"schema": "codex.hia.source-qualified-owner16-platform.v1", "rustc": str(rustc),
              "rustc_sha256": RUSTC_SHA, "rustc_verbose": verbose, "sysroot": str(sysroot),
              "sysroot_inventory": sysroot_before, "tools": tools, "external_files": sorted(external.values(), key=lambda row: row["path"]),
              "resolved_dynamic_names": sorted(dynamic_names), "dynamic_resolution": resolution, "commands": commands,
              "platform": {"system": platform.system(), "machine": platform.machine(), "kernel_release": platform.release(),
                           "glibc": os.confstr("CS_GNU_LIBC_VERSION")},
              "scope": "Complete compiler/sysroot plus resolved tool, CRT and ELF runtime dependency bytes; kernel and hardware remain platform assumptions.",
              "selection_environment": platform_environment_selection(environment),
              "inputs_unchanged": True, "actual_ci_claimed": False}
    record = write_new(output / "PLATFORM.json", report)
    return report, record
