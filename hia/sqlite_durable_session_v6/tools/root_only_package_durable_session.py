"""ROOT_ONLY: new PIC v5/v4 image for durable Rust session qualification.

This file is prepared source. It has not been run by its author. It performs
only the three declared compiler/link commands, each under the unchanged owned
60 s execution + 2 s TERM + 3 s KILL template. No Rust/SQLite/HIA test is run.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import struct
import sys
import traceback

BASE = Path(__file__).resolve().parents[1]
SUPPORT = BASE / "support"
EXPECTED_SUPPORT = {
    "sqlite_resource_state_evidence.py": "34d4543e1fd21af11b9119ad9ecfb7643da60e0c5900516e461af7c7c67e2c31",
    "owned_child_commands.py": "29832d3598f7654e5dde81fb7c9dafe6a133d3e706af52fe832b7ef68bea88bb",
    "loader_environment.py": "e190708b796adcc4549e2b9f7c3e2ef98ed69d149045554d62321aec695a141b",
}
NATIVE_SOURCE_INDEX_SHA256 = "f90e57cbbcb249f64d22e98d91fd121e1469343f0db81817be132f02d8f2abd7"
SQLITE_SYMBOL_INDEX_SHA256 = "74af04ec81c5bfce45429895544476ad02bfe8c330c06ba46dd221a9f9206a01"
PINNED = {
    "sqlite": (1675432, "be040e540bd8ce74ec3d976834e98a2d7d0eed4b703b0cf3c0db964e92a35239"),
    "policy": (63176, "b1bd8223c97059789e7cc7ac0920f5d22ede6eced07cb8d2108142b827121c67"),
    "header": (695729, "d6c84557261893439b341d2e6c35187ae3ea24fbfd843ad94616f72d89242b8c"),
    "cc": (1305304, "b5f1b773a7c733738352000c92a077dc5852a1a2fc6d836b1e411be1e9ec5f88"),
}


def identity(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("input requires its canonical absolute path")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("input must be a singly linked regular file")
    data = path.read_bytes()
    after = path.lstat()
    observed = lambda value: (value.st_dev, value.st_ino, value.st_size,
                              value.st_mode, value.st_mtime_ns, value.st_ctime_ns)
    if observed(before) != observed(after):
        raise ValueError("input changed during hashing")
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "stat": list(observed(after))}


def inspect_elf(path):
    """Only ELF data parsing; never dlopen the image in the packaging process."""
    body = path.read_bytes()
    if body[:6] != b"\x7fELF\x02\x01":
        raise ValueError("ELF64 little-endian image required")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", body)
    if header[1:3] != (3, 62):
        raise ValueError("x86-64 shared image required")
    sections = [struct.unpack_from("<IIQQQQIIQQ", body, header[6] + index * header[11])
                for index in range(header[12])]
    needed, exports, imports = [], [], []
    for section in sections:
        if section[1] not in (6, 11):
            continue
        strings = sections[section[6]]
        text = body[strings[4]:strings[4] + strings[5]]
        def name(offset):
            end = text.find(b"\0", offset)
            if end < 0:
                raise ValueError("unterminated ELF name")
            return text[offset:end].decode("ascii")
        if section[1] == 6:
            for offset in range(section[4], section[4] + section[5], 16):
                tag, value = struct.unpack_from("<qQ", body, offset)
                if tag == 1:
                    needed.append(name(value))
        else:
            if section[9] != 24:
                raise ValueError("unexpected ELF symbol width")
            for offset in range(section[4], section[4] + section[5], 24):
                string, info, _other, defined, _value, _size = struct.unpack_from("<IBBHQQ", body, offset)
                if string and info >> 4 in (1, 2):
                    (exports if defined else imports).append(name(string))
    return {"needed": needed, "exports": sorted(exports), "imports": sorted(imports)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", type=Path, required=True)
    parser.add_argument("--sqlite-library", type=Path, required=True)
    parser.add_argument("--sqlite-header", type=Path, required=True)
    parser.add_argument("--direct-policy-library", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if (platform.system(), platform.machine(), struct.calcsize("P"), sys.byteorder) != ("Linux", "x86_64", 8, "little"):
        raise ValueError("explicit GNU x86_64 LP64 little-endian lane required")
    for name, expected in EXPECTED_SUPPORT.items():
        if hashlib.sha256((SUPPORT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("frozen owned-command/capture helper changed: " + name)
    sys.path.insert(0, str(SUPPORT))
    from sqlite_resource_state_evidence import EvidenceCapture
    from owned_child_commands import OwnedChildCommands
    from loader_environment import prepare_loader_environment
    output = args.output
    if not output.is_absolute() or output.parent.resolve(strict=True) != output.parent or output.exists():
        raise ValueError("fresh explicit output below an existing canonical parent required")
    output.mkdir(mode=0o700)
    capture = EvidenceCapture(output)
    final = {"schema": "hepta.sqlite-durable-session-package-attempt.v6", "status": "FAILED",
             "rust_executed": False, "sqlite_executed": False, "hia_executed": False,
             "prior_c34_qualification_transferred": False, "new_rust_consumer_pass": False}
    before = {}
    try:
        for name, expected in [("native-source-identities.json", NATIVE_SOURCE_INDEX_SHA256),
                               ("sqlite-symbol-inventory.json", SQLITE_SYMBOL_INDEX_SHA256)]:
            if hashlib.sha256((BASE / name).read_bytes()).hexdigest() != expected:
                raise ValueError("frozen source/symbol inventory differs: " + name)
        sources = json.loads((BASE / "native-source-identities.json").read_bytes())
        expected_paths = sorted(row["path"] for row in sources)
        if sorted(path.name for path in (BASE / "candidate/native").iterdir()) != expected_paths:
            raise ValueError("native source inventory differs")
        for row in sources:
            original = BASE / "candidate/native" / row["path"]
            actual = identity(original)
            if (actual["bytes"], actual["sha256"]) != (row["bytes"], row["sha256"]):
                raise ValueError("frozen native source changed")
            before[str(original)] = actual
            capture.copy_file(original, "source/" + row["path"])
            copied = output / "source" / row["path"]
            before[str(copied)] = identity(copied)
        originals = {"cc": args.cc, "sqlite": args.sqlite_library,
                     "header": args.sqlite_header, "policy": args.direct_policy_library}
        for name, path in originals.items():
            actual = identity(path)
            if (actual["bytes"], actual["sha256"]) != PINNED[name]:
                raise ValueError("explicit original input differs: " + name)
            before[str(path)] = actual
        capture.copy_file(args.sqlite_library, "artifacts/libsqlite3-locked-0.39.1-bridge.so")
        capture.copy_file(args.direct_policy_library, "artifacts/direct-resource-policy.so")
        capture.copy_file(args.sqlite_header, "include/sqlite3.h")
        sqlite = output / "artifacts/libsqlite3-locked-0.39.1-bridge.so"
        policy = output / "artifacts/direct-resource-policy.so"
        before[str(sqlite)] = identity(sqlite)
        before[str(policy)] = identity(policy)
        copied_header = output / "include/sqlite3.h"
        before[str(copied_header)] = identity(copied_header)
        for name in EXPECTED_SUPPORT:
            before[str(SUPPORT / name)] = identity(SUPPORT / name)
            capture.copy_file(SUPPORT / name, "control-sources/" + name)
        before[str(Path(__file__).resolve())] = identity(Path(__file__).resolve())
        capture.copy_file(Path(__file__).resolve(), "control-sources/root_only_package_durable_session.py")
        capture.copy_file(BASE / "native-source-identities.json", "control-sources/native-source-identities.json")
        capture.copy_file(BASE / "sqlite-symbol-inventory.json", "control-sources/sqlite-symbol-inventory.json")
        capture.write_json("input-identities.before.json", before)
        inherited = dict(os.environ)
        environment, loader = prepare_loader_environment(inherited, policy.parent, sqlite.parent)
        capture.write_json("loader-environment.json", loader)
        capture.write_json("compiler-environment-observation.json", {
            "inherited": {name: {"present": name in inherited, "value": inherited.get(name)}
                          for name in ("CC", "CFLAGS", "CPPFLAGS", "LDFLAGS", "GCC_EXEC_PREFIX", "COMPILER_PATH", "LIBRARY_PATH", "CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "LD_RUN_PATH")},
            "environment_entries_removed": [], "only_loader_prefix_configured": True,
            "driver_argv_explicit": True,
        })
        build = output / "build"
        build.mkdir(mode=0o700)
        bridge_object, probe_object = build / "bridge.pic.o", build / "probe.pic.o"
        image = output / "artifacts/libhepta_sqlite_durable_session.so"
        common = [str(args.cc), "-std=c11", "-Wall", "-Wextra", "-Werror", "-pthread", "-fPIC",
                  "-DHIA_SQLITE_BRIDGE_DIRECT_POLICY", "-I" + str(output / "source"), "-I" + str(output / "include")]
        argv = [
            common + ["-c", str(output / "source/hia_sqlite_bridge.c"), "-o", str(bridge_object)],
            common + ["-c", str(output / "source/hsb_rust_consumer_probe.c"), "-o", str(probe_object)],
            [str(args.cc), "-shared", "-pthread", "-Wl,-z,defs", "-Wl,-z,now",
             "-Wl,-rpath," + str(sqlite.parent), str(bridge_object), str(probe_object),
             str(policy), str(sqlite), "-o", str(image)],
        ]
        capture.write_json("declared-commands.json", argv)
        with OwnedChildCommands(capture, cwd=build, environment=environment, timeout_seconds=60) as commands:
            for label, command in zip(("compile-pic-bridge", "compile-link-probe", "link-new-consumer-image"), argv):
                commands.run(label, command)
        elf = inspect_elf(image)
        required_imports = json.loads((BASE / "sqlite-symbol-inventory.json").read_bytes())["sqlite_imports"]
        if sorted(name for name in elf["imports"] if name.startswith("sqlite3_")) != required_imports:
            raise ValueError("new image SQLite import closure differs")
        if any(name.startswith("sqlite3_") for name in elf["exports"]):
            raise ValueError("bridge image must not define a second SQLite implementation")
        required_exports = ["hsb_create_reconcile", "hsb_call_captured", "hsb_prepare_reconcile_captured",
                            "hsb_step_reconcile_captured", "hsb_error_frame_read", "hsb_error_frame_release",
                            "hsb_create_reconcile_durable_existing", "hsb_open_reconcile_durable_existing",
                            "hsb_step_reconcile_observed_captured",
                            "hsb_row_read_text_bytes", "hsb_rust_consumer_abi", "hsb_rust_consumer_import"]
        if not set(required_exports) <= set(elf["exports"]) or "sqlite_resource_state" not in elf["imports"]:
            raise ValueError("new image lacks its original consumer ABI/policy import")
        if elf["needed"].count(sqlite.name) != 1 or elf["needed"].count(str(policy)) != 1:
            raise ValueError("exact original SQLite/policy dependencies not recorded")
        capture.write_json("elf-image-review.json", elf)
        after = {path: identity(Path(path)) for path in before}
        if after != before:
            raise ValueError("source/tool/provider/policy changed during packaging")
        capture.write_json("input-identities.after.json", after)
        def artifact(path):
            value = identity(path)
            return {key: value[key] for key in ("path", "bytes", "sha256")}
        for produced in (bridge_object, probe_object, image):
            value = identity(produced)
            capture.records.append({"path": produced.relative_to(output).as_posix(),
                                    "bytes": value["bytes"], "sha256": value["sha256"],
                                    "origin": "same declared owned compiler/link command",
                                    "mode": format(stat.S_IMODE(produced.stat().st_mode), "04o")})
        admitted = {"schema": "hepta.sqlite-durable-session-artifacts.v6",
                    "frozen_c_sha256": "4bf85cf9ce4a769b6d0332db18353a05f60d86509e5fe95da3dd74324932437b",
                    "bridge": artifact(image), "sqlite": artifact(sqlite), "policy": artifact(policy),
                    "actual_loader_namespace_and_symbol_ownership": "REQUIRED_IN_RUST_CONSUMER_NOT_YET_OBSERVED",
                    "uses_new_pic_bridge_and_probe": True,
                    "original_34_stage_object_not_claimed_reused": True}
        capture.write_json("rust-artifact-inputs.json", admitted)
        final.update(status="PACKAGED_NOT_RUST_QUALIFIED", artifacts=admitted,
                     object_identities=[artifact(bridge_object), artifact(probe_object)])
    except BaseException as error:
        final["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        raise
    finally:
        capture.write_json("package-result.json", final)
        capture.manifest("capture-manifest.json", status=final["status"])


if __name__ == "__main__":
    main()
