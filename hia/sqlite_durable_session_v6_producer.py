"""Rebuild the original v6 dependencies and run the unchanged native controls.

The two old dependency digests remain admission requirements. This GNU-only
producer fails if the original GCC or linker is unavailable; it never supplies
a v7 image as a v6 input. Rust consumer qualification remains separate.
"""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlite_owned_resource_v7_producer as P

HIA = Path(__file__).resolve().parent
ROOT = HIA.parent
CAPSULE = HIA / "sqlite_durable_session_v6"
SCHEMA = "codex.hia.sqlite-durable-session-build.v6"
SOURCE_SCHEMA = "codex.hia.sqlite-durable-session-sources.v6"
CONTRACT_SCHEMA = "codex.hia.sqlite-durable-session-package.v6"
HELPERS = (
    "sqlite_durable_session_v6_producer.py",
    "sqlite_durable_session_v6_package.py",
    "cargo_sqlite_durable_session_v6.rs",
    "sqlite_owned_resource_v7_producer.py",
    "sqlite_owned_resource_v7_package.py",
    "native_source_preparation.py",
    "native_source_producer.py",
    "native_source_batches.py",
    "native_producer_budget.py",
    "native_producer_budget.S",
    "qualification_custody.py",
    "toolchain.json",
)


def decode(path, run):
    return P.preparation.decode(P.bound_read(path, run.remember(path)))


def sources(root=CAPSULE):
    identity = P.regular(root / "source-manifest.json")
    document = P.preparation.decode(P.bound_read(root / "source-manifest.json", identity))
    P.require(set(document) == {"schema", "files"} and document["schema"] == SOURCE_SCHEMA,
              "v6 source manifest fields differ")
    rows = document["files"]
    P.require(type(rows) is list and rows, "empty v6 source inventory")
    expected = {}
    for row in rows:
        P.require(type(row) is dict and set(row) == {"path", "bytes", "sha256", "mode"},
                  "invalid v6 source identity")
        name = P.relative(row["path"]).as_posix()
        P.require(name not in expected and name != "source-manifest.json", "duplicate v6 source")
        current = P.regular(root / name)
        P.require(all(current[key] == row[key] for key in ("bytes", "sha256", "mode")),
                  "frozen v6 source differs: " + name)
        P.bound_read(root / name, current)
        expected[name] = current
    P.require(set(P.inventory(root, omit=(root / "source-manifest.json",))) == set(expected),
              "v6 source inventory has missing or additional files")
    P.require(P.regular(root / "source-manifest.json") == identity, "v6 source manifest changed")
    return document, expected, identity


@contextlib.contextmanager
def environment(values):
    prior = {name: os.environ.get(name) for name in values}
    try:
        os.environ.update(values)
        yield
    finally:
        for name, value in prior.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def original_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def original_commands(directory, count):
    value = P.preparation.decode(P.bound_read(directory / "control/owned-child-summary.json",
                                               P.regular(directory / "control/owned-child-summary.json")))
    rows = value["commands"]
    P.require(len(rows) == count and value["observed_signals"] == []
              and value["per_command_budget_seconds"] == 60
              and value["cleanup_wait_seconds"] == [2, 3] and value["exception"] is None,
              "original owned command count or budget differs")
    for row in rows:
        P.require(row["status"] == "returned" and row["returncode"] == 0
                  and row["timed_out"] is False and row["cancelled"] is False
                  and row["timeout_seconds"] == 60 and row["observed_signals"] == []
                  and row["launch_exception"] is None and row["wait_exception"] is None
                  and row["stream_capture_exception"] is None
                  and row["cleanup"]["errors_present"] is False
                  and row["cleanup"]["direct_child_returncode_observed"] is True
                  and row["cleanup"]["direct_child_returncode"] == 0,
                  "an original compiler or fixture command did not succeed")
        for stream in ("stdout", "stderr"):
            expected = row[stream]
            path = directory / P.relative(expected["path"])
            current = P.regular(path)
            P.require(all(current[key] == expected[key] for key in ("bytes", "sha256")),
                      "original command log differs")
    return rows


