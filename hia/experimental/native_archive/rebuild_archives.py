"""Rebuild a selected qualified object's archives through HIA and link them.

This is a separate archive-stage entry, not a replacement native-build receipt.
It preserves the selected input build as historical object-compilation evidence.
Python owns orchestration/receipts and GNU ld owns linking. No ar is invoked.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess

from archive_stage import ArchiveEmitter, sha
from build_kernel import REVISION, COMPILER_SHA256


def selected(path, expected):
    raw = path.read_bytes()
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected) or sha(raw) != expected:
        raise ValueError("selected input SHA256 differs: " + str(path))
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--kernel-build-sha256", required=True)
    parser.add_argument("--input-build", type=Path, required=True)
    parser.add_argument("--input-build-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build_path = args.input_build.resolve(strict=True)
    raw = selected(build_path, args.input_build_sha256)
    build = json.loads(raw)
    if (build.get("status") != "built" or build.get("compiler_fixed_point") is not True
            or build.get("compiler_sha256") != COMPILER_SHA256
            or build.get("toolchain", {}).get("revision") != REVISION
            or build.get("build_mode") not in ("native-selfhost", "native-selfhost-source-bundle-v1")
            or build.get("schema") not in ("codex.hia.native-build.v1", "codex.hia.native-build.v2")):
        raise ValueError("selected input is not a qualified pinned native object build")
    modules = build.get("modules")
    platform = build.get("platform_components")
    if (not isinstance(modules, dict) or not modules or len(modules) > 127
            or any(not re.fullmatch(r"[a-z][a-z0-9_]*", name) for name in modules)
            or not isinstance(platform, dict)
            or set(platform) not in ({"fd_transfer"}, {"fd_transfer", "fd_sync"})):
        raise ValueError("only pure modules plus the closed FD transfer/sync profiles are supported")
    root = build_path.parent
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    captured = {build_path: raw}
    emitter = ArchiveEmitter(args.kernel_build, args.kernel_build_sha256)
    receipt = {
        "schema": "codex.hia.experimental-native-archive-build.v1", "status": "running",
        "input_build": str(build_path), "input_build_sha256": sha(raw),
        "input_build_mode": build["build_mode"], "kernel_build_sha256": emitter.receipt_sha256,
        "kernel_library_sha256": emitter.library_sha256, "kernel_source_sha256": emitter.source_sha256,
        "driver_sha256": sha(Path(__file__).read_bytes()),
        "bridge_sha256": sha(Path(__file__).with_name("archive_stage.py").read_bytes()),
        "linker_sha256": sha(Path("/usr/bin/ld").read_bytes()),
        "native_owner": "ELF admission and deterministic GNU archive construction",
        "host_owner": "Python framing, sealed FFI loader, orchestration and receipts; GNU ld archive extraction and linking",
        "ar_invoked": False, "whole_native_delivery_qualified": False,
        "bootstrap": "reuse selected historical object compilation; no new bootstrap claimed",
        "artifacts": [],
    }
    try:
        for name in [*modules, *platform]:
            pure = name in modules
            abi = modules[name]["codex_link_abi"] if pure else platform[name]["fd_link_abi"]
            symbol = "codex_hia_" + name
            archive_name, library_name = "lib" + symbol + ".a", "lib" + symbol + ".so"
            if abi["symbol"] != symbol or abi["archive"] != archive_name or abi["library"] != library_name:
                raise ValueError("selected member identity differs")
            names = [name + ".namespaced.o"] if pure else [name + ".adapter.o", name + ".namespaced.o"]
            fields = ["object_sha256"] if pure else ["adapter_object_sha256", "policy_object_sha256"]
            if (pure and abi["object"] != names[0]) or (not pure and
                    (abi["adapter_object"] != names[0] or abi["policy_object"] != names[1])):
                raise ValueError("selected object path differs")
            objects = []
            for member, field in zip(names, fields):
                path = root / member
                data = selected(path, abi[field])
                captured[path] = data
                objects.append(data)
            old_archive = selected(root / archive_name, abi["archive_sha256"])
            old_library = selected(root / library_name, abi["library_sha256"])
            captured[root / archive_name] = old_archive
            captured[root / library_name] = old_library
            archive = emitter.archive(objects, "pure" if pure else "fd")
            if archive != old_archive:
                raise ValueError("HIA archive differs from selected original: " + name)
            target = output / archive_name
            target.write_bytes(archive)
            library = output / library_name
            command = ["/usr/bin/ld", "-m", "elf_x86_64", "-shared"]
            if not pure:
                command.append("-Bsymbolic")
            command += ["-z", "defs", "-z", "noexecstack", "-z", "relro", "-z", "now",
                        "--build-id=none"]
            if pure:
                command.append("--hash-style=gnu")
            command += ["--undefined=" + symbol, str(target), "-o", str(library)]
            process = subprocess.run(command, check=True, capture_output=True, timeout=60)
            linked = library.read_bytes()
            if linked != old_library:
                raise ValueError("archive search/link output differs from selected original: " + name)
            receipt["artifacts"].append({
                "module": name, "profile": "pure" if pure else "fd",
                "objects": [{"name": member, "sha256": sha(data), "bytes": len(data)}
                            for member, data in zip(names, objects)],
                "archive": archive_name, "archive_sha256": sha(archive), "archive_bytes": len(archive),
                "library": library_name, "library_sha256": sha(linked), "library_bytes": len(linked),
                "link_command": command, "link_stderr_sha256": sha(process.stderr),
                "archive_and_library_byte_equal": True,
                "extraction": "ordinary symbol-index search with --undefined; no --whole-archive",
            })
        if any(path.read_bytes() != data for path, data in captured.items()):
            raise ValueError("selected input artifact changed")
        receipt.update(status="built", inputs_unchanged=True,
                       input_artifacts={str(path): sha(data) for path, data in captured.items()})
    except BaseException as error:
        receipt.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        emitter.close()
        (output / "archive-build.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "built", "archives": len(receipt["artifacts"]),
                      "ordinary_archive_search_links": len(receipt["artifacts"]),
                      "receipt": str(output / "archive-build.json")}))


if __name__ == "__main__":
    main()
