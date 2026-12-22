"""Admit a genuine v6 source package before supplying its Rust compile-time pin.

The v6 bridge has an original absolute policy dependency. Admission deliberately
requires the producer's final package path; move source inputs and rebuild the
package at its intended location instead of relabelling an old shared image.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlite_durable_session_v6_producer as F
import sqlite_owned_resource_v7_package as K

P = F.P
SCHEMA = "codex.hia.sqlite-durable-session-cargo-admission.v6"


def admit(package, repository, output, target):
    P.require(repository == Path(__file__).resolve().parent.parent,
              "v6 repository differs from its executing admission source")
    P.require(target == "x86_64-unknown-linux-gnu" and sys.platform == "linux",
              "v6 package requires the original GNU target")
    for path in (package, repository, output):
        P.require(path.is_absolute() and path.is_dir() and path.resolve(strict=True) == path,
                  "v6 roles must be canonical directories")
    P.require(not output.is_relative_to(package) and not output.is_relative_to(repository / "hia"),
              "v6 Cargo output overlaps an admitted input")
    reader = K.Admission(package)
    report = reader.decode(package / "build.json")
    P.require(report.get("schema") == F.SCHEMA and report.get("status") == "built"
              and report.get("all_inputs_unchanged") is True
              and report.get("rust_consumer_qualified") is False
              and report.get("production_writer_migrated") is False
              and report.get("v7_used_as_v6") is False,
              "v6 package has no complete genuine source build")
    P.require(report["output"] == str(package), "v6 package moved away from its absolute dependency location")
    completed = reader.decode(package / "completed-build-observation.json")
    P.require({key: value for key, value in report.items() if key != "completion_seal"} == completed,
              "v6 report differs from its sealed original completion")
    pretest = reader.seal(report["pretest_seal"], package)
    completion = reader.seal(report["completion_seal"], package)
    expected = {row["member"] for row in completion["members"]}
    expected.update({Path(report["completion_seal"]["path"]).relative_to(package).as_posix(),
                     Path(completion["archive"]["path"]).relative_to(package).as_posix(),
                     Path(pretest["archive"]["path"]).relative_to(package).as_posix(), "build.json"})
    P.require(set(P.inventory(package)) == expected, "v6 package file inventory differs")
    hia = repository / "hia"
    contract = reader.decode(hia / "sqlite_durable_session_v6.package_contract.json")
    P.require(contract["schema"] == F.CONTRACT_SCHEMA and contract["target"] == target,
              "v6 current contract differs")
    P.require(reader.read(package / "package-contract.json") ==
              reader.read(hia / "sqlite_durable_session_v6.package_contract.json"),
              "v6 package was built for a different contract")
    P.require(reader.read(package / "Cargo.lock") == reader.read(repository / "codex-rs/Cargo.lock"),
              "v6 current Cargo dependency lock differs")
    P.admit_sqlite_lock(package / "Cargo.lock", contract["sqlite"])
    for name in F.HELPERS:
        P.require(reader.read(package / "build-drivers" / name) == reader.read(hia / name),
                  "v6 current build helper differs: " + name)
    current, current_rows, current_id = F.sources(hia / "sqlite_durable_session_v6")
    retained, retained_rows, retained_id = F.sources(package / "source")
    P.require(current == retained and K.same_content(current_id, retained_id),
              "v6 retained source manifest differs")
    reader.read(hia / "sqlite_durable_session_v6/source-manifest.json", current_id)
    reader.read(package / "source/source-manifest.json", retained_id)
    for name in current_rows:
        P.require(K.same_content(current_rows[name], retained_rows[name]), "v6 source postimage differs")
        reader.read(hia / "sqlite_durable_session_v6" / name, current_rows[name])
        reader.read(package / "source" / name, retained_rows[name])
    mapped = F.original_layout_names(retained_rows, contract)
    actual_layout = P.inventory(package / "original-layout")
    P.require(set(actual_layout) == set(mapped.values()), "v6 original source layout inventory differs")
    for name, target_name in mapped.items():
        observed = actual_layout[target_name]
        P.require(all(observed[key] == retained_rows[name][key] for key in ("bytes", "sha256", "mode")),
                  "v6 materialized original source differs")
        reader.read(package / "original-layout" / target_name, observed)
    lock = reader.decode(hia / "toolchain.json")
    P.require(report["compiler_pin"]["revision"] == contract["compiler_revision"] == lock["revision"],
              "v6 original Hepta compiler pin differs")
    loaded = reader.decode(package / "policy-native/source/loaded-hepta-source-index.json")
    expected_compiler = {row["module"]: row for row in contract["policy"]["compiler_files"]}
    P.require(len(loaded) == len(expected_compiler) and
              {row["module"] for row in loaded} == set(expected_compiler),
              "v6 policy compiler import inventory differs")
    compiler_root = Path(report["compiler_root"])
    P.require(compiler_root.is_absolute(), "v6 original compiler role is not absolute")
    for row in loaded:
        expected_row = expected_compiler[row["module"]]
        P.require(row["origin"] == str(compiler_root / expected_row["path"])
                  and all(row[key] == expected_row[key] for key in ("bytes", "sha256")),
                  "v6 policy compiler origin or bytes differ")
        path = package / "compiler-sources" / expected_row["path"]
        current = P.regular(path)
        P.require(all(current[key] == expected_row[key] for key in ("bytes", "sha256")),
                  "retained v6 policy compiler bytes differ")
        reader.read(path, current)
    for name in ("gcc", "ld"):
        P.require(report["host_tools"][name]["sha256"] == contract["tools"][name]["sha256"],
                  "v6 original host tool identity differs")
    commands = F.declared_commands(package, *(Path(report["host_tools"][name]["path"])
                                            for name in ("gcc", "ld", "python")), contract)
    P.require([row["name"] for row in report["commands"]] == list(commands),
              "v6 original production stage inventory differs")
    for row in report["commands"]:
        timeout, argv = commands[row["name"]]
        P.require(row["timeout_seconds"] == timeout and row["returncode"] == 0
                  and row["timed_out"] is False and row["cwd"] == str(package)
                  and row["argv"] == list(map(str, argv)),
                  "v6 build stage failed or used a different command or budget")
        for stream in ("stdout", "stderr"):
            P.require(row[stream]["path"] == str(package / (row["name"] + "." + stream)),
                      "v6 original command log role differs")
            reader.relocated(row[stream], package)
    c34 = reader.decode(package / "original-c34/bridge-gate-result.json")
    P.require(c34 == contract["original_c34_result"], "v6 original native controls differ")
    F.original_commands(package / "original-c34", 34)
    F.original_commands(package / "pic", 3)
    P.require(report["original_policy_methods"] == 3 and report["original_c34_commands"] == 34
              and report["original_pic_commands"] == 3 and report["import_count"] == 25
              and report["required_symbol_count"] == 22 and report["abi_slot_count"] == 22
              and report["public_export_count"] == len(contract["public_exports"]),
              "v6 original ABI or control scope differs")
    artifacts = reader.decode(package / "pic/rust-artifact-inputs.json")
    P.require(artifacts == report["artifacts"] and artifacts["schema"] ==
              "hepta.sqlite-durable-session-artifacts.v6"
              and artifacts["frozen_c_sha256"] == contract["frozen_c_sha256"]
              and artifacts["uses_new_pic_bridge_and_probe"] is True
              and artifacts["original_34_stage_object_not_claimed_reused"] is True,
              "v6 runtime artifact manifest differs")
    names = {"bridge": "libhepta_sqlite_durable_session.so",
             "sqlite": "libsqlite3-locked-0.39.1-bridge.so", "policy": "direct-resource-policy.so"}
    for name, basename in names.items():
        row = artifacts[name]
        path = package / "pic/artifacts" / basename
        P.require(row["path"] == str(path), "v6 artifact escaped the original package role")
        observed = P.regular(path)
        P.require(all(observed[key] == row[key] for key in ("bytes", "sha256")),
                  "v6 runtime artifact bytes differ")
        reader.read(path, observed)
        if name != "bridge":
            P.require(row["sha256"] == contract[name]["library_sha256"]
                      and row["bytes"] == contract[name]["library_bytes"], "v6 fixed dependency differs")
    bridge = package / "pic/artifacts/libhepta_sqlite_durable_session.so"
    elf = F.inspect_bridge(bridge, package / "original-layout", contract)
    P.require(elf == report["elf"] and sorted(elf["needed"]) ==
              sorted([artifacts["policy"]["path"], "libsqlite3-locked-0.39.1-bridge.so", "libc.so.6"]),
              "v6 actual shared-image dependency closure differs")
    P.require(set(contract["required_symbols"]) <= set(elf["exports"]),
              "v6 original Rust API is incomplete")
    reader.unchanged()
    directory = Path(tempfile.mkdtemp(prefix="sqlite-v6-", dir=output))
    P.save(directory / "cargo-binding.json", {
        "schema": SCHEMA, "target": target, "package": str(package),
        "bridge": P.regular(bridge), "artifact_manifest": P.regular(package / "pic/rust-artifact-inputs.json"),
        "source_manifest": current_id, "input_count": len(reader.inputs),
        "input_identities": reader.inputs, "rust_consumer_qualified": False,
        "production_writer_migrated": False})
    reader.unchanged()
    return bridge, artifacts["bridge"]["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "repository", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--target", required=True)
    args = parser.parse_args()
    bridge, digest = admit(args.package, args.repository, args.output, args.target)
    P.require("\n" not in str(bridge) and "\r" not in str(bridge), "invalid v6 protocol path")
    print(SCHEMA)
    print(bridge)
    print(digest)


if __name__ == "__main__":
    main()