def inspect_bridge(path, capsule, contract):
    inspector = original_module(capsule / "tools/root_only_package_durable_session.py",
                                "v6_frozen_pic_inspector")
    observed = inspector.inspect_elf(path)
    P.require(sorted(name for name in observed["exports"] if name.startswith("hsb_")) ==
              sorted(contract["public_exports"]), "v6 complete public export set differs")
    P.require(not any(name.startswith("sqlite3_") for name in observed["exports"]),
              "v6 bridge must not export a replacement SQLite implementation")
    P.require(sorted(name for name in observed["imports"] if name.startswith("sqlite3_")) ==
              contract["sqlite_imports"], "v6 original twenty-four SQLite imports differ")
    P.require("sqlite_resource_state" in observed["imports"], "v6 original policy import is missing")
    return observed


def original_layout_names(rows, contract):
    references = contract["original_rust_references"]
    P.require(type(references) is list and len(references) == 5,
              "original Rust reference inventory differs")
    mapping = {}
    for row in references:
        P.require(set(row) == {"stored", "materialized", "bytes", "sha256"},
                  "original Rust reference fields differ")
        stored = P.relative(row["stored"]).as_posix()
        materialized = P.relative(row["materialized"]).as_posix()
        P.require(stored == materialized + ".original" and materialized.endswith(".rs")
                  and stored not in mapping and stored in rows
                  and all(rows[stored][key] == row[key] for key in ("bytes", "sha256")),
                  "original Rust reference bytes or role differ")
        mapping[stored] = materialized
    names = {name: mapping.get(name, name) for name in rows}
    P.require(len(set(names.values())) == len(names), "original source layout has a collision")
    return names


def declared_commands(output, gcc, ld, python, contract):
    source = output / "original-layout"
    sqlite = output / "sqlite"
    library = output / "libsqlite3-locked-0.39.1-bridge.so"
    evidence = output / "policy-native"
    policy = evidence / "output/after-build/sqlite-resource-state.so"
    return {
        "tool-gcc": (10, [gcc, "--version"]),
        "tool-ld": (10, [ld, "--version"]),
        "rebuild-fixed-sqlite": (60,
            [gcc, "-v", "-O2", "-fPIC", "-w", *contract["sqlite"]["compile_flags"],
             "-I", sqlite / "sqlite3", "-shared", sqlite / "sqlite3/sqlite3.c",
             "-Wl,-z,defs,-z,noexecstack,-z,relro,-z,now,--build-id=none,-soname,libsqlite3-locked-0.39.1-bridge.so",
             "-pthread", "-ldl", "-lm", "-o", library]),
        "original-policy-native-tests": (600,
            [python, "-B", "-m", "unittest", "discover", "-s", source / "policy/tests",
             "-p", "test_hia_sqlite_resource_state_native.py", "-v"]),
        "original-c34": (2400,
            [python, "-I", "-B", source / "tools/root_only_qualify_durable_open.py",
             "--direct-policy-library", policy,
             "--direct-policy-receipt", evidence / "resource-state-native-build.json",
             "--sqlite-library", library, "--sqlite-header", sqlite / "sqlite3/sqlite3.h",
             "--cc", gcc, "--output", output / "original-c34"]),
        "original-pic3": (240,
            [python, "-I", "-B", source / "tools/root_only_package_durable_session.py",
             "--cc", gcc, "--sqlite-library", library,
             "--sqlite-header", sqlite / "sqlite3/sqlite3.h",
             "--direct-policy-library", policy, "--output", output / "pic"]),
    }


