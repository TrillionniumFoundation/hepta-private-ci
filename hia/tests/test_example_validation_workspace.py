"""Synthetic filesystem and Cargo-message unit fixtures, never qualification reports."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import example_validation_oracle as oracle
import example_validation_workspace as workspace


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def fixture_manifest(root):
    entries = []

    def visit(directory):
        rows = []
        for path in directory.iterdir():
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                data = os.fsencode(os.readlink(path))
                row = dict(path=relative, mode="120000", type="blob", sha=git_blob(data), size=len(data))
            elif path.is_dir():
                row = dict(path=relative, mode="040000", type="tree", sha=visit(path))
            else:
                data = path.read_bytes()
                row = dict(path=relative, mode="100755" if path.stat().st_mode & 0o111 else "100644",
                           type="blob", sha=git_blob(data), size=len(data))
            entries.append(row)
            rows.append((path.name.encode() + (b"/" if row["type"] == "tree" else b""), row, path.name))
        encoded = b"".join(row["mode"].lstrip("0").encode() + b" " + name.encode() + b"\0" + bytes.fromhex(row["sha"])
                           for _, row, name in sorted(rows, key=lambda item: item[0]))
        return hashlib.sha1(b"tree " + str(len(encoded)).encode() + b"\0" + encoded).hexdigest()

    tree = visit(root)
    return dict(schema="codex.hia.example-original-workspace-tree.v1", source_revision="a" * 40,
                source_tree=tree, entries=entries)


class WorkspaceFixture:
    def fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        parent = Path(temporary.name)
        root, current, work = (parent / name for name in ("frozen", "current", "work"))
        for path in (root, current, work):
            path.mkdir()
        files = {"codex-rs/Cargo.toml": b"[workspace]\nmembers=[]\n",
                 "codex-rs/Cargo.lock": b"version = 4\n",
                 "codex-rs/execpolicy/Cargo.toml": b"[package]\nname='unit-fixture'\n",
                 "codex-rs/execpolicy/src/lib.rs": b"// synthetic source fixture\n",
                 "transitive-source.txt": b"synthetic dependency source\n"}
        for name, data in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        document = fixture_manifest(root)
        metadata = parent / "tree.json"
        metadata.write_text(json.dumps(document))
        original = {name: data for name, data in files.items() if name.startswith("codex-rs/")}
        return root, current, work, metadata, document, original

    def admit(self, fixture):
        root, current, work, metadata, document, original = fixture
        report = {"inputs": {}}
        workspace.admit_original_workspace(report, root, metadata, original,
            revision=document["source_revision"], tree=document["source_tree"], current_root=current, work=work)
        return report


class OriginalWorkspaceTests(WorkspaceFixture, unittest.TestCase):
    def test_complete_tree_and_all_source_files_survive_finally(self):
        fixture = self.fixture()
        report = self.admit(fixture)
        self.assertTrue(workspace.recheck_original_workspace(report))
        self.assertIn("transitive-source.txt", report["original_workspace"]["files_before"])
        self.assertEqual(report["original_workspace"]["files_before"], report["original_workspace"]["files_finally"])

    def test_metadata_rejects_wrong_tree_revision_missing_parent_and_duplicate(self):
        _, _, _, _, original, _ = self.fixture()
        for mutation in (lambda d: d.update(source_revision="b" * 40),
                         lambda d: d.update(source_tree="0" * 40),
                         lambda d: d["entries"].append(copy.deepcopy(d["entries"][0])),
                         lambda d: d.update(entries=[e for e in d["entries"] if e["path"] != "codex-rs"]),
                         lambda d: d["entries"][0].update(path="../escape"),
                         lambda d: d["entries"][0].update(type="commit", mode="160000")):
            document = copy.deepcopy(original)
            mutation(document)
            with self.assertRaises(AssertionError):
                workspace.validate_tree_manifest(document, original["source_revision"], original["source_tree"])

    def test_missing_extra_changed_mode_and_dependency_source_are_rejected(self):
        for mutation in (lambda r: (r / "transitive-source.txt").unlink(),
                         lambda r: (r / "extra.txt").write_bytes(b"extra"),
                         lambda r: (r / "transitive-source.txt").write_bytes(b"different"),
                         lambda r: (r / "transitive-source.txt").chmod(0o755)):
            fixture = self.fixture()
            mutation(fixture[0])
            with self.assertRaises(AssertionError):
                self.admit(fixture)

    def test_current_root_alias_and_nested_work_are_rejected(self):
        root, current, work, metadata, document, original = self.fixture()
        for current_path, work_path in ((root, work), (current, root), (current, root / "codex-rs")):
            with self.assertRaises(AssertionError):
                workspace.admit_original_workspace({}, root, metadata, original,
                    revision=document["source_revision"], tree=document["source_tree"],
                    current_root=current_path, work=work_path)

    def test_hard_links_and_external_symlinks_are_rejected(self):
        for link_kind in ("hard", "symbolic"):
            fixture = self.fixture()
            root, _, _, metadata, _, _ = fixture
            target = root / "transitive-source.txt"
            target.unlink()
            outside = root.parent / "outside.txt"
            outside.write_bytes(b"synthetic dependency source\n")
            if link_kind == "hard":
                os.link(outside, target)
            else:
                target.symlink_to(outside)
            document = fixture_manifest(root)
            metadata.write_text(json.dumps(document))
            fixture = (*fixture[:4], document, fixture[5])
            with self.assertRaises(AssertionError):
                self.admit(fixture)

    def test_internal_symlink_is_bound_and_rechecked(self):
        fixture = self.fixture()
        root, _, _, metadata, _, _ = fixture
        (root / "source-link").symlink_to("transitive-source.txt")
        document = fixture_manifest(root)
        metadata.write_text(json.dumps(document))
        report = self.admit((*fixture[:4], document, fixture[5]))
        self.assertTrue(workspace.recheck_original_workspace(report))

    def test_same_bytes_replaced_inode_and_changed_manifest_fail_finally(self):
        for kind in ("inode", "manifest"):
            fixture = self.fixture()
            report = self.admit(fixture)
            if kind == "inode":
                target = fixture[0] / "transitive-source.txt"
                replacement = fixture[0].parent / "replacement.txt"
                replacement.write_bytes(target.read_bytes())
                replacement.replace(target)
            else:
                fixture[3].write_text(fixture[3].read_text() + "\n")
            with self.assertRaises(AssertionError):
                workspace.recheck_original_workspace(report)


class CargoCohortTests(WorkspaceFixture, unittest.TestCase):
    def captured(self, fault=None):
        fixture = self.fixture()
        original, current, work, _, _, _ = fixture
        report = self.admit(fixture)
        report["default_full_file_projection"] = {"workspace_dependency_comparison_pending": True}
        for name in ("Cargo.toml", "Cargo.lock", "execpolicy/Cargo.toml"):
            path = current / "codex-rs" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((original / "codex-rs" / name).read_bytes() + b"\n")
        compiler = work.parent / "rustc-fixture"
        compiler.write_bytes(b"This is not an executable compiler.")
        library = work.parent / "native-library-fixture"
        library.mkdir()
        seen = []

        def cargo_message_fixture(argv, directory, label, output_report, env, *, timeout, cwd):
            # Construct parser inputs only. No compiler, Cargo, raw gate, or binary runs.
            kind = label.removeprefix("cargo-")
            seen.append((kind, argv, env.copy(), timeout, cwd))
            root = original if kind == "original" else current
            target = Path(env["CARGO_TARGET_DIR"])
            target.mkdir(exist_ok=True)
            owner = root / "codex-rs/execpolicy/Cargo.toml"
            units, externs, binary_externs = [], {}, {}
            for dependency in ("serde", "serde_json", "starlark", "multimap", "codex_utils_absolute_path"):
                paths = [target / (dependency + extension) for extension in (".rmeta", ".rlib")]
                for path in paths:
                    data = (("original" if kind == "original" else "current") + dependency).encode()
                    if not path.exists():
                        path.write_bytes(data)
                    if fault == "drift" and kind == "current-native" and dependency == "serde":
                        path.write_bytes(data + b"changed")
                externs[dependency], binary_externs[dependency] = map(str, paths)
                units.append(dict(reason="compiler-artifact", package_id="fixture:" + dependency,
                    manifest_path=str(root / "dependency-fixtures" / dependency / "Cargo.toml"),
                    target={"name": dependency}, filenames=list(map(str, paths)), features=[], profile={"opt_level": "0"}))
            units.extend(dict(reason="compiler-artifact", package_id="fixture:owner", manifest_path=str(owner),
                              target={"name": name}, filenames=[], features=[], profile={"opt_level": "0"})
                         for name in ("codex_execpolicy", "codex-execpolicy"))
            flags = ['feature="hia-native"'] if kind == "current-native" else []
            if fault == "feature" and kind == "original":
                flags = ['feature="hia-native"']
            manifest_dir = current / "foreign" if fault == "source" and kind == "original" else owner.parent
            for suffix, actual_externs in (("lib", externs), ("bin", binary_externs)):
                capture = dict(compiler=str(compiler), argv=flags, externs=actual_externs, manifest_dir=str(manifest_dir))
                Path(env["HIA_EXAMPLE_COMPILER_CAPTURE"] + "." + suffix + ".json").write_text(json.dumps(capture))
            messages = units + ([] if fault == "completion" else [dict(reason="build-finished", success=True)])
            output = directory / (label + ".fixture-stdout")
            output.write_text("\n".join(map(json.dumps, messages)))
            return output

        base = {"CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_BUILD_JOBS": "2", "RAYON_NUM_THREADS": "2",
                "RUSTFLAGS": "current override", "CODEX_HIA_NATIVE_LIB_DIR": "wrong inherited path"}
        with mock.patch.object(oracle, "ROOT", current), mock.patch.object(oracle, "command", cargo_message_fixture):
            result = oracle.capture_dependencies(work, library, compiler, compiler, report, base, original_root=original)
        return result, report, seen, original, current

    def test_three_cohorts_keep_original_workspace_and_profiles_separate(self):
        result, report, calls, original, current = self.captured()
        self.assertEqual(set(result), {"original", "current-default", "current-native"})
        self.assertEqual([row[4] for row in calls], [original / "codex-rs", current / "codex-rs", current / "codex-rs"])
        self.assertNotEqual(result["original"]["dependencies"], result["current-default"]["dependencies"])
        self.assertEqual(result["current-default"]["dependencies"], result["current-native"]["dependencies"])
        for kind, argv, env, timeout, _ in calls:
            self.assertEqual(timeout, 1800)
            self.assertIn("--locked", argv)
            self.assertIn("--offline", argv)
            self.assertEqual((env["CARGO_BUILD_JOBS"], env["RAYON_NUM_THREADS"]), ("2", "2"))
            self.assertNotIn("RUSTFLAGS", env)
            self.assertEqual("CARGO_PROFILE_DEV_DEBUG" in env, kind != "original")
            self.assertEqual("--features" in argv, kind == "current-native")
        self.assertFalse(report["default_full_file_projection"]["workspace_dependency_comparison_pending"])

    def test_wrong_feature_source_missing_completion_and_current_drift_are_rejected(self):
        for fault in ("feature", "source", "completion", "drift"):
            with self.subTest(fault=fault), self.assertRaises(AssertionError):
                self.captured(fault)


class DefaultProjectionTests(unittest.TestCase):
    def fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        parser = "".join(f"use crate::rule::{name};\n" for name in
                         ("validate_match_examples", "validate_not_match_examples"))
        current_parser = "".join('#[cfg(not(feature = "hia-native"))]\n' + line + "\n"
                                 for line in parser.splitlines())
        current_parser += ('#[cfg(feature = "hia-native")]\n#[path = "hia_native_example_validation.rs"]\n'
                           'mod hia_native_example_validation;\n\n#[cfg(test)]\n'
                           '#[path = "example_validation_tests.rs"]\nmod example_validation_tests;\n\n')
        current_parser += ('    #[cfg(feature = "hia-native")]\n'
                           '    fn validate_pending_examples_from(&self, start: usize) -> Result<()> {\n'
                           '        hia_native_example_validation::validate_pending_examples_from(self, start)\n'
                           '    }\n\n    #[cfg(not(feature = "hia-native"))]\n')
        rule = ("use crate::policy::MatchOptions;\nuse crate::policy::Policy;\nuse shlex::try_join;\n"
                "pub(crate) fn validate_match_examples(\npub(crate) fn validate_not_match_examples(\n")
        current_rule = "".join('#[cfg(not(feature = "hia-native"))]\n' + line + "\n"
                               for line in rule.splitlines())
        original = {"codex-rs/execpolicy/src/parser.rs": parser.encode(),
                    "codex-rs/execpolicy/src/rule.rs": rule.encode(),
                    "codex-rs/execpolicy/build.rs": b"// synthetic build fixture\n",
                    "codex-rs/Cargo.toml": b"frozen manifest fixture\n",
                    "codex-rs/Cargo.lock": b"frozen lock fixture\n"}
        original.update({f"fixture-source-{number}.rs": b"unchanged synthetic source\n" for number in range(26)})
        current = dict(original)
        current.update({"codex-rs/execpolicy/src/parser.rs": current_parser.encode(),
                        "codex-rs/execpolicy/src/rule.rs": current_rule.encode(),
                        "codex-rs/execpolicy/build.rs": original["codex-rs/execpolicy/build.rs"] + b'    link_native("example_validation");\n',
                        "codex-rs/Cargo.toml": b"current manifest fixture\n",
                        "codex-rs/Cargo.lock": b"current lock fixture\n"})
        for name, raw in current.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        fixture = root / "projection-fixture"
        fixture.mkdir()
        files = {}
        for name in ("codex-rs/Cargo.lock", "codex-rs/Cargo.toml"):
            current_lines = current[name].decode().splitlines(keepends=True)
            files[name] = dict(
                original_sha256=hashlib.sha256(original[name]).hexdigest(),
                current_sha256=hashlib.sha256(current[name]).hexdigest(),
                changes=[dict(current_start=0, current_end=len(current_lines),
                              current_lines=current_lines,
                              original_lines=original[name].decode().splitlines(keepends=True))],
            )
        (fixture / "default_projection.json").write_text(json.dumps(dict(
            schema="codex.hia.example-validation-workspace-projection.v1",
            reference_manifest_sha256=oracle.ORIGINAL_MANIFEST_SHA256,
            files=files,
        )))
        return root, original, fixture

    def test_workspace_inverse_restores_both_files_and_keeps_dependencies_pending(self):
        root, original, fixture = self.fixture()
        report = {}
        with mock.patch.object(oracle, "ROOT", root), mock.patch.object(oracle, "FIXTURE", fixture):
            oracle.default_projection(report, original)
        projection = report["default_full_file_projection"]
        self.assertEqual((projection["files"], projection["source_files"]), (31, 29))
        self.assertTrue(projection["all_original_source_files_equal"])
        self.assertTrue(projection["all_original_files_equal"])
        self.assertTrue(projection["workspace_dependency_comparison_pending"])
        self.assertEqual(set(projection["workspace_metadata"]), {"codex-rs/Cargo.toml", "codex-rs/Cargo.lock"})
        self.assertTrue(all(not row["current_equals_frozen"] for row in projection["workspace_metadata"].values()))

    def test_changed_default_source_and_missing_frozen_row_are_rejected(self):
        for mutation in ("body", "row"):
            root, original, fixture = self.fixture()
            if mutation == "body":
                (root / "fixture-source-0.rs").write_bytes(b"unauthorized source change\n")
            else:
                original.pop("fixture-source-0.rs")
            with (mock.patch.object(oracle, "ROOT", root),
                  mock.patch.object(oracle, "FIXTURE", fixture),
                  self.subTest(mutation=mutation), self.assertRaises(AssertionError)):
                oracle.default_projection({}, original)

    def test_workspace_inverse_rejects_changed_identity_and_wrong_original(self):
        for mutation in ("current_bytes", "inverse_body", "original_digest"):
            root, original, fixture = self.fixture()
            projection_path = fixture / "default_projection.json"
            document = json.loads(projection_path.read_bytes())
            row = document["files"]["codex-rs/Cargo.lock"]
            if mutation == "current_bytes":
                (root / "codex-rs/Cargo.lock").write_bytes(b"changed current lock fixture\n")
            elif mutation == "inverse_body":
                row["changes"][0]["original_lines"] = ["wrong frozen lock fixture\n"]
            else:
                row["original_sha256"] = "0" * 64
            projection_path.write_text(json.dumps(document))
            with (mock.patch.object(oracle, "ROOT", root),
                  mock.patch.object(oracle, "FIXTURE", fixture),
                  self.subTest(mutation=mutation), self.assertRaises(AssertionError)):
                oracle.default_projection({}, original)


if __name__ == "__main__":
    unittest.main()
