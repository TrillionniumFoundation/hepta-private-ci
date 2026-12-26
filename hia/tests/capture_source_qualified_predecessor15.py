#!/usr/bin/env python3
"""Capture fresh published native15 inputs for the unchanged native16 gate."""

import argparse
import json
from pathlib import Path

from source_qualified_predecessor16_evidence import MODULES
from source_qualified_predecessor16_evidence import RUSTC_SHA
from source_qualified_predecessor16_evidence import checked
from source_qualified_predecessor16_evidence import command_records
from source_qualified_predecessor16_evidence import json_record
from source_qualified_predecessor16_evidence import native_evidence
from source_qualified_predecessor16_evidence import recheck
from source_qualified_predecessor16_evidence import regular
from source_qualified_predecessor16_evidence import require
from source_qualified_predecessor16_evidence import source_snapshot
from source_qualified_predecessor16_evidence import tree_files
from source_qualified_predecessor16_evidence import workflow_evidence
from source_qualified_predecessor16_evidence import write_new


def bind_workflow_source(snapshot, workflow):
    require(snapshot["root"] == workflow["root"]
            and snapshot["revision"] == workflow["commit"] and snapshot["tree"] == workflow["tree"],
            "workflow publication/root differs")
    left = {row["relative_path"]: row for row in snapshot["files"]}
    right = {row["path"]: row for row in workflow["files"]}
    require(set(left) == set(right), "workflow complete source inventory differs")
    for name, row in left.items():
        require(row["git_mode"] == right[name]["mode"] and all(row[key] == right[name][key] for key in
                ("git_blob", "bytes", "sha256", "device", "inode", "mtime_ns", "ctime_ns")),
                "workflow source physical identity changed: " + name)