def build(args):
    P.require(sys.platform == "linux" and platform.machine() == "x86_64"
              and sys.byteorder == "little", "v6 producer requires GNU x86-64")
    output = args.output
    P.require(output.is_absolute() and output.resolve() == output and not output.exists()
              and not output.is_relative_to(ROOT), "v6 output must be fresh and outside the repository")
    for path in (args.hepta_root, args.sqlite_crate, args.gcc, args.ld):
        P.require(path.is_absolute() and path.resolve(strict=True) == path,
                  "v6 build inputs must have canonical absolute paths")
    output.mkdir(mode=0o700)
    run = P.Build(output)
    run.report = {"schema": SCHEMA, "status": "running", "commands": [],
                  "rust_consumer_qualified": False, "production_writer_migrated": False,
                  "v7_used_as_v6": False, "hermetic_host_runtime_claimed": False}
    try:
        contract_path = HIA / "sqlite_durable_session_v6.package_contract.json"
        contract = decode(contract_path, run)
        P.require(contract["schema"] == CONTRACT_SCHEMA
                  and contract["target"] == "x86_64-unknown-linux-gnu",
                  "v6 package contract target differs")
        manifest, rows, manifest_identity = sources()
        P.require(run.remember(CAPSULE / "source-manifest.json") == manifest_identity,
                  "v6 source manifest changed before capture")
        source = output / "source"
        for name, row in rows.items():
            P.require(run.remember(CAPSULE / name) == row, "v6 source changed before capture")
            P.retain(CAPSULE / name, source / name, row)
            run.remember(source / name)
        P.retain(CAPSULE / "source-manifest.json", source / "source-manifest.json", manifest_identity)
        run.remember(source / "source-manifest.json")
        original_source = output / "original-layout"
        for name, target in original_layout_names(rows, contract).items():
            current = run.inputs[str(source / name)]
            P.retain(source / name, original_source / target, current)
            run.remember(original_source / target)
        P.retain(contract_path, output / "package-contract.json", run.inputs[str(contract_path)])
        run.remember(output / "package-contract.json")
        for name in HELPERS:
            path = HIA / name
            P.retain(path, output / "build-drivers" / name, run.remember(path))
            run.remember(output / "build-drivers" / name)
        cargo = ROOT / "codex-rs/Cargo.lock"
        P.retain(cargo, output / "Cargo.lock", run.remember(cargo))
        run.remember(output / "Cargo.lock")
        P.admit_sqlite_lock(output / "Cargo.lock", contract["sqlite"])
        hepta, lock, pin = P.preparation.pinned(args.hepta_root)
        P.require(pin["revision"] == contract["compiler_revision"], "v6 Hepta pin differs")
        compiler_rows = contract["policy"]["compiler_files"]
        for row in compiler_rows:
            path = hepta / P.relative(row["path"])
            identity = run.remember(path)
            P.require(all(identity[key] == row[key] for key in ("bytes", "sha256")),
                      "original v6 policy compiler source differs")
            P.retain(path, output / "compiler-sources" / row["path"], identity)
            run.remember(output / "compiler-sources" / row["path"])
        python = Path(sys.executable).resolve(strict=True)
        commands = declared_commands(output, args.gcc, args.ld, python, contract)
        def execute(name):
            timeout, argv = commands[name]
            return run.command(name, argv, timeout=timeout)
        tools = {}
        for name in ("gcc", "ld"):
            path = getattr(args, name)
            row = run.remember(path)
            P.require(row["sha256"] == contract["tools"][name]["sha256"],
                      "missing original v6 " + name + " identity; prepare the declared toolchain")
            tools[name] = row
            execute("tool-" + name)
        actual_ld = shutil.which("ld")
        P.require(actual_ld is not None and Path(actual_ld).resolve(strict=True) == args.ld,
                  "the original policy entry must resolve the admitted ld through PATH")
        tools["python"] = run.remember(python)
        run.report.update(output=str(output), repository=str(ROOT), compiler_pin=pin,
                          host_tools=tools, source_manifest=manifest_identity, compiler_root=str(hepta))
        crate = output / "sqlite-source.crate"
        P.retain(args.sqlite_crate, crate, run.remember(args.sqlite_crate))
        run.remember(crate)
        sqlite = output / "sqlite"
        for row in P.extract_sqlite(crate, sqlite, contract["sqlite"]).values():
            run.remember(Path(row["path"]))
        library = output / "libsqlite3-locked-0.39.1-bridge.so"
        P.sqlite_flags(sqlite / "build.rs", contract["sqlite"]["compile_flags"])
        execute("rebuild-fixed-sqlite")
        row = run.remember(library)
        P.require(row["sha256"] == contract["sqlite"]["library_sha256"]
                  and row["bytes"] == contract["sqlite"]["library_bytes"],
                  "reconstructed SQLite differs from the original immutable v6 dependency")
        policy_evidence = output / "policy-native"
        with environment({"PYTHONPATH": str(hepta), "HEPTA_RESOURCE_STATE_EVIDENCE": str(policy_evidence)}):
            command = execute("original-policy-native-tests")
        stderr = P.bound_read(Path(command["stderr"]["path"]), command["stderr"]).decode()
        P.require(stderr.count(" ... ok\n") == 3 and "Ran 3 tests in " in stderr
                  and stderr.endswith("\nOK\n"), "original policy method inventory differs")
        policy_receipt = decode(policy_evidence / "resource-state-native-build.json", run)
        policy = policy_evidence / "output/after-build/sqlite-resource-state.so"
        row = run.remember(policy)
        P.require(row["sha256"] == contract["policy"]["library_sha256"]
                  and row["bytes"] == contract["policy"]["library_bytes"]
                  and policy_receipt["native_image_sha256"] == row["sha256"],
                  "reconstructed policy differs from the original immutable v6 dependency")
        loaded = decode(policy_evidence / "source/loaded-hepta-source-index.json", run)
        actual = {row["module"]: {key: row[key] for key in ("bytes", "sha256")} for row in loaded}
        expected = {row["module"]: {key: row[key] for key in ("bytes", "sha256")} for row in compiler_rows}
        P.require(len(loaded) == len(actual) and actual == expected,
                  "actual policy compiler import closure differs")
        for row in loaded:
            path = Path(row["origin"])
            P.require(path.is_relative_to(hepta) and run.remember(path)["sha256"] == row["sha256"],
                      "policy loaded a compiler source outside the admitted checkout")
        c34 = output / "original-c34"
        execute("original-c34")
        c34_result = decode(c34 / "bridge-gate-result.json", run)
        P.require(c34_result == contract["original_c34_result"], "original C34 result differs")
        original_commands(c34, 34)
        pic = output / "pic"
        execute("original-pic3")
        original_commands(pic, 3)
        artifacts = decode(pic / "rust-artifact-inputs.json", run)
        P.require(artifacts["schema"] == "hepta.sqlite-durable-session-artifacts.v6"
                  and artifacts["frozen_c_sha256"] == contract["frozen_c_sha256"]
                  and artifacts["uses_new_pic_bridge_and_probe"] is True
                  and artifacts["original_34_stage_object_not_claimed_reused"] is True,
                  "original PIC artifact receipt differs")
        for name in ("bridge", "sqlite", "policy"):
            current = run.remember(Path(artifacts[name]["path"]))
            P.require(all(current[key] == artifacts[name][key] for key in ("bytes", "sha256")),
                      "original PIC artifact changed")
        bridge = Path(artifacts["bridge"]["path"])
        elf = inspect_bridge(bridge, original_source, contract)
        P.require("libsqlite3-locked-0.39.1-bridge.so" in elf["needed"]
                  and artifacts["policy"]["path"] in elf["needed"], "v6 dependency path closure differs")
        run.report.update(artifacts=artifacts, elf=elf, original_policy_methods=3,
                          original_c34= P.regular(c34 / "bridge-gate-result.json"),
                          original_c34_commands=34, original_pic_commands=3,
                          import_count=25, required_symbol_count=22, abi_slot_count=22,
                          public_export_count=len(contract["public_exports"]))
        run.check_inputs()
        run.report["pretest_seal"] = run.seal("v6-consumer-pretest.zip",
            [path for path in output.rglob("*") if path.is_file() and path.suffix != ".zip"])
        P.require(sources() == (manifest, rows, manifest_identity), "v6 source changed during build")
        P.require(P.preparation.pinned(hepta)[2] == pin, "v6 compiler checkout changed")
        run.check_inputs()
        run.report.update(status="built", all_inputs_unchanged=True, input_identities=run.inputs)
        P.save(output / "completed-build-observation.json", run.report)
        run.report["completion_seal"] = run.seal("v6-completion.zip",
            [path for path in output.rglob("*") if path.is_file() and path.suffix != ".zip"])
    except BaseException as error:
        run.report.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        receipt = P.save(output / "build.json", run.report)
        print(json.dumps({"status": run.report["status"], "build": receipt,
                          "rust_consumer_qualified": False}), flush=True)
    return run.report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("hepta-root", "sqlite-crate", "gcc", "ld", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name in ("PYTHONPATH", "LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT", "CFLAGS", "CPPFLAGS", "LDFLAGS",
                 "CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH", "COMPILER_PATH", "GCC_EXEC_PREFIX"):
        P.require(not os.environ.get(name), "unexpected v6 build override: " + name)
    os.environ.update(PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0",
                      GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    os.umask(0o077)
    # Source files stay immutable. Only this new task-local temporary root is used.
    temporary = args.output.parent / (args.output.name + "-temporary")
    P.require(not temporary.exists(), "v6 temporary directory already exists")
    temporary.mkdir(mode=0o700)
    with environment({"TMPDIR": str(temporary)}):
        build(args)


if __name__ == "__main__":
    main()
