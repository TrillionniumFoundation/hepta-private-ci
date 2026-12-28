"""Build the versioned SQLite resource from a closed source manifest.

Supply an admitted native-source preparation and its captured report, the
Cargo-locked SQLite crate, and a fresh output directory. Transaction/product
qualification is separate. This entry never supplies the older v6 identity.
"""
import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import time
import tomllib
import traceback
import zipfile

import native_source_preparation as preparation
import native_source_producer as producer
import qualification_custody as custody

HIA = Path(__file__).resolve().parent
SOURCE_SCHEMA = "codex.hia.sqlite-owned-resource-sources.v7"
CONTRACT_SCHEMA = "codex.hia.sqlite-owned-resource-package.v7"
FIELDS = {"schema", "files", "policy", "policy_record", "header", "c_sources",
          "sqlite_extensions", "public_exports"}
HEX = re.compile(r"[0-9a-f]{64}")


def require(value, message):
    if not value:
        raise ValueError(message)


def regular(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "input path is not canonical or contains a symlink: " + str(path))
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            "input is not an independent regular file: " + str(path))
    return custody.identity(path)


def bound_read(path, expected):
    require(regular(path) == expected, "admitted input changed before read")
    raw = path.read_bytes()
    require(len(raw) == expected["bytes"] and hashlib.sha256(raw).hexdigest() == expected["sha256"],
            "read bytes differ from admitted input")
    require(regular(path) == expected, "admitted input changed after read")
    return raw


def retain(path, destination, expected):
    raw = bound_read(path, expected)
    copied = put(destination, raw, expected["mode"])
    require({k: v for k, v in copied.items() if k != "path"} ==
            {k: v for k, v in expected.items() if k != "path"}, "retained input differs from admitted source")
    require(regular(path) == expected and
            (path.stat().st_dev, path.stat().st_ino) != (destination.stat().st_dev, destination.stat().st_ino),
            "source changed or retained input is not independent")
    return copied


def relative(name):
    require(type(name) is str and re.fullmatch(r"[A-Za-z0-9_.\-/]+", name),
            "invalid source member spelling")
    path = Path(name)
    require(not path.is_absolute() and ".." not in path.parts and
            path.as_posix() == name and name not in ("", "."), "invalid source member path")
    return path


def inventory(root, omit=()):
    root = Path(root)
    require(root.is_dir() and root.resolve(strict=True) == root, "source root must be canonical")
    rows = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "source tree contains a symlink")
        if path in omit or path.is_dir():
            continue
        rows[path.relative_to(root).as_posix()] = regular(path)
    return rows


def admit_sources(root, manifest_path):
    manifest_identity = regular(manifest_path)
    value = preparation.decode(bound_read(manifest_path, manifest_identity))
    require(type(value) is dict and set(value) == FIELDS and value["schema"] == SOURCE_SCHEMA,
            "source manifest fields differ")
    require(type(value["files"]) is dict and value["files"], "empty source manifest")
    observed = inventory(root, (manifest_path,))
    require(set(observed) == set(value["files"]), "source file inventory differs")
    for name, expected in value["files"].items():
        relative(name)
        require(type(expected) is dict and set(expected) == {"bytes", "sha256"} and
                type(expected["bytes"]) is int and expected["bytes"] > 0 and
                type(expected["sha256"]) is str and HEX.fullmatch(expected["sha256"]) and
                all(observed[name][key] == expected[key] for key in expected),
                "source bytes differ: " + name)
    for name in ("policy", "policy_record", "header"):
        relative(value[name])
        require(value[name] in observed, "missing required source role: " + name)
    require(value["policy"].endswith(".hepta") and value["policy_record"].endswith(".json")
            and value["header"].endswith(".h"), "source role suffix differs")
    compiled = []
    for key in ("c_sources", "sqlite_extensions"):
        require(type(value[key]) is list, "source compile lists must be explicit")
        for name in value[key]:
            relative(name)
            require(name in observed and name.endswith(".c"), "undeclared C compilation input")
            compiled.append(name)
    require(compiled and len(compiled) == len(set(compiled)) and set(compiled) ==
            {name for name in observed if name.endswith(".c")}, "C translation-unit inventory differs")
    exports = value["public_exports"]
    require(type(exports) is list and all(type(name) is str for name in exports) and
            exports == sorted(set(exports)) and exports and
            all(re.fullmatch(r"hso7_[a-z_]+", name) for name in exports), "invalid public export inventory")
    declared = sorted(set(re.findall(r"\b(hso7_[a-z_]+)\s*\(",
        bound_read(root / value["header"], observed[value["header"]]).decode())))
    require(exports == declared and {"hso7_abi_probe", "hso7_sqlite_version"} <= set(exports),
            "public header differs from declared exports")
    policy = preparation.decode(bound_read(root / value["policy_record"], observed[value["policy_record"]]))
    require(policy["source"] == Path(value["policy"]).name and
            policy["bytes"] == observed[value["policy"]]["bytes"] and
            policy["sha256"] == observed[value["policy"]]["sha256"],
            "policy record differs from exact HIA source")
    require(regular(manifest_path) == manifest_identity, "manifest changed during source admission")
    return value, observed, manifest_identity


