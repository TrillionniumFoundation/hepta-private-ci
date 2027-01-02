"""Bind the normal NDU build's real artifacts; never load or execute native code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct

import fd_archive as fd
import owned_allocator_backend as owned

SCHEMA = "codex.hia.ndu-native-selfhost-custody.v1"
MAX_FILE_BYTES = 64 << 20
HELPERS = {
    "build_driver_sha256": "build.py",
    "cargo_helper_sha256": "cargo_build.rs",
    "owned_build_helper_sha256": "owned_allocator_backend.py",
    "owned_cargo_helper_sha256": "cargo_owned_build.rs",
    "owned_object_helper_sha256": "cargo_owned_object.rs",
}
LINK_FIELDS = (
    "module", "target", "mode", "revision", "symbol", "object", "archive",
    "archive_member", "source_sha256", "toolchain_lock_sha256", "build_driver_sha256",
    "cargo_helper_sha256", "object_sha256", "text_sha256", "archive_sha256",
    "compiler_sha256", "build_report_sha256",
)
FD_INPUTS = {
    "fd_build_driver_sha256": "fd_build.py", "fd_archive_helper_sha256": "fd_archive.py",
    "fd_cargo_helper_sha256": "cargo_fd_build.rs", "fd_elf_helper_sha256": "cargo_fd_elf.rs",
    "fd_adapter_source_sha256": "fd_transfer_syscalls.S",
    "fd_contract_sha256": "fd_transfer.contract.json", "fd_provenance_sha256": "fd_transfer.provenance.json",
}
FD_FIELDS = (
    "module", "target", "mode", "revision", "profile", "symbol", "policy_symbol",
    "policy_object", "adapter_object", "archive", "policy_member", "adapter_member",
    "source_sha256", "toolchain_lock_sha256", "build_driver_sha256", "cargo_helper_sha256",
    *FD_INPUTS, "policy_object_sha256", "policy_text_sha256", "adapter_object_sha256",
    "adapter_text_sha256", "archive_sha256", "compiler_sha256", "build_report_sha256",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON field: " + key)
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: require(False, "non-finite JSON: " + value))


def read(path):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= MAX_FILE_BYTES,
            "custody requires a bounded ordinary file: " + str(path))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(MAX_FILE_BYTES + 1)
        closed = os.fstat(stream.fileno())
    after = path.lstat()
    signatures = {(s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
                  for s in (before, opened, closed, after)}
    require(len(signatures) == 1 and len(raw) == before.st_size,
            "custody input changed while reading: " + str(path))
    return raw


def inventory(directory):
    result = {}
    for current, directories, files in os.walk(directory, followlinks=False):
        for name in directories:
            require(stat.S_ISDIR((Path(current) / name).lstat().st_mode),
                    "native inventory contains a redirected directory")
        for name in files:
            path = Path(current) / name
            raw = read(path)
            result[path.relative_to(directory).as_posix()] = {"bytes": len(raw), "sha256": sha(raw)}
            require(len(result) <= 20000, "native inventory exceeds custody bound")
    return result


def archive_members(raw, expected):
    require(raw.startswith(b"!<arch>\n"), "custody requires an ordinary archive")
    at, members, indexes = 8, {}, 0
    while at < len(raw):
        header = raw[at:at + 60]
        require(len(header) == 60 and header[58:] == b"\x60\n", "invalid archive header")
        name = header[:16].decode("ascii").rstrip(" ")
        digits = header[48:58].decode("ascii").strip(" ")
        require(digits and digits.isascii() and digits.isdigit(), "invalid archive length")
        size, start = int(digits), at + 60
        end = start + size
        require(end <= len(raw) and (not size % 2 or raw[end:end + 1] == b"\n"),
                "truncated archive member")
        if name == "/":
            indexes += 1
            require(indexes <= 1, "duplicate archive symbol index")
        else:
            require(name in expected and name not in members, "unexpected archive member")
            members[name] = raw[start:end]
        at = end + size % 2
    require(at == len(raw) and members == expected, "archive/object bytes differ")


def elf_text(raw):
    require(len(raw) >= 64 and raw[:8] == b"\x7fELF\x02\x01\x01\0", "invalid policy ELF")
    table = struct.unpack_from("<Q", raw, 40)[0]
    count, name_index = struct.unpack_from("<HH", raw, 60)
    require(0 < name_index < count and table + count * 64 <= len(raw), "invalid policy section table")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, table + index * 64) for index in range(count)]
    names = sections[name_index]
    require(names[4] + names[5] <= len(raw), "invalid policy section names")
    strings = raw[names[4]:names[4] + names[5]]
    selected = [row for row in sections if row[0] < len(strings)
                and strings[row[0]:].split(b"\0", 1)[0] == b".text"]
    require(len(selected) == 1, "policy requires exactly one text section")
    row, = selected
    require(row[4] + row[5] <= len(raw), "invalid policy text extent")
    return raw[row[4]:row[4] + row[5]]


def capture(hia, artifacts):
    hia, artifacts = Path(hia).resolve(strict=True), Path(artifacts).resolve(strict=True)
    before = inventory(artifacts)
    inputs = {}

    def bind(path, digest=None, size=None):
        path = Path(path)
        raw = read(path)
        identity = {"bytes": len(raw), "sha256": sha(raw)}
        require((digest is None or identity["sha256"] == digest)
                and (size is None or type(size) is int and len(raw) == size),
                "custody identity mismatch: " + str(path))
        require(str(path) not in inputs or inputs[str(path)] == identity,
                "custody input changed: " + str(path))
        inputs[str(path)] = identity
        return raw

    build_raw = bind(artifacts / "build.json")
    build, lock_raw = decode(build_raw), bind(hia / "toolchain.json")
    lock = decode(lock_raw)
    require(build["schema"] == "codex.hia.native-build.v1"
            and build["status"] == "built" and build["build_mode"] == "native-selfhost"
            and build["compiler_fixed_point"] is True
            and build["toolchain"] == lock and build["toolchain_lock_sha256"] == sha(lock_raw)
            and lock["target"] == "x86_64-unknown-linux-gnu",
            "expected the complete normal native-selfhost build")
    for field, expected in (("archive_backend", "gnu-ar-crsD"),
                            ("object_naming", "gnu-objcopy-f0"),
                            ("shared_linking", "gnu-ld-shared")):
        require(build[field] == expected, "NDU custody requires explicit GNU postprocessing")
    require("source_package_framing" not in build
            and not any(key.startswith("native_") and key.endswith("_receipt_sha256") for key in build),
            "normal custody cannot claim selected native-producer/backend receipts")
    require(owned.admitted_profile(lock, seed_only=False) == owned.PROFILE
            and build["gaussian_pairwise_allocator_profile"] == owned.PROFILE,
            "explicit locked allocator profile required")
    for field, name in HELPERS.items():
        bind(hia / name, build[field])
    bind(Path(owned.__file__).resolve(), build["owned_build_helper_sha256"])
    bind(Path(__file__).resolve())
    compiler = lock["bootstrap_sha256"]
    require(build["compiler_sha256"] == compiler, "compiler differs from the locked fixed point")
    generations = build["bootstrap_generations"]
    require([row["case"] for row in generations] == ["B1", "B2", "B3"],
            "exact ordered B1/B2/B3 required")
    for index, row in enumerate(generations):
        require(decode(bind(artifacts / "bootstrap" / (row["case"] + ".receipt.json"))) == row,
                "original compiler receipt differs from the build report")
        require(row["status"] == "returned" and type(row["abi_status"]) is int and row["abi_status"] == 0
                and row["source_unchanged"] is True and row["produced_sha256"] == compiler
                and row["format"] == ("seed-shared" if index == 0 else "flat-x86-64")
                and row["forbidden_compiler_modules_loaded"] == []
                and (index == 0 or row["artifact_sha256"] == compiler),
                "invalid actual compiler generation receipt")
        bind(artifacts / "bootstrap" / (row["case"] + ".image.bin"), compiler, row["produced_bytes"])

    for group in ("modules", "platform_components"):
        names = lock[group]
        require(isinstance(names, list) and len(names) == len(set(names))
                and all(isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_]*", name) for name in names)
                and set(build[group]) == set(names), "incomplete or invalid locked " + group)
        for name in names:
            row = build[group][name]
            require(row["build_status"] == "built_not_yet_behaviorally_verified",
                    "custody must preserve the component behavioral qualification boundary")
            bind(hia / (name + ".hepta"), row["source_sha256"])
            compilation = row["compilation"]
            require(decode(bind(artifacts / (name + ".receipt.json"))) == compilation
                    and compilation["case"] == name and compilation["format"] == "flat-x86-64",
                    "original component receipt differs from the build report")
            require(compilation["status"] == "returned"
                    and type(compilation["abi_status"]) is int and compilation["abi_status"] == 0
                    and compilation["source_unchanged"] is True
                    and compilation["image_sha256"] == compiler
                    and compilation["artifact_sha256"] == compiler
                    and compilation["forbidden_compiler_modules_loaded"] == [],
                    "component was not produced by the actual locked B3")
            bind(artifacts / (name + ".input.bin"), compilation["source_sha256"], compilation["input_bytes"])
            require(compilation["input_sha256"] == compilation["source_sha256"], "compiler input disagreement")
            bind(artifacts / (name + ".o"), compilation["produced_sha256"], compilation["produced_bytes"])
            require(row["object_inventory"]["object_sha256"] == compilation["produced_sha256"],
                    "emitted object inventory disagreement")
            bind(artifacts / (name + ".so"), row["library_sha256"], row["library_bytes"])
            abi = row["codex_link_abi" if group == "modules" else "fd_link_abi"]
            keys = ("object", "archive", "library") if group == "modules" else (
                "policy_object", "adapter_object", "archive", "library")
            for key in keys:
                require(isinstance(abi[key], str) and Path(abi[key]).name == abi[key],
                        "artifact ABI path must be a single filename")
                bind(artifacts / abi[key], abi[key + "_sha256"])
            if group == "platform_components":
                profile, symbol, policy_symbol, _, _ = fd.PROFILES[name]
                require(lock[name + "_profile"] == row["entry_profile"] == profile
                        and abi["symbol"] == symbol and abi["policy_symbol"] == policy_symbol
                        and abi["policy_member"] == "policy.o" and abi["adapter_member"] == "adapter.o"
                        and abi["policy_object"] == name + ".namespaced.o"
                        and abi["adapter_object"] == name + ".adapter.o"
                        and abi["archive"] == "lib" + symbol + ".a" and abi["library"] == "lib" + symbol + ".so",
                        "platform ABI/profile differs")
                helper_fields = {}
                for key, path in FD_INPUTS.items():
                    field = key.replace("fd_", "fd_sync_", 1) if name == "fd_sync" and key in tuple(FD_INPUTS)[4:] else key
                    bind(hia / path.replace("fd_transfer", name), build[field])
                    helper_fields[key] = build[field]
                bind(Path(fd.__file__).resolve(), build["fd_archive_helper_sha256"])
                policy, adapter = bind(artifacts / abi["policy_object"]), bind(artifacts / abi["adapter_object"])
                require(row["object_inventory"]["exports"] == ["f0"]
                        and row["object_inventory"]["undefined_symbols"] == []
                        and row["object_inventory"]["external_relocations"] == []
                        and elf_text(policy) == elf_text(bind(artifacts / (name + ".o")))
                        and sha(elf_text(policy)) == abi["policy_text_sha256"]
                        and sha(fd.adapter_text(adapter, name)) == abi["adapter_text_sha256"],
                        "platform policy/adapter text identity differs")
                require(fd.members(bind(artifacts / abi["archive"])) == {"adapter.o/": adapter, "policy.o/": policy},
                        "FD archive/object bytes differ")
                fields = {"module": name, "target": lock["target"], "mode": build["build_mode"],
                          "revision": lock["revision"], "profile": profile, "source_sha256": row["source_sha256"],
                          "build_report_sha256": sha(build_raw), **helper_fields,
                          **{key: build[key] for key in ("toolchain_lock_sha256", "build_driver_sha256",
                                                       "cargo_helper_sha256", "compiler_sha256")},
                          **{key: abi[key] for key in ("symbol", "policy_symbol", "policy_object", "adapter_object",
                              "archive", "policy_member", "adapter_member", "policy_object_sha256", "policy_text_sha256",
                              "adapter_object_sha256", "adapter_text_sha256", "archive_sha256")}}
                expected = "codex.hia.fd-static-link.v1\n" + "".join(key + "=" + fields[key] + "\n" for key in FD_FIELDS)
                require(bind(artifacts / (name + ".link")) == expected.encode("ascii"),
                        "platform receipt grammar differs")
                continue
            symbol = "codex_hia_" + name
            is_owned = name in owned.MODULES
            require(abi["symbol"] == symbol and abi["defined_symbols"] == [symbol]
                    and abi["undefined_symbols"] == (["calloc", "free"] if is_owned else [])
                    and abi["archive_member"] == "hia.o"
                    and abi["object"] == name + ".namespaced.o"
                    and abi["archive"] == "lib" + symbol + ".a"
                    and abi["library"] == "lib" + symbol + ".so",
                    "module ABI/import closure differs")
            named = bind(artifacts / abi["object"])
            archive_members(bind(artifacts / abi["archive"], size=abi["archive_bytes"]), {"hia.o/": named})
            fields = {"module": name, "target": lock["target"], "mode": build["build_mode"],
                      "revision": lock["revision"], "source_sha256": row["source_sha256"],
                      "build_report_sha256": sha(build_raw),
                      **{key: build[key] for key in ("toolchain_lock_sha256", "build_driver_sha256",
                                                   "cargo_helper_sha256", "compiler_sha256")},
                      **{key: abi[key] for key in ("symbol", "object", "archive", "archive_member",
                                                  "object_sha256", "text_sha256", "archive_sha256")}}
            if is_owned:
                actual = owned.inspect_named_object(named, symbol)
                require(row["allocator_profile"] == owned.PROFILE
                        and actual == row["named_owned_inventory"]
                        and actual["text_sha256"] == abi["text_sha256"], "owned object inventory differs")
                owned.require_same_relocations(row["object_inventory"], actual)
                domain = ({"maximum_live_payload_bytes": 62984, "maximum_seed_allocations": 3,
                           "maximum_step_allocations": 4} if name == owned.MODULE else
                          {"maximum_live_payload_bytes": 36720, "maximum_forecast_allocations": 3})
                domain["scope"] = "source bound; allocator bookkeeping and call time measured separately"
                require(row["allocation_domain"] == domain, "owned allocation domain differs")
                fields.update(allocator_profile=owned.PROFILE,
                              **{key: build[key] for key in owned.PROFILE_FIELDS[1:]})
            else:
                require(row.get("allocator_profile") is None, "allocator profile on an ordinary module")
            field_names = LINK_FIELDS + (owned.PROFILE_FIELDS if is_owned else ())
            expected = ("codex.hia." + ("owned-static-link" if is_owned else "static-link") + ".v1\n"
                        + "".join(key + "=" + fields[key] + "\n" for key in field_names))
            bind(artifacts / (name + (".owned.link" if is_owned else ".link")), sha(expected.encode("ascii")))

    require(inventory(artifacts) == before, "native artifact inventory changed during capture")
    for path, identity in inputs.items():
        raw = read(path)
        require({"bytes": len(raw), "sha256": sha(raw)} == identity,
                "custody input changed before publication: " + path)
    return {"schema": SCHEMA, "status": "captured", "build_mode": build["build_mode"],
            "build_report_sha256": sha(build_raw), "toolchain_lock_sha256": sha(lock_raw),
            "compiler_sha256": compiler, "compiler_generations_verified": ["B1", "B2", "B3"],
            "module_count": len(lock["modules"]), "platform_count": len(lock["platform_components"]),
            "allocator_profile": owned.PROFILE, "inputs": inputs, "native_artifacts": before,
            "source_producer_selected": False, "native_postprocessing_selected": False,
            "native_execution_performed_by_capture": False, "behavioral_qualification": False,
            "whole_native_delivery_qualified": False, "whole_product_qualified": False,
            "whole_ndu_owner_rewritten": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo, artifacts, output = args.repo.resolve(strict=True), args.artifacts.resolve(strict=True), args.output.resolve()
    require(not output.is_relative_to(repo) and not output.is_relative_to(artifacts),
            "custody output must be outside source and artifact directories")
    report = capture(repo / "hia", artifacts)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


if __name__ == "__main__":
    main()