def capture(args):
    source = args.source.resolve(strict=True)
    workflow = args.workflow.resolve(strict=True)
    output = args.output.absolute()
    require(not output.exists(), "select a new source15 descriptor output")
    require(not output.is_relative_to(source) and not source.is_relative_to(output)
            and not output.is_relative_to(workflow) and not workflow.is_relative_to(output)
            and not output.is_relative_to(Path("/home/qq/codex-hia-work")), "descriptor output overlaps protected inputs")
    result, workflow_sources, protected = workflow_evidence(workflow, "native15")
    before = source_snapshot(source, "native15")
    compiler_root = Path(workflow_sources["Hepta"]["root"])
    compiler_before = source_snapshot(compiler_root, "compiler")
    bind_workflow_source(before, workflow_sources["codex"])
    bind_workflow_source(compiler_before, workflow_sources["Hepta"])
    native_root = workflow / "hia-native"
    native, native_inventory, build_record = native_evidence(native_root, source, "native15")
    protected.extend(native_inventory["files"])
    public_record, public = json_record(workflow / "hia-allowed-prefixes.json")
    protected.append(public_record)
    require(public["passed"] is True and "hia/allowed_prefixes.hepta" in public["source_sha256"]
            and "hia/command_dispatch.hepta" not in public["source_sha256"], "fresh native15 public gate did not pass")
    source_files = {row["relative_path"]: row for row in before["files"]}
    for name, expected in public["source_sha256"].items():
        require(name in source_files and source_files[name]["sha256"] == expected,
                "public source is outside the complete published native15 tree")
    protected.extend(command_records(public))
    require(public["native_inputs"]["build.json"] == build_record["sha256"], "public gate used another native build")
    for name, expected in public["native_inputs"].items():
        protected.append(checked(native_root / name, expected))
    build = public["builds"]["native"]
    protected.extend((checked(build["rlib"], build["rlib_sha256"]),
                      checked(build["binary"], build["binary_sha256"])))
    captures = {}
    for kind, row in build["compiler_captures"].items():
        protected.append(checked(row["path"], row["sha256"]))
        capture_record, captures[kind] = json_record(row["path"])
        protected.append(capture_record)
    require(set(captures) == {"lib", "bin"} and 'feature="hia-native"' in captures["lib"]["argv"],
            "fresh native15 did not capture both real native compiler invocations")
    require(captures["lib"]["compiler"] == captures["bin"]["compiler"], "native15 compiler captures are crossed")
    rustc = Path(captures["lib"]["compiler"])
    protected.append(checked(rustc, RUSTC_SHA))
    require("rustc 1.96.1 (31fca3adb 2026-06-26)\n" in public["rustc"]
            and "commit-hash: 31fca3adb283cc9dfd56b49cdee9a96eb9c96ffd\n" in public["rustc"],
            "original public gate used a different compiler")
    commands = [row for row in public["commands"] if row["label"] == "build-native"]
    require(len(commands) == 1, "missing unique native15 Cargo build")
    call = commands[0]
    expected_command = [str(rustc.with_name("cargo")), "build", "--locked", "-p", "codex-execpolicy", "--bin",
                        "codex-execpolicy", "--target-dir", str(workflow / "hia-cargo-target"),
                        "--message-format=json", "--features", "hia-native"]
    require(call["command"] == expected_command, "fresh native15 Cargo argv differs")
    cargo = [json.loads(line) for line in Path(call["stdout"]["path"]).read_text().splitlines() if line]
    completed = [row for row in cargo if row.get("reason") == "build-finished"]
    require(len(completed) == 1 and completed[0]["success"] is True, "native15 Cargo completion differs")
    units = [row for row in cargo if row.get("reason") == "compiler-artifact"]
    for unit in units:
        for name in unit["filenames"]:
            protected.append(regular(Path(name)))
    for capture in captures.values():
        for name in capture["externs"].values():
            require(any(name in unit["filenames"] for unit in units), "native15 extern is not an actual Cargo unit")
            protected.append(regular(Path(name)))
    require(captures["bin"]["externs"]["codex_execpolicy"] == build["dependencies"]["codex_execpolicy"]["path"],
            "native15 binary did not consume the exact owner")
    for name in ("serde", "serde_json", "anyhow", "multimap", "codex_utils_absolute_path"):
        metadata, linked = captures["lib"]["externs"][name], captures["bin"]["externs"][name]
        matches = [unit for unit in units if unit["target"]["name"] == name
                   and metadata in unit["filenames"] and linked in unit["filenames"]]
        require(len(matches) == 1 and linked.endswith(".rlib"), "missing exact native15 dependency pair")
    output.mkdir()
    source_manifest = {
        "schema": "codex.hia.fresh-published-owner15-source.v1",
        "base_revision": before["revision"], "base_tree": before["tree"],
        "candidate_tree_without_new_canonical_docs": before["tree"],
        "legacy_tree_field_scope": "The unchanged loader field contains the exact complete published tree; no candidate source or documentation edits were made.",
        "published_revision": before["revision"], "published_tree": before["tree"],
        "raw_commit_hex": before["raw_commit_hex"], "source_only_snapshot": True,
        "files": [{"path": row["relative_path"], "mode": row["git_mode"], "git_blob": row["git_blob"],
                   "sha256": row["sha256"], "bytes": row["bytes"]} for row in before["files"]],
        "source_root": str(source), "original_workflow_result": protected[0],
        "actual_source_and_public_gate_rebuilt": True, "old_manifest_or_artifacts_reused": False,
    }
    source_record = write_new(output / "source-manifest.json", source_manifest)
    write_new(output / "SOURCE_BEFORE.json", {"native15": before, "compiler": compiler_before})
    descriptor = {
        "schema": "codex.hia.source-qualified-owner15-for-unchanged-owner16.v1",
        "source_manifest": source_record["path"], "source_manifest_sha256": source_record["sha256"],
        "public_report": public_record["path"], "public_report_sha256": public_record["sha256"],
        "published_revision": before["revision"], "published_tree": before["tree"],
        "library_dir": str(native_root), "native_module_count": len(MODULES[:15]),
        "rustc": public["rustc"], "rustc_sha256": RUSTC_SHA,
        "original_workflow_result": protected[0], "newly_captured": True,
        "original_frozen_owner15_identity_claimed": False, "performance_qualification": False,
    }
    descriptor_record = write_new(output / "descriptor.json", descriptor)
    recheck(protected)
    require(tree_files(native_root, independent=True) == native_inventory, "native15 full generated tree changed")
    after = source_snapshot(source, "native15")
    compiler_after = source_snapshot(compiler_root, "compiler")
    require(before == after and compiler_before == compiler_after, "complete publication custody changed")
    write_new(output / "SOURCE_AFTER.json", {"native15": after, "compiler": compiler_after})
    receipt = {"schema": "codex.hia.source-qualified-owner15-capture.v1", "passed": True,
               "descriptor": descriptor_record, "source_manifest": source_record,
               "input_files_rechecked": len({row["path"] for row in protected}),
               "complete_native_inputs": len(native_inventory["files"]), "cargo_units": len(units),
               "native_modules": list(native["modules"]), "source_and_inputs_unchanged": True,
               "original_workflow_blocks": result["executed_original_validation_blocks"],
               "old_prelinked_consumer_used": False, "actual_ci_claimed": False}
    write_new(output / "RESULT.json", receipt)
    print(json.dumps({"passed": True, "descriptor": descriptor_record}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "workflow", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    capture(parser.parse_args())


if __name__ == "__main__":
    main()