def admit_sqlite_lock(lock_path, contract):
    packages = tomllib.loads(bound_read(lock_path, regular(lock_path)).decode())["package"]
    rows = [row for row in packages if row.get("name") == contract["name"]]
    require(len(rows) == 1 and all(rows[0].get(key) == contract[key] for key in
            ("version", "source", "checksum")), "SQLite package differs from frozen Cargo.lock")
    return rows[0]


def put(path, raw, mode=0o600):
    custody.put(path, raw)
    path.chmod(mode)
    with path.open("rb") as stream:
        os.fsync(stream.fileno())
    custody.syncdir(path.parent)
    return regular(path)


def save(path, value):
    return put(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def extract_sqlite(crate, output, contract):
    before = regular(crate)
    require(before["sha256"] == contract["checksum"], "SQLite crate checksum differs")
    prefix = contract["name"] + "-" + contract["version"] + "/"
    expected = contract["member_sha256"]
    wanted = set(expected) | set(contract["retained_optional_members"])
    copied = {}
    with tarfile.open(crate, "r:gz") as archive:
        for item in archive:
            if not item.name.startswith(prefix) or item.name[len(prefix):] not in wanted:
                continue
            name = item.name[len(prefix):]
            relative(name)
            require(item.isfile() and not item.issym() and not item.islnk() and name not in copied,
                    "invalid or duplicate SQLite archive member")
            raw = archive.extractfile(item).read()
            require(len(raw) == item.size and (name not in expected or
                    hashlib.sha256(raw).hexdigest() == expected[name]), "SQLite member bytes differ")
            copied[name] = put(output / name, raw)
    require(set(expected) <= set(copied), "SQLite archive omitted a required member")
    require(regular(crate) == before, "SQLite crate changed during extraction")
    return copied


def sqlite_flags(path, expected):
    text = path.read_text()
    begin = text.index("cfg.file(&source)")
    end = text.index(".warnings(false);", begin)
    actual = re.findall(r'\.flag\("([^"]+)"\)', text[begin:end]) + ["-DHAVE_LOCALTIME_R"]
    require(actual == expected, "SQLite bundled flags differ from original build.rs")
    return actual


def translation_unit(root, sqlite_source, extensions):
    paths = [sqlite_source, *(root / relative(name) for name in extensions)]
    for path in paths:
        regular(path)
        require('"' not in str(path) and "\n" not in str(path) and "\\" not in str(path),
                "translation unit contains an unsafe include spelling")
    return "".join('#include "' + str(path) + '"\n' for path in paths).encode()


def group_exists(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False


class Build:
    def __init__(self, output):
        self.output = output
        self.inputs = {}
        self.report = {
            "schema": "codex.hia.sqlite-owned-resource-build.v7", "status": "running",
            "commands": [], "whole_product_writer_qualified": False,
            "transaction_behavior_qualified": False, "sqlx_production_writer_retired": False,
            "old_v6_identity_supplied": False, "hermetic_host_runtime_claimed": False,
            "ownership": "HIA transaction/ACK/close policy; C SQLite resources; Python/GNU build tools",
        }

    def remember(self, path):
        row = regular(path)
        old = self.inputs.setdefault(str(path), row)
        require(old == row, "input changed during build: " + str(path))
        return row

    def check_inputs(self):
        for path, row in self.inputs.items():
            require(regular(Path(path)) == row, "input changed during build: " + path)

    def command(self, name, argv, timeout=180):
        started = time.monotonic()
        row = {"name": name, "argv": list(map(str, argv)), "cwd": str(self.output),
               "timeout_seconds": timeout, "timed_out": False}
        self.report["commands"].append(row)
        stdout, stderr = (self.output / (name + suffix) for suffix in (".stdout", ".stderr"))
        with stdout.open("xb") as out, stderr.open("xb") as err:
            child = subprocess.Popen(row["argv"], cwd=self.output, stdout=out, stderr=err,
                                     start_new_session=True)
            try:
                row["returncode"] = child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                deadline = time.monotonic() + 3
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    child.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
                if group_exists(child.pid):
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                try:
                    child.wait(timeout=max(0.01, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    pass
                row["returncode"] = child.returncode
                row["owned_group_cleanup_complete"] = not group_exists(child.pid)
            finally:
                out.flush(); err.flush()
                os.fsync(out.fileno()); os.fsync(err.fileno())
                row.update(elapsed_seconds=time.monotonic() - started,
                           stdout=regular(stdout), stderr=regular(stderr))
        self.check_inputs()
        require(not row["timed_out"] and row["returncode"] == 0, "command failed: " + name)
        return row

    def seal(self, name, paths):
        require(len(paths) == len(set(paths)), "duplicate evidence source")
        expected = []
        destination = self.output / name
        with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for path in sorted(paths):
                row = regular(path)
                member = path.relative_to(self.output).as_posix()
                data = path.read_bytes()
                require(hashlib.sha256(data).hexdigest() == row["sha256"], "evidence changed before sealing")
                info = zipfile.ZipInfo(member)
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | row["mode"]) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, data, compresslevel=1)
                expected.append({"member": member, **row})
        with destination.open("rb") as stream:
            os.fsync(stream.fileno())
        custody.syncdir(destination.parent)
        with zipfile.ZipFile(destination) as archive:
            require(len(archive.infolist()) == len(expected) and set(archive.namelist()) ==
                    {row["member"] for row in expected}, "sealed evidence inventory differs")
            for row in expected:
                info = archive.getinfo(row["member"])
                raw = archive.read(info)
                require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
                        and stat.S_IMODE(info.external_attr >> 16) == row["mode"],
                        "sealed evidence bytes or mode differ")
                require(regular(Path(row["path"])) == {k: v for k, v in row.items() if k != "member"},
                        "evidence source changed after sealing")
        return save(self.output / (name + ".seal.json"), {
            "archive": regular(destination), "members": expected, "all_bytes_modes_read_back": True})


def static_package(run, tools, objects, native, manifest, contract, source):
    """Resolve the private SQLite implementation before hiding its symbols."""
    settings = contract["cargo_static"]
    require(settings == {
        "archive": "libhepta_sqlite_owned_v7.a", "member": "sqlite-owned-resource-v7.o",
        "object_link": "gnu-ld-r", "localization": "defined-private-symbols-only",
        "archive_backend": "gnu-ar-crsD", "system_libraries": ["pthread", "dl", "m"],
    }, "unsupported Cargo static package contract")
    for path in objects:
        run.remember(path)
    combined = native / "sqlite-owned-resource-combined.o"
    run.command("combine-cargo-objects", [tools["ld"], "-r", "-z", "noexecstack",
                "-o", combined, *objects])
    defined = run.command("cargo-defined-symbols", [tools["nm"], "--defined-only", "--extern-only",
                          "--format=posix", combined])
    names = [line.split()[0] for line in Path(defined["stdout"]["path"]).read_text().splitlines()]
    require(len(names) == len(set(names)) and all(re.fullmatch(r"[A-Za-z_.$][A-Za-z0-9_.$]*", name)
                for name in names), "duplicate or unsupported static symbol")
    public = set(manifest["public_exports"])
    require(public <= set(names), "static object omitted a public resource symbol")
    private = sorted(set(names) - public)
    require(private and any(name.startswith("sqlite3_") for name in private),
            "private SQLite symbols were not resolved in the combined object")
    listing = native / "cargo-private-symbols.txt"
    put(listing, ("\n".join(private) + "\n").encode())
    localized = native / settings["member"]
    run.command("localize-cargo-private-symbols", [tools["objcopy"],
                "--localize-symbols=" + str(listing), combined, localized])
    exports = run.command("cargo-public-symbols", [tools["nm"], "--defined-only", "--extern-only",
                          "--format=posix", localized])
    actual = sorted(line.split()[0] for line in Path(exports["stdout"]["path"]).read_text().splitlines())
    require(actual == manifest["public_exports"], "static package exports differ")
    unresolved = run.command("cargo-unresolved-symbols", [tools["nm"], "--undefined-only",
                             "--format=posix", localized])
    require(not any(line.split()[0].startswith(("sqlite3_", "hso7_"))
                    for line in Path(unresolved["stdout"]["path"]).read_text().splitlines()),
            "static resource still depends on another SQLite or HIA implementation")
    archive = native / settings["archive"]
    run.command("archive-cargo-resource", [tools["ar"], "crsD", archive, localized])
    members = run.command("cargo-archive-members", [tools["ar"], "t", archive])
    require(Path(members["stdout"]["path"]).read_text().splitlines() == [settings["member"]],
            "static resource archive member inventory differs")
    extracted = run.command("cargo-archive-member-readback", [tools["ar"], "p", archive, settings["member"]])
    require(Path(extracted["stdout"]["path"]).read_bytes() == bound_read(localized, regular(localized)),
            "static archive member bytes differ")
    extra = additional_probes(contract, manifest["public_exports"])
    additional_code = "".join(
        "  for (unsigned i = 0; i < " + str(len(values)) + "; ++i)\n"
        + '    printf("%" PRIu64 "%s", ' + name + "(i), i + 1 == "
        + str(len(values)) + ' ? "\\n" : " ");\n'
        for name, values in extra.items())
    probe = native / "cargo-abi-probe.c"
    put(probe, ("#include <stdio.h>\n#include <stdint.h>\n#include <inttypes.h>\n"
                '#include "' + Path(manifest["header"]).name + '"\n'
                "int main(void) {\n"
                "  for (unsigned i = 0; i < " + str(len(contract["hia"]["abi_probe"])) + "; ++i)\n"
                '    printf("%" PRIu64 "%s", hso7_abi_probe(i), i + 1 == '
                + str(len(contract["hia"]["abi_probe"])) + ' ? "\\n" : " ");\n'
                "  puts(hso7_sqlite_version());\n" + additional_code + "  return 0;\n}\n").encode())
    executable = native / "cargo-abi-probe"
    run.command("compile-cargo-abi-probe", [tools["gcc"], "-std=c11", "-O2", "-g0",
                "-I" + str((source / manifest["header"]).parent), probe, archive,
                "-pthread", "-ldl", "-lm", "-o", executable])
    return {"archive": run.remember(archive), "member": run.remember(localized),
            "private_symbol_count": len(private), "public_exports": actual,
            "system_libraries": settings["system_libraries"],
            "runtime_probe": run.remember(executable), "transaction_behavior_qualified": False}


def additional_probes(contract, exports=None):
    probes = contract["hia"].get("additional_abi_probes", {})
    require(type(probes) is dict and all(
        type(name) is str and re.fullmatch(r"hso7_[a-z_]+_abi_probe", name)
        and type(values) is list and values and all(type(value) is int
            and 0 <= value <= (1 << 64) - 1 for value in values)
        and values[-1] == (1 << 64) - 1
        for name, values in probes.items()), "invalid additional ABI probes")
    require(exports is None or set(probes) <= set(exports), "ABI probe export is undeclared")
    return dict(sorted(probes.items()))


def expected_abi(contract):
    result = {"values": contract["hia"]["abi_probe"],
              "sqlite_version": contract["sqlite"]["runtime_version"]}
    extra = additional_probes(contract)
    if extra:
        result["additional"] = extra
    return result


def build(args):
    require(sys.platform == "linux" and platform.machine() == "x86_64" and
            ctypes.sizeof(ctypes.c_void_p) == 8 and ctypes.sizeof(ctypes.c_long) == 8 and
            sys.byteorder == "little", "v7 producer requires the qualified GNU LP64 x86_64 platform")
    output = args.output.absolute()
    require(output.resolve() == output and not output.exists() and not output.is_relative_to(HIA.parent),
            "build output must be fresh, canonical and outside the repository")
    for value in (args.source_root, args.hepta_root, args.preparation):
        require(value.resolve(strict=True) == value and not output.is_relative_to(value),
                "output overlaps an input tree or input tree is not canonical")
    output.mkdir(mode=0o700, parents=False)
    run = Build(output)
    try:
        contract_path = HIA / "sqlite_owned_resource_v7.package_contract.json"
        contract_identity = run.remember(contract_path)
        contract = preparation.decode(bound_read(contract_path, contract_identity))
        require(contract["schema"] == CONTRACT_SCHEMA and contract["target"] ==
                "x86_64-unknown-linux-gnu", "package contract target differs")
        hepta, lock, pin = preparation.pinned(args.hepta_root)
        require(pin["revision"] == contract["compiler_revision"], "package compiler pin differs")
        run.report.update(compiler_pin=pin, package_contract=regular(contract_path))
        for root in (hepta / "hepta", hepta / "tools", HIA):
            paths = root.rglob("*.py") if root != HIA else root.glob("*.py")
            for path in sorted(paths):
                row = run.remember(path)
                prefix = output / "build-drivers" if root == HIA else output / "compiler-sources" / root.name
                copy = prefix / path.relative_to(root)
                retain(path, copy, row); run.remember(copy)
        for path in (HIA / "toolchain.json", HIA / "native_producer_budget.S",
                     HIA / "cargo_sqlite_owned_resource_v7.rs", args.cargo_lock,
                     args.source_manifest, args.sqlite_crate, args.preparation_report):
            run.remember(path)
        for name in ("toolchain.json", "native_producer_budget.S", "cargo_sqlite_owned_resource_v7.rs"):
            retain(HIA / name, output / "build-drivers" / name, run.inputs[str(HIA / name)])
        retained_lock = output / "Cargo.lock"
        retain(args.cargo_lock, retained_lock, run.inputs[str(args.cargo_lock)])
        run.remember(retained_lock)
        admit_sqlite_lock(retained_lock, contract["sqlite"])
        manifest, sources, manifest_identity = admit_sources(args.source_root, args.source_manifest)
        require(manifest_identity == run.inputs[str(args.source_manifest)],
                "source manifest changed since build input admission")
        source = output / "source"
        for name, row in sources.items():
            original = Path(row["path"])
            require(run.remember(original) == row, "admitted source changed before capture")
            retain(original, source / name, row); run.remember(source / name)
        retain(args.source_manifest, output / "source-manifest.json", run.inputs[str(args.source_manifest)])
        retain(contract_path, output / "package-contract.json", contract_identity)
        expected = preparation.decode(bound_read(args.preparation_report, run.inputs[str(args.preparation_report)]))
        before_replay = preparation.replay(args.preparation, hepta, expected)
        retained = output / "retained-producer"
        for name in sorted(expected["evidence"]):
            path = args.preparation / relative(name)
            row = run.remember(path)
            require({key: row[key] for key in ("bytes", "sha256")} == expected["evidence"][name],
                    "admitted preparation bytes changed before capture")
            retain(path, retained / name, row); run.remember(retained / name)
        retain(args.preparation_report, output / "preparation-original-report.json",
               run.inputs[str(args.preparation_report)])
        require(preparation.replay(retained, hepta, expected) == before_replay,
                "independent preparation replay differs")
        admitted = preparation.admit(retained, hepta, relocated=True)
        for path, digest in admitted["inputs"].items():
            require(run.remember(Path(path))["sha256"] == digest, "admitted preparation input changed")
        original = preparation.decode(bound_read(retained / "selection.json", run.inputs[str(retained / "selection.json")]))
        locator = {"schema": original["schema"], **{role: {
            "path": str(retained / preparation.ROLES[role]), "sha256": original[role]["sha256"]}
            for role in ("producer", "manifest", "cold_report")}}
        selection = output / "v7-build-selection.json"
        put(selection, preparation.canonical(locator)); run.remember(selection)
        run.report["preparation_before"] = save(output / "producer-replay-before.json", before_replay)
        sqlite = output / "sqlite"
        crate_copy = output / "sqlite-source.crate"
        retain(args.sqlite_crate, crate_copy, run.inputs[str(args.sqlite_crate)]); run.remember(crate_copy)
        for row in extract_sqlite(crate_copy, sqlite, contract["sqlite"]).values():
            run.remember(Path(row["path"]))
        flags = sqlite_flags(sqlite / "build.rs", contract["sqlite"]["compile_flags"])
        tools = {}
        for name in ("gcc", "as", "objcopy", "ld", "readelf", "nm", "ar"):
            located = shutil.which(name, path=os.environ["PATH"])
            require(located is not None, "missing GNU host tool: " + name)
            path = Path(located).resolve(strict=True)
            run.remember(path); tools[name] = path
            run.command(name + "-version", [path, "--version"], timeout=10)
        machine = run.command("compiler-target", [tools["gcc"], "-dumpmachine"], timeout=10)
        require(Path(machine["stdout"]["path"]).read_text().strip() in
                ("x86_64-linux-gnu", "x86_64-pc-linux-gnu", "x86_64-unknown-linux-gnu"),
                "host C compiler target differs")
        run.report["host_tools"] = {name: regular(path) for name, path in tools.items()}
        assembly = preparation.official(hepta, "hepta.hia_agent_assembly")
        inspection = preparation.official(hepta, "tools.qualify_hia_selfhost")
        spec = importlib.util.spec_from_file_location("v7_existing_build_helpers", HIA / "build.py")
        helpers = importlib.util.module_from_spec(spec); spec.loader.exec_module(helpers)
        policy = bound_read(source / manifest["policy"], run.inputs[str(source / manifest["policy"])])
        core = assembly.assemble_program(policy).as_dict()
        profile = helpers.entry_profile(lock, "sqlite_owned_settlement_v7", core)
        require(profile == contract["hia"]["entry_profile"], "HIA entry profile differs")
        native = output / "native"; native.mkdir(mode=0o700)
        object_source = helpers.selfhost_object_source(policy, core)
        stage, receipt, captured = producer.compile_components(selection, retained / "compiler.image.bin",
            {"sqlite_owned_settlement_v7": object_source}, native)
        obj, compilation = stage(native, "sqlite_owned_settlement_v7", retained / "compiler.image.bin",
                                 object_source, output_extension=".o")
        for path, raw in captured.items():
            require(run.remember(Path(path))["sha256"] == hashlib.sha256(raw).hexdigest(),
                    "native producer input changed")
        run.report["hia"] = {"entry_profile": profile, "native_compilation": compilation,
            "producer_receipt_sha256": receipt, "object": regular(obj),
            "object_inventory": inspection.inspect_selfhost_object(obj.read_bytes())}
        renamed = native / "settlement-entry.o"
        run.command("rename-hia-entry", [tools["objcopy"], "--redefine-sym",
                    "f0=hso7_hia_settlement", obj, renamed])
        includes = ["-I" + str((source / manifest["header"]).parent), "-I" + str(sqlite / "sqlite3")]
        objects = [renamed]
        for index, name in enumerate(manifest["c_sources"]):
            destination = native / (str(index) + "-" + Path(name).stem + ".o")
            run.command("compile-adapter-" + str(index), [tools["gcc"], *contract["c_flags"],
                        *includes, "-c", source / name, "-o", destination])
            objects.append(destination)
        unit = sqlite / "sqlite-resource-unit.c"
        put(unit, translation_unit(source, sqlite / "sqlite3/sqlite3.c", manifest["sqlite_extensions"]))
        run.remember(unit)
        sqlite_object = native / "sqlite3.o"
        run.command("compile-exact-sqlite", [tools["gcc"], "-std=gnu11", "-O2", "-g0", "-fPIC", "-w",
                    *flags, *includes, "-c", unit, "-o", sqlite_object], timeout=240)
        objects.append(sqlite_object)
        exports = "HSO7_7 {\n  global:\n" + "".join("    " + name + ";\n" for name in manifest["public_exports"])
        put(native / "exports.map", (exports + "  local: *;\n};\n").encode())
        library = native / "libhepta_sqlite_owned_v7.so"
        run.command("link-independent-v7", [tools["gcc"], *contract["link_flags"],
                    "-Wl,--version-script=" + str(native / "exports.map"),
                    "-Wl,-soname,libhepta_sqlite_owned_v7.so", *objects,
                    "-pthread", "-ldl", "-lm", "-o", library])
        exported = run.command("elf-exports", [tools["nm"], "-D", "--defined-only", "--format=posix", library])
        actual_exports = [line.split()[0].split("@")[0] for line in
                          Path(exported["stdout"]["path"]).read_text().splitlines()
                          if len(line.split()) > 1 and line.split()[1] != "A"]
        require(sorted(actual_exports) == manifest["public_exports"], "linked public exports differ")
        run.command("elf-dynamic", [tools["readelf"], "-d", library])
        run.report.update(library=regular(library), public_exports=actual_exports,
                          sqlite={"archive": regular(args.sqlite_crate), "flags": flags},
                          source_manifest=regular(args.source_manifest))
        run.report["cargo_static"] = static_package(run, tools, objects, native, manifest, contract, source)
        run.report["inputs_before_probe"] = save(output / "inputs-before-probe.json", run.inputs)
        evidence = [path for path in output.rglob("*") if path.is_file()]
        run.check_inputs()
        run.report["pretest_seal"] = run.seal("v7-pretest.zip", evidence)
        static = run.report["cargo_static"]
        run.check_inputs()
        observed = run.command("execute-cargo-abi-probe", [Path(static["runtime_probe"]["path"])], timeout=10)
        lines = Path(observed["stdout"]["path"]).read_text().splitlines()
        extra = additional_probes(contract, manifest["public_exports"])
        require(len(lines) == 2 + len(extra), "static resource ABI line count differs")
        static["actual_abi"] = {"values": [int(value) for value in lines[0].split()], "sqlite_version": lines[1]}
        if extra:
            static["actual_abi"]["additional"] = {
                name: [int(value) for value in line.split()]
                for name, line in zip(extra, lines[2:], strict=True)}
        require(static["actual_abi"] == expected_abi(contract), "actual static resource ABI differs")
        actual = ctypes.CDLL(str(library))
        actual.hso7_abi_probe.argtypes = [ctypes.c_uint]
        actual.hso7_abi_probe.restype = ctypes.c_uint64
        actual.hso7_sqlite_version.argtypes = []
        actual.hso7_sqlite_version.restype = ctypes.c_char_p
        abi = [actual.hso7_abi_probe(index) for index in range(len(contract["hia"]["abi_probe"]))]
        require(abi == contract["hia"]["abi_probe"], "actual resource ABI differs")
        version = actual.hso7_sqlite_version().decode("ascii")
        require(version == contract["sqlite"]["runtime_version"], "actual SQLite version differs")
        actual_abi = {"values": abi, "sqlite_version": version}
        if extra:
            actual_abi["additional"] = {}
            for name, wanted in extra.items():
                probe_function = getattr(actual, name)
                probe_function.argtypes = [ctypes.c_uint]
                probe_function.restype = ctypes.c_uint64
                actual_abi["additional"][name] = [probe_function(index) for index in range(len(wanted))]
        require(actual_abi == expected_abi(contract), "actual additional resource ABI differs")
        require(regular(library) == run.report["library"], "runtime opened a different library")
        require(preparation.replay(args.preparation, hepta, expected) == before_replay and
                preparation.replay(retained, hepta, expected) == before_replay and
                preparation.pinned(hepta)[2] == pin, "preparation or compiler changed after build")
        require(admit_sources(args.source_root, args.source_manifest) == (manifest, sources, manifest_identity),
                "source manifest roles or inventory changed after build")
        run.check_inputs()
        run.report["inputs_after"] = save(output / "inputs-after.json", run.inputs)
        run.report.update(status="built", actual_abi=actual_abi,
                          all_inputs_unchanged=True, input_count=len(run.inputs))
        save(output / "completed-build-observation.json", run.report)
        final_evidence = [path for path in output.rglob("*") if path.is_file() and path.suffix != ".zip"]
        run.report["completion_seal"] = run.seal("v7-completion.zip", final_evidence)
    except BaseException as error:
        run.report.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        saved = save(output / "build.json", run.report)
        print(json.dumps({"status": run.report["status"], "build": saved,
                          "production_writer_qualified": False}), flush=True)
    return run.report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source-root", "source-manifest", "hepta-root", "preparation", "preparation-report",
                 "sqlite-crate", "cargo-lock", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    # Inherited compiler/library flags cannot silently change this package.
    for name in ("PYTHONPATH", "LD_PRELOAD", "LD_LIBRARY_PATH", "CFLAGS", "CPPFLAGS", "LDFLAGS",
                 "CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH", "COMPILER_PATH",
                 "GCC_EXEC_PREFIX", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CODEX_HIA_NATIVE_LIB_DIR"):
        require(not os.environ.get(name), "unexpected build environment override: " + name)
    os.environ.update(PATH="/usr/bin:/bin", PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0",
                      GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    sys.dont_write_bytecode = True
    build(args)


if __name__ == "__main__":
    main()
