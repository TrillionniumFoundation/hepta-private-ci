#!/usr/bin/env python3
"""Deterministic custody fixtures, never claims of native/public execution.

The fixed serde source inventory is copied from the retained d8 v2 receipt. All
other fixture libraries/logs are deliberately small test data. Mutations refresh
their byte identities where appropriate, so rejection must come from the actual
metadata/graph/command relation rather than only a stale checksum.
"""
import base64
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zlib

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import patch_application_execution_bindings as execution

SERDE_FILES = json.loads(zlib.decompress(base64.b64decode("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")))


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class Fixture:
    def __init__(self, root, native_root=None):
        self.source, self.work = root / "source", root / "output/application-work"
        self.native_root = native_root or root / "output/native"
        self.entries, self.files = {}, {}
        self.value = {"work_dir": str(self.work), "commands_file": str(self.work / "commands/commands.json"),
                      "inputs": {}, "actual_cargo_graphs": {},
                      "reference_tests": {"passed": execution.REFERENCE_TESTS, "skipped": 0}}
        for name in execution.SOURCE_INPUTS:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture source " + name)
            self.value["inputs"][str(path)] = identity(path.read_bytes())
        self.packages, self.package_by_name = {}, {}
        for name in sorted(execution.identity.REQUIRED | {"codex_apply_patch"}):
            directory = self.source / (execution.identity.CRATE if name == "codex_apply_patch" else "codex-rs/fixture/" + name)
            directory.mkdir(parents=True)
            manifest = directory / "Cargo.toml"
            manifest.write_text("fixture manifest for " + name)
            package_name = "codex-apply-patch" if name == "codex_apply_patch" else name
            package_id = directory.as_uri().replace("file:", "path+file:", 1) + "#" + package_name + "@0.0.0"
            target = {"kind": ["lib"], "crate_types": ["lib"], "name": name, "src_path": str(directory / "src/lib.rs"),
                      "edition": "2024", "doc": True, "doctest": False, "test": True}
            package = {"id": package_id, "name": package_name, "version": "0.0.0", "source": None,
                       "manifest_path": str(manifest), "targets": [target],
                       "features": {"hia-native": []} if name == "codex_apply_patch" else {}}
            self.packages[package_id] = package
            self.package_by_name[name] = package
        root_serde = Path("/fixture/.cargo/registry/src/index/serde_json-1.0.157")
        target = {"kind": ["lib"], "crate_types": ["lib"], "name": "serde_json", "src_path": str(root_serde / "src/lib.rs"),
                  "edition": "2021", "doc": True, "doctest": True, "test": True}
        package = {"id": execution.dependencies.PACKAGE, "name": "serde_json", "version": "1.0.157",
                   "source": execution.dependencies.LOCK_ENTRY["source"], "manifest_path": str(root_serde / "Cargo.toml"),
                   "targets": [target], "features": {"default": [], "std": []}}
        self.packages[package["id"]] = package
        self.package_by_name["serde_json"] = package
        lock = (REPO / "codex-rs/Cargo.lock").read_bytes()
        (self.source / "codex-rs/Cargo.lock").write_bytes(lock)
        self.value["v2_serde_source"] = {"package_id": package["id"], "lock_path": str(self.source / "codex-rs/Cargo.lock"),
            "lock_sha256": identity(lock)["sha256"], "lock_entry": copy.deepcopy(execution.dependencies.LOCK_ENTRY),
            "archive_path": str(root_serde.parent.parent.parent / "cache/index/serde_json-1.0.157.crate"),
            "archive_sha256": execution.dependencies.LOCK_ENTRY["checksum"], "archive_bytes": 160492,
            "source_root": str(root_serde), "source_files": copy.deepcopy(SERDE_FILES),
            "source_tree_sha256": execution.dependencies.SOURCE_TREE_SHA256, "metadata_target": target,
            "historical_dependency_equivalence_claimed": False}
        owner = self.package_by_name["codex_apply_patch"]
        self.resolved = {name: self.package_by_name[name]["id"] for name in execution.identity.REQUIRED}
        captured = {"packages": list(self.packages.values()), "resolve": {"nodes": [{"id": owner["id"],
                    "deps": [{"name": name, "pkg": package_id} for name, package_id in sorted(self.resolved.items())]}]}}
        raw = encoded(captured)
        self.put("commands/cargo-metadata.jsonl", raw)
        self.value["cargo_metadata"] = {"metadata_sha256": identity(raw)["sha256"], "packages": {
            key: {**{name: row[name] for name in ("manifest_path", "source", "name", "version")},
                  "manifest_sha256": SERDE_FILES["Cargo.toml"]["sha256"] if key == package["id"]
                  else identity(Path(row["manifest_path"]).read_bytes())["sha256"]} for key, row in self.packages.items()}}
        self.graphs, self.messages = {}, {}
        for side in ("default", "native"):
            stage = self.work / (side + "-deps")
            graph = {"direct": {}, "files": {}, "units": [], "native_paths": [], "stage": str(stage),
                     "actual_cargo_build_succeeded": True}
            messages = []
            for index, (name, package) in enumerate(self.package_by_name.items()):
                suffix = f"{index + (100 if side == 'native' and name == 'codex_apply_patch' else 0):016x}"
                names = ["lib" + name + "-" + suffix + ext for ext in (".rlib", ".rmeta")]
                unit = {"package_id": package["id"], "target": package["targets"][0],
                        "features": ["hia-native"] if side == "native" and name == "codex_apply_patch" else [],
                        "profile": copy.deepcopy(execution.admission.PROFILE), "files": names, "fingerprint_sha256": "a" * 64}
                graph["units"].append(unit)
                for filename in names:
                    payload = b"!<arch>\nfixture " + filename.encode()
                    self.put(side + "-deps/" + filename, payload)
                    graph["files"][filename] = {"source": "/fixture/target/debug/deps/" + filename,
                        "path": str(stage / filename), **identity(payload), "package_id": package["id"]}
                message = {"reason": "compiler-artifact", **{key: unit[key] for key in ("package_id", "target", "features", "profile")},
                           "filenames": [graph["files"][filename]["source"] for filename in names], "fresh": True}
                messages.append(message)
                if name != "serde_json":
                    graph["direct"][name] = {"path": str(stage / names[0]), "unit": unit}
            message = copy.deepcopy(next(row for row in messages if row["package_id"] == owner["id"]))
            message["filenames"] = ["/fixture/target/debug/deps/codex_apply_patch-fixture-tests"]
            message["profile"] = {**message["profile"], "test": True}
            message["fresh"] = False
            messages += [message, {"reason": "build-finished", "success": True}]
            raw = b"".join(json.dumps(row).encode() + b"\n" for row in messages)
            self.put("commands/cargo-" + side + ".jsonl", raw)
            graph["artifact_jsonl_sha256"] = identity(raw)["sha256"]
            self.put(side + "-dependency-manifest.json", encoded(graph))
            self.value["actual_cargo_graphs"][side] = {"manifest": str(self.work / (side + "-dependency-manifest.json")),
                "artifact_jsonl_sha256": graph["artifact_jsonl_sha256"], "owner_unit": graph["direct"]["codex_apply_patch"]["unit"],
                "library_units": len(graph["units"])}
            self.graphs[side], self.messages[side] = graph, messages
        rustc = Path("/fixture/toolchain/bin/rustc")
        self.value["toolchain"] = {"rustc": str(rustc), "rustc_sha256": identity(b"fixture rustc")["sha256"],
            "cargo_sha256": identity(b"fixture cargo")["sha256"], "rustc_version": "rustc 1.96.0 (fixture)\n",
            "cargo_version": "cargo 1.96.0 (fixture)\n"}
        for tool in ("rustc", "cargo"):
            self.value["inputs"][str(rustc.parent / tool)] = identity(("fixture " + tool).encode())
            self.put("commands/" + tool + "-version.stdout", self.value["toolchain"][tool + "_version"].encode())
        self.commands(rustc)

    def put(self, name, raw, mode=0o644):
        self.files[name] = raw
        self.entries[name] = {"kind": "file", "mode": mode, **identity(raw)}
        self.value["inputs"][str(self.work / name)] = identity(raw)

    def commands(self, rustc):
        cargo = rustc.parent / "cargo"
        reference = self.work / "source-admission/reference"
        self.value["source_admission"] = {"reference_root": str(reference)}
        source = reference / execution.identity.CRATE / "src/lib.rs"
        self.put(source.relative_to(self.work).as_posix(), b"fixture reference source")
        library, tests = self.work / "libcodex_apply_patch_reference_v2.rlib", self.work / "whole-v2-reference-tests"
        self.put(library.name, b"fixture reference library")
        self.put(tests.name, b"fixture tests", 0o755)
        spec = {"rustc-version": [rustc, "-vV"], "cargo-version": [cargo, "--version"],
            "cargo-metadata": [cargo, "metadata", "--locked", "--format-version=1", "--filter-platform",
                               "x86_64-unknown-linux-gnu", "--no-default-features"],
            "cargo-native-policy-admission": ["/fixture/bin/python3", self.source / "hia/similar_policy.py",
                                               "--verify-cargo-log", self.work / "commands/cargo-native.jsonl"],
            "list-whole-v2-reference-tests": [tests, "--list"]}
        for side in ("default", "native"):
            spec["cargo-" + side] = [cargo, "build", "--locked", "--no-default-features", "-p", "codex-apply-patch",
                                      "--tests", "--message-format=json-render-diagnostics"]
        spec["cargo-native"] += ["--features", "hia-native"]
        flags = execution.cargo.flags(rustc, self.graphs["default"], original=True)
        spec["compile-whole-v2-reference"] = flags + ["--crate-name", "codex_apply_patch_reference_v2", "--crate-type", "rlib", source, "-o", library]
        spec["compile-whole-v2-reference-tests"] = flags + ["--crate-name", "codex_apply_patch_reference_v2_tests", "--test", source, "-o", tests]
        self.put("commands/list-whole-v2-reference-tests.stdout", "\n".join(name + ": test" for name in execution.REFERENCE_TESTS).encode())
        for index, name in enumerate(execution.REFERENCE_TESTS):
            label = "reference-test-" + str(index)
            spec[label] = [tests, "--exact", name, "--nocapture", "--test-threads=1"]
            self.put("commands/" + label + ".stdout", ("test " + name + " ... ok\ntest result: ok. 1 passed; 0 failed; 0 ignored;\n").encode())
        for side in ("reference", "default", "native"):
            graph = self.graphs["native" if side == "native" else "default"]
            owner = library if side == "reference" else Path(graph["direct"]["codex_apply_patch"]["path"])
            serde = next(row["path"] for row in graph["files"].values()
                         if row["package_id"] == execution.dependencies.PACKAGE and row["path"].endswith(".rlib"))
            binary = self.work / ("application-" + side)
            self.put(binary.name, b"fixture binary " + side.encode(), 0o755)
            driver = self.source / "hia/tests/patch_application_oracle/driver.rs"
            args = execution.cargo.flags(rustc, graph, original=True) + ["--check-cfg", "cfg(native_application)",
                "--extern", "serde_json=" + serde, "--extern", "codex_apply_patch=" + str(owner)]
            if side == "native":
                args += ["--cfg", "native_application", "-C", "link-arg=-Wl,--wrap=codex_hia_patch_application",
                         "-L", "native=" + str(self.native_root)]
                args += [arg for name in execution.admission.MODULES for arg in ("-l", "static=codex_hia_" + name)]
            spec["compile-public-" + side] = args + ["--crate-name", "application_v2_" + side, driver, "-o", binary]
            spec["symbols-" + side] = ["nm", "--defined-only", binary]
            self.put("commands/symbols-" + side + ".stdout", b"000 T codex_hia_patch_application\n001 T __wrap_codex_hia_patch_application\n" if side == "native" else b"")
        graph = self.graphs["native"]
        similar = graph["direct"]["similar"]["unit"]["files"]
        owner_id = graph["direct"]["codex_apply_patch"]["unit"]["package_id"]
        claims = []
        for message in self.messages["native"]:
            if message.get("package_id") != owner_id:
                continue
            selected = graph["files"][similar[0 if message["profile"]["test"] else 1]]
            for path in message["filenames"]:
                file = graph["files"].get(Path(path).name, identity(b"fixture tests"))
                claims.append({"actual_cargo_artifact": {"path": path, **{key: file[key] for key in ("bytes", "sha256")}},
                    "selected_extern": {"path": selected["source"], **{key: selected[key] for key in ("bytes", "sha256")}},
                    "policy_mode": 0, "cargo_fresh": message["fresh"], "cargo_package_id": owner_id, "cargo_profile": message["profile"]})
        receipt = {"schema": "codex.hia.similar-policy-cache-admission.v1", "passed": True,
            "cargo_log": {"path": str(self.work / "commands/cargo-native.jsonl"), **identity(self.files["commands/cargo-native.jsonl"])},
            "consumer_artifacts": claims}
        self.put("commands/cargo-native-policy-admission.stdout", encoded(receipt))
        commands = []
        for label in execution.ROLES:
            stdout = "commands/" + label + (".jsonl" if label in execution.JSONL_ROLES else ".stdout")
            stderr = "commands/" + label + ".stderr"
            if stdout not in self.files:
                self.put(stdout, b"")
            self.put(stderr, b"")
            commands.append({"label": label, "argv": list(map(str, spec[label])), "returncode": 0,
                "cwd": str(self.source / "codex-rs" if label.startswith("cargo-") and label != "cargo-version" else self.source),
                **{stream: str(self.work / name) for stream, name in (("stdout", stdout), ("stderr", stderr))},
                **{stream + "_" + key: item for stream, name in (("stdout", stdout), ("stderr", stderr))
                   for key, item in identity(self.files[name]).items()}})
        self.put("commands/commands.json", encoded(commands))

    def check(self):
        execution.check_bindings(self.source, self.value, self.source, self.work, self.entries, self.files,
                                 native_root=self.native_root)

    def edit_json(self, name, change):
        value = json.loads(self.files[name])
        change(value)
        self.put(name, encoded(value))
        if name.startswith("commands/") and name != "commands/commands.json":
            commands = json.loads(self.files["commands/commands.json"])
            for row in commands:
                for stream in ("stdout", "stderr"):
                    if row[stream] == str(self.work / name):
                        row.update({stream + "_" + key: value for key, value in identity(self.files[name]).items()})
            self.put("commands/commands.json", encoded(commands))


class ExecutionBindingsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="execution-bindings-")
        self.addCleanup(self.temporary.cleanup)
        self.fixture = Fixture(Path(self.temporary.name))

    def test_complete_transport_fixture_is_admitted(self):
        self.fixture.check()

    def test_explicit_native_output_root_is_independent_of_work_directory(self):
        fixture = Fixture(Path(self.temporary.name) / "independent", Path(self.temporary.name) / "native-d070")
        fixture.check()
        fixture.native_root = Path(self.temporary.name) / "different-build"
        with self.assertRaisesRegex(ValueError, "argv differs"):
            fixture.check()

    def test_every_oracle_source_is_mandatory_and_bound_to_actual_bytes(self):
        for name in ("patch_application_oracle/validation.py", "patch_effects_oracle/observations.py", "file_update_oracle/cargo.py"):
            path = self.fixture.source / "hia/tests" / name
            row = self.fixture.value["inputs"].pop(str(path))
            with self.assertRaises(ValueError):
                self.fixture.check()
            self.fixture.value["inputs"][str(path)] = row
        path.write_text("changed import dependency")
        with self.assertRaisesRegex(ValueError, "source input changed"):
            self.fixture.check()

    def test_each_required_report_structure_is_mandatory(self):
        for field in ("actual_cargo_graphs", "cargo_metadata", "v2_serde_source", "commands_file"):
            with self.subTest(field=field):
                value = self.fixture.value.pop(field)
                with self.assertRaises(ValueError):
                    self.fixture.check()
                self.fixture.value[field] = value

    def test_every_command_role_is_required_and_ordered(self):
        original = self.fixture.files["commands/commands.json"]
        for index in range(len(execution.ROLES)):
            with self.subTest(role=execution.ROLES[index]):
                rows = json.loads(original)
                del rows[index]
                self.fixture.put("commands/commands.json", encoded(rows))
                with self.assertRaisesRegex(ValueError, "command roles"):
                    self.fixture.check()
        rows = json.loads(original)
        rows[0], rows[1] = rows[1], rows[0]
        self.fixture.put("commands/commands.json", encoded(rows))
        with self.assertRaisesRegex(ValueError, "command roles"):
            self.fixture.check()

    def test_reference_test_cannot_execute_an_unrelated_binary(self):
        self.fixture.edit_json("commands/commands.json", lambda rows: rows[9]["argv"].__setitem__(0, "/bin/true"))
        with self.assertRaisesRegex(ValueError, "argv differs"):
            self.fixture.check()

    def test_compile_commands_bind_source_extern_output_and_cwd(self):
        original = self.fixture.files["commands/commands.json"]
        for role, field in (("compile-whole-v2-reference", "source"), ("compile-whole-v2-reference-tests", "output"),
                            ("compile-public-native", "owner"), ("compile-public-default", "cwd")):
            with self.subTest(role=role, field=field):
                rows = json.loads(original)
                row = next(item for item in rows if item["label"] == role)
                if field == "cwd":
                    row["cwd"] = "/elsewhere"
                elif field == "owner":
                    at = next(index for index, arg in enumerate(row["argv"]) if arg.startswith("codex_apply_patch="))
                    row["argv"][at] = "codex_apply_patch=/unrelated.rlib"
                else:
                    row["argv"][-3 if field == "source" else -1] = "/unrelated"
                self.fixture.put("commands/commands.json", encoded(rows))
                with self.assertRaises(ValueError):
                    self.fixture.check()

    def test_executables_and_actual_owner_inputs_cannot_be_omitted(self):
        names = [self.fixture.work / name for name in ("whole-v2-reference-tests", "application-reference", "application-default", "application-native")]
        names += [Path(self.fixture.graphs[side]["direct"]["codex_apply_patch"]["path"]) for side in ("default", "native")]
        for name in names:
            with self.subTest(name=name):
                value = self.fixture.value["inputs"].pop(str(name))
                with self.assertRaises(ValueError):
                    self.fixture.check()
                self.fixture.value["inputs"][str(name)] = value

    def test_metadata_summary_must_match_actual_cargo_stdout(self):
        owner = self.fixture.package_by_name["codex_apply_patch"]["id"]
        self.fixture.value["cargo_metadata"]["packages"][owner]["version"] = "different"
        with self.assertRaisesRegex(ValueError, "metadata differs"):
            self.fixture.check()

    def test_graph_summary_and_full_graph_cannot_disagree(self):
        self.fixture.value["actual_cargo_graphs"]["native"]["library_units"] = 1
        with self.assertRaisesRegex(ValueError, "graph summary"):
            self.fixture.check()

    def test_rehashed_manifest_cannot_narrow_the_actual_artifact_graph(self):
        self.fixture.edit_json("native-dependency-manifest.json", lambda graph: graph["units"].pop())
        with self.assertRaisesRegex(ValueError, "graph was narrowed"):
            self.fixture.check()

    def test_rehashed_manifest_cannot_replace_actual_owner_dispatch(self):
        self.fixture.edit_json("native-dependency-manifest.json", lambda graph: graph["direct"]["codex_apply_patch"]["unit"].__setitem__("features", []))
        with self.assertRaisesRegex(ValueError, "dispatch"):
            self.fixture.check()

    def test_staged_dependency_bytes_and_inventory_are_bound(self):
        name = next(name for name in self.fixture.entries if name.startswith("native-deps/"))
        self.fixture.entries[name]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "artifact identity"):
            self.fixture.check()

    def test_serde_source_cannot_be_self_declared_or_retargeted(self):
        original = copy.deepcopy(self.fixture.value["v2_serde_source"])
        for field, changed in (("archive_sha256", "0" * 64), ("archive_bytes", True),
                               ("source_tree_sha256", "0" * 64), ("lock_path", "/elsewhere/Cargo.lock"),
                               ("historical_dependency_equivalence_claimed", True)):
            with self.subTest(field=field):
                self.fixture.value["v2_serde_source"] = {**copy.deepcopy(original), field: changed}
                with self.assertRaises(ValueError):
                    self.fixture.check()
        self.fixture.value["v2_serde_source"] = copy.deepcopy(original)
        self.fixture.value["v2_serde_source"]["source_files"].pop("src/lib.rs")
        with self.assertRaisesRegex(ValueError, "complete source tree"):
            self.fixture.check()

    def test_rehashed_native_policy_receipt_must_cover_actual_libraries(self):
        self.fixture.edit_json("commands/cargo-native-policy-admission.stdout", lambda value: value["consumer_artifacts"].pop())
        with self.assertRaisesRegex(ValueError, "consumer artifact set"):
            self.fixture.check()

    def test_duplicate_json_fields_are_rejected(self):
        self.fixture.put("commands/commands.json", b'{"label": 1, "label": 2}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.fixture.check()


if __name__ == "__main__":
    unittest.main()
