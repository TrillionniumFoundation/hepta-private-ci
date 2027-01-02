#!/usr/bin/env python3
"""Exercise target provenance state transitions; fixture receipts are not product qualification."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import target_provenance as provenance


class TargetProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "source"
        (self.repo / "codex-rs/execpolicy").mkdir(parents=True)
        (self.repo / "hia").mkdir()
        for name in ("cargo_build.rs", "cargo_native_producer.rs", "cargo_native_source_batches.rs", "cargo_native_source_transport.rs", "cargo_native_archive.rs", "cargo_native_link_receipt.rs", "cargo_native_fd_link_receipt.rs",
                     "cargo_native_elf_naming.rs", "cargo_native_elf_remainders.rs",
                     "cargo_native_elf_shared.rs", "cargo_native_elf_shared_fd.rs"):
            shutil.copyfile(REPO / "hia" / name, self.repo / "hia" / name)
        shutil.copyfile(REPO / "codex-rs/execpolicy/build.rs", self.repo / "codex-rs/execpolicy/build.rs")
        (self.repo / "codex-rs/Cargo.lock").write_text("unit lock fixture\n")
        self.git("init", "-q")
        self.commit()
        self.target = self.root / "target"
        self.env = provenance.clean_environment(os.environ)
        self.env["CARGO_HOME"] = str(self.root / "cargo-home")
        self.tools = {"rustc": "/fixture/rustc", "version": "fixture rustc",
                      "files": {"/fixture/rustc": {"bytes": 1, "sha256": "a" * 64}}, "tools": {}}
        self.actual_toolchain = provenance.toolchain
        self.tool_patch = patch.object(provenance, "toolchain", side_effect=lambda *args: copy.deepcopy(self.tools))
        self.tool_mock = self.tool_patch.start()
        self.addCleanup(self.tool_patch.stop)
        self.number = 0

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=HIA fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "frozen fixture")

    def lease(self, mode="default", native=None, repo=None):
        self.number += 1
        lease = provenance.Lease(repo or self.repo, self.target, mode, None, self.env,
                                 self.root / ("report-" + str(self.number) + ".json"), native)
        self.addCleanup(lease.close)
        return lease

    def completed(self):
        lease = self.lease()
        lease.acquire()
        (self.target / "consumer-artifact").write_bytes(b"unit artifact fixture")
        lease.finish(True)
        lease.close()
        return lease

    def test_empty_origin_and_same_source_reuse_replay_content(self):
        original = self.completed()
        lease = self.lease()
        result = lease.acquire()
        self.assertTrue(result["reused"])
        self.assertEqual(result["identity"], original.before["identity"])
        completed = lease.finish(True)
        source = provenance.source_snapshot(self.repo)["git"]
        replayed = provenance.replay(self.repo, lease.report, source, "default", str(self.target),
                                     str(self.repo), {"sha256": "a" * 64, "version": "fixture rustc"})
        self.assertEqual(completed, replayed)

    def test_unknown_populated_target_is_not_adopted_or_modified(self):
        self.target.mkdir()
        path = self.target / "old-build-script"
        path.write_bytes(b"unverified cached executable")
        with self.assertRaisesRegex(ValueError, "unknown nonempty"):
            self.lease().acquire()
        self.assertEqual(list(self.target.iterdir()), [path])
        self.tool_mock.assert_not_called()

    def test_source_change_preserving_mtime_and_hidden_git_status_is_refused(self):
        self.completed()
        path = self.repo / "hia/cargo_native_archive.rs"
        stamp = path.stat()
        self.git("update-index", "--assume-unchanged", str(path.relative_to(self.repo)))
        path.write_text(path.read_text() + "\n// changed without an mtime change\n")
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        self.assertEqual(self.git("status", "--porcelain"), "")
        with self.assertRaisesRegex(ValueError, "frozen source bytes changed"):
            self.lease().acquire()

    def test_other_canonical_worktree_cannot_share_products(self):
        self.completed()
        other = self.root / "other-source"
        subprocess.run(["git", "clone", "-q", str(self.repo), str(other)], check=True)
        with self.assertRaisesRegex(ValueError, "source, path"):
            self.lease(repo=other).acquire()

    def test_lock_commit_compiler_and_config_changes_are_separate_refusals(self):
        self.completed()
        previous = copy.deepcopy(self.tools)
        self.tools["version"] = "different compiler"
        with self.assertRaisesRegex(ValueError, "compiler, mode or configuration"):
            self.lease().acquire()
        self.tools = previous
        config = Path(self.env["CARGO_HOME"]) / "config.toml"
        config.parent.mkdir()
        config.write_text('[build]\nrustflags = ["--cfg=changed"]\n')
        with self.assertRaisesRegex(ValueError, "configuration differs"):
            self.lease().acquire()
        config.unlink()
        (self.repo / "codex-rs/Cargo.lock").write_text("another locked dependency graph\n")
        self.commit()
        with self.assertRaisesRegex(ValueError, "source, path"):
            self.lease().acquire()

    def test_modes_and_native_archive_identity_cannot_be_relabelled(self):
        self.completed()
        selected = {"identity": {"archives": {"fixture.a": "a" * 64}}, "files": {}}
        with patch.object(provenance, "native_snapshot", return_value=selected):
            with self.assertRaisesRegex(ValueError, "mode or configuration"):
                self.lease("native", self.root / "native").acquire()
        report = json.loads((self.root / "report-1.json").read_text())
        report["mode"] = report["inputs"]["identity"]["mode"] = "native"
        report["origin"]["sha256"] = provenance.digest(provenance.canonical({
            "schema": provenance.SCHEMA, "target": str(self.target),
            "identity": report["inputs"]["identity"]}) + b"\n")
        path = self.root / "relabelled.json"
        path.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, "sandbox evidence"):
            provenance.replay(self.repo, path, report["inputs"]["source"]["git"], "native",
                              str(self.target), str(self.repo),
                              {"sha256": "a" * 64, "version": "fixture rustc"})

    def test_lease_excludes_another_process_and_failed_claim_survives(self):
        lease = self.lease()
        lease.acquire()
        child = subprocess.run([sys.executable, "-c",
            "import fcntl,os,sys; fd=os.open(sys.argv[1],os.O_RDWR); "
            "fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)",
            str(lease.lock_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertNotEqual(child.returncode, 0)
        self.assertIn(b"BlockingIOError", child.stderr)
        with self.assertRaises(BlockingIOError):
            self.lease().acquire()
        with self.assertRaisesRegex(ValueError, "failed command"):
            lease.finish(False)
        lease.close()
        self.assertTrue((self.target / provenance.ACTIVE).is_file())
        with self.assertRaisesRegex(ValueError, "interrupted or failed"):
            self.lease().acquire()

    def test_interruption_does_not_silently_complete_target(self):
        lease = self.lease()
        lease.acquire()
        lease.abort("interrupted fixture command")
        with self.assertRaisesRegex(ValueError, "interrupted or failed"):
            self.lease().acquire()
        self.assertEqual(json.loads(lease.report.read_text())["status"], "failed")

    def test_outside_product_write_and_duplicate_origin_are_refused(self):
        self.completed()
        (self.target / "consumer-artifact").write_bytes(b"unrecorded build")
        with self.assertRaisesRegex(ValueError, "products changed outside"):
            self.lease().acquire()
        origin = self.target / provenance.ORIGIN
        origin.write_text('{"schema": "first", "schema": "second"}\n')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.lease().acquire()

    def test_symlink_git_text_and_followed_bytes_both_bound(self):
        linked = self.repo / "hia/archive-alias.rs"
        linked.symlink_to("cargo_native_archive.rs")
        self.commit()
        lease = self.lease()
        lease.acquire()
        row = lease.before["source"]["files"]["hia/archive-alias.rs"]
        self.assertEqual(row["mode"], "120000")
        self.assertEqual(row["sha256"], provenance.digest(b"cargo_native_archive.rs"))
        self.assertEqual(row["followed"]["path"], "hia/cargo_native_archive.rs")
        self.assertNotEqual(row["sha256"], row["followed"]["sha256"])
        linked.unlink()
        linked.symlink_to("cargo_native_elf_naming.rs")
        with self.assertRaisesRegex(ValueError, "clean frozen|frozen source"):
            lease.finish(True)
        self.assertTrue((self.target / provenance.ACTIVE).is_file())

    def test_changed_exclusive_lock_prevents_completion(self):
        lease = self.lease()
        lease.acquire()
        lease.lock_path.unlink()
        lease.lock_path.touch()
        with self.assertRaisesRegex(ValueError, "lease file was replaced"):
            lease.finish(True)
        self.assertTrue((self.target / provenance.ACTIVE).exists())

    def test_existing_report_is_preserved(self):
        lease = self.completed()
        before = lease.report.read_bytes()
        with self.assertRaisesRegex(ValueError, "report already exists"):
            provenance.Lease(self.repo, self.target, "default", None, self.env, lease.report)
        self.assertEqual(lease.report.read_bytes(), before)

    def test_actual_rustc_version_keeps_stdout_line_endings_for_matrix_replay(self):
        rustc = os.environ.get("RUSTC") or subprocess.check_output(
            ["rustup", "which", "rustc"], cwd=REPO / "codex-rs", text=True).strip()
        original = subprocess.check_output([rustc, "-Vv"], text=True)
        self.assertTrue(original.endswith("\n"))
        # The command/version is real; file hashes remain this suite's explicit fixture.
        with patch.object(provenance, "file_record", return_value={"bytes": 1, "sha256": "a" * 64}):
            self.tools = self.actual_toolchain(self.repo, Path(rustc), self.env)
        self.assertEqual(self.tools["version"], original)
        lease = self.completed()
        provenance.replay(self.repo, lease.report, lease.before["source"]["git"], "default",
                          str(self.target), str(self.repo), {"version": original, "sha256": "a" * 64})

    def test_external_wrapper_bytes_are_part_of_reusable_identity(self):
        wrapper = self.root / "wrapper.py"
        wrapper.write_text("# explicit compiler wrapper fixture\n")
        self.env["RUSTC_WRAPPER"] = str(wrapper)
        self.completed()
        wrapper.write_text("# changed compiler wrapper fixture\n")
        with self.assertRaisesRegex(ValueError, "configuration differs"):
            self.lease().acquire()

    def test_actual_policy_config_normalizes_only_output_paths(self):
        import unified_policy_ci as policy
        import validate
        rustc = Path(os.environ.get("RUSTC") or subprocess.check_output(
            ["rustup", "which", "rustc"], cwd=REPO / "codex-rs", text=True).strip())
        extra = self.root / "additional-policy-input"
        extra.write_bytes(b"policy input A")
        records = []
        environments = []
        for name in ("first", "second"):
            directory = self.root / name
            directory.mkdir()
            nextest = directory / "nextest.toml"
            validate.write_nextest_configuration(REPO, nextest, directory / "nextest-store")
            configured = policy.configure(REPO, rustc, directory / "policy/config.json",
                                          directory / "receipts", [nextest, extra])
            environments.append(configured["environment"])
            records.append(provenance.runtime_configuration(REPO, configured["environment"], str(rustc)))
        self.assertNotEqual(records[0]["files"], records[1]["files"])
        self.assertEqual(records[0]["identity"], records[1]["identity"])
        extra.write_bytes(b"policy input B")
        changed = provenance.runtime_configuration(REPO, environments[1], str(rustc))
        self.assertNotEqual(records[0]["identity"], changed["identity"])
        config = Path(environments[1]["CODEX_HIA_SIMILAR_POLICY_CONFIG"])
        value = json.loads(config.read_text())
        value["supported_modes"] = [0]
        config.write_text(json.dumps(value))
        with self.assertRaisesRegex(RuntimeError, "policy configuration scope differs"):
            provenance.runtime_configuration(REPO, environments[1], str(rustc))

    def test_actual_rustc_build_script_and_old_missing_helper_depinfo(self):
        lease = self.lease()
        lease.acquire()
        rustc = os.environ.get("RUSTC") or subprocess.check_output(
            ["rustup", "which", "rustc"], cwd=REPO / "codex-rs", text=True).strip()
        binary = self.target / "debug/build/execpolicy-fixture/build_script_build-current"
        binary.parent.mkdir(parents=True)
        result = subprocess.run(
            [rustc, "execpolicy/build.rs", "--edition=2024", "--crate-name", "build_script_build",
             "--emit=dep-info,link", "-o", str(binary)], cwd=self.repo / "codex-rs",
            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(result.returncode, 0, result.stderr)
        observed = provenance.products(self.repo, self.target)
        self.assertEqual(len(observed["hia_build_scripts"]), 1)
        entry = next(iter(observed["hia_build_scripts"].values()))
        self.assertEqual(len(entry["inputs"]), 10)
        self.assertIn("hia/cargo_native_link_receipt.rs", entry["inputs"])
        self.assertNotIn("hia/cargo_native_fd_link_receipt.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_source_batches.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_elf_remainders.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_elf_shared.rs", entry["inputs"])
        self.assertNotIn("hia/cargo_native_elf_shared_fd.rs", entry["inputs"])
        self.assertEqual(subprocess.run([str(binary)], env=self.env, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE).returncode, 0)
        depinfo = binary.with_suffix(".d")
        original = depinfo.read_text()
        depinfo.write_text(original.replace(" execpolicy/../../hia/cargo_native_elf_remainders.rs", ""))
        with self.assertRaisesRegex(ValueError, "dependency closure differs"):
            lease.finish(True)
        self.assertTrue((self.target / provenance.ACTIVE).is_file())

    def clippy_source(self):
        bridge = self.repo / "codex-rs/utils/hia-native/build.rs"
        bridge.parent.mkdir(parents=True)
        fixture = REPO / "hia/tests/fixtures/target_provenance/original-clippy-build.rs.original"
        record = json.loads(fixture.with_suffix(".json").read_text())
        original = fixture.read_bytes()
        self.assertEqual(record["source_revision"], "3ff8525e4b10b32752823eb955368eae724eded7")
        self.assertEqual(record["source_path"], "codex-rs/utils/hia-native/build.rs")
        self.assertEqual(record["git_blob"], "fd03896c41fe90cff51cf7855294f28cc6436c13")
        self.assertEqual(len(original), record["bytes"])
        self.assertEqual(record["sha256"], "eaa12e287a21541138a9ab4d8297b2c523c6b69359d64a903f4ef9314709372e")
        self.assertEqual(provenance.digest(original), record["sha256"])
        bridge.write_bytes(original)
        for name in ("cargo_fd_build.rs", "cargo_fd_elf.rs"):
            shutil.copyfile(REPO / "hia" / name, self.repo / "hia" / name)
        (self.repo / "codex-rs/Cargo.toml").write_text("[workspace]\nmembers = []\n")
        shutil.copyfile(REPO / "codex-rs/clippy.toml", self.repo / "codex-rs/clippy.toml")
        self.commit()
        # As in this suite's rustc fixture, these are explicit tool identity
        # fixtures. The captured production dep-info is tested without relabeling
        # the failed real target or claiming a new compiler execution here.
        for name in ("cargo-clippy", "clippy-driver"):
            path = str(Path(self.tools["rustc"]).with_name(name))
            self.tools["tools"][name] = path
            self.tools["files"][path] = {"bytes": 1, "sha256": "b" * 64}

    def clippy_products(self):
        # Dependency order and env-dep records are from the actual Rust 1.96
        # Clippy build_script_build-96e76ebd26c197f4.d that caused the refusal:
        # SHA-256 0b99f86a072a8ab2d1634762e9c9ca157b287996e93d5c9ee33024989d56e77f.
        # This synthetic fixture substitutes source/target root prefixes and
        # the artifact directory/name; its binary bytes are an explicit fixture.
        # Dependency ordering and the two Clippy env-dep records are preserved.
        # Current nested batch and FD shared helpers are added at their actual include points.
        binary = self.target / "debug/build/codex-utils-hia-native-fixture/build_script_build-current"
        binary.parent.mkdir(parents=True, exist_ok=True)
        binary.write_bytes(b"explicit build-script artifact fixture")
        dependencies = [str(self.repo / "codex-rs/clippy.toml"), "utils/hia-native/build.rs",
                        "utils/hia-native/../../../hia/cargo_build.rs",
                        "utils/hia-native/../../../hia/cargo_native_producer.rs",
                        "utils/hia-native/../../../hia/cargo_native_source_batches.rs",
                        "utils/hia-native/../../../hia/cargo_native_source_transport.rs",
                        "utils/hia-native/../../../hia/cargo_native_archive.rs",
                        "utils/hia-native/../../../hia/cargo_native_link_receipt.rs",
                        "utils/hia-native/../../../hia/cargo_native_fd_link_receipt.rs",
                        "utils/hia-native/../../../hia/cargo_native_elf_naming.rs",
                        "utils/hia-native/../../../hia/cargo_native_elf_remainders.rs",
                        "utils/hia-native/../../../hia/cargo_native_elf_shared.rs",
                        "utils/hia-native/../../../hia/cargo_native_elf_shared_fd.rs",
                        "utils/hia-native/../../../hia/cargo_fd_build.rs",
                        "utils/hia-native/../../../hia/cargo_fd_elf.rs", "Cargo.toml"]
        text = str(binary.with_suffix(".d")) + ": " + " ".join(dependencies) + "\n\n"
        text += str(binary) + ": " + " ".join(dependencies) + "\n\n"
        text += "".join(name + ":\n" for name in dependencies)
        text += "\n# env-dep:CLIPPY_ARGS=--no-deps__CLIPPY_HACKERY__\n# env-dep:CLIPPY_CONF_DIR\n"
        path = binary.with_suffix(".d")
        path.write_text(text)
        return path

    def test_captured_clippy_pair_keeps_all_nine_rust_inputs_and_replays(self):
        self.clippy_source()
        lease = self.lease()
        lease.acquire()
        self.clippy_products()
        lease.finish(True)
        entry = next(iter(lease.record["products"]["hia_build_scripts"].values()))
        self.assertEqual(len(entry["inputs"]), 16)
        self.assertIn("hia/cargo_native_link_receipt.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_fd_link_receipt.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_source_batches.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_elf_remainders.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_elf_shared.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_elf_shared_fd.rs", entry["inputs"])
        self.assertEqual(set(entry["clippy"]["configuration"]),
                         {"codex-rs/Cargo.toml", "codex-rs/clippy.toml"})
        self.assertEqual(entry["clippy"]["configuration"]["codex-rs/clippy.toml"]["git_blob"],
                         self.git("rev-parse", "HEAD:codex-rs/clippy.toml"))
        provenance.replay(self.repo, lease.report, lease.before["source"]["git"], "default",
                          str(self.target), str(self.repo), {"version": "fixture rustc", "sha256": "a" * 64})

    def test_clippy_pair_requires_actual_dep_environment_and_bound_compiler(self):
        self.clippy_source()
        path = self.clippy_products()
        original = path.read_text()
        for label, changed in (
            ("missing marker", original.replace("# env-dep:CLIPPY_ARGS=--no-deps__CLIPPY_HACKERY__\n", "")),
            ("different arguments", original.replace("--no-deps__CLIPPY_HACKERY__", "--other__CLIPPY_HACKERY__")),
            ("configured external directory", original.replace("# env-dep:CLIPPY_CONF_DIR\n",
                                                               "# env-dep:CLIPPY_CONF_DIR=/external\n")),
            ("duplicate marker", original + "# env-dep:CLIPPY_CONF_DIR\n"),
        ):
            with self.subTest(label=label):
                path.write_text(changed)
                with self.assertRaisesRegex(ValueError, "dep-info provenance"):
                    provenance.products(self.repo, self.target, self.tools)
        path.write_text(original)
        with self.assertRaisesRegex(ValueError, "Clippy compiler identity"):
            provenance.products(self.repo, self.target)
        for name in ("cargo-clippy", "clippy-driver"):
            with self.subTest(missing_compiler=name):
                changed = copy.deepcopy(self.tools)
                del changed["files"][changed["tools"][name]]
                with self.assertRaisesRegex(ValueError, "Clippy compiler identity"):
                    provenance.products(self.repo, self.target, changed)

    def test_clippy_never_admits_missing_helper_unknown_or_external_extra(self):
        self.clippy_source()
        path = self.clippy_products()
        original = path.read_text()
        for label, changed in (
            ("missing receipt helper", original.replace(" utils/hia-native/../../../hia/cargo_native_link_receipt.rs", "")),
            ("missing FD receipt helper", original.replace(" utils/hia-native/../../../hia/cargo_native_fd_link_receipt.rs", "")),
            ("missing current source batch helper", original.replace(" utils/hia-native/../../../hia/cargo_native_source_batches.rs", "")),
            ("missing native transport helper", original.replace(" utils/hia-native/../../../hia/cargo_native_source_transport.rs", "")),
            ("missing real remainder helper", original.replace(" utils/hia-native/../../../hia/cargo_native_elf_remainders.rs", "")),
            ("missing real shared helper", original.replace(" utils/hia-native/../../../hia/cargo_native_elf_shared.rs", "")),
            ("missing FD shared helper", original.replace(" utils/hia-native/../../../hia/cargo_native_elf_shared_fd.rs", "")),
            ("unknown additional dependency", original.replace(" Cargo.toml\n", " Cargo.toml Cargo.lock\n")),
            ("incomplete configuration pair", original.replace(" Cargo.toml\n", "\n")),
            ("external same-name configuration", original.replace(str(self.repo / "codex-rs/clippy.toml"),
                                                                  str(self.root / "outside/clippy.toml"))),
        ):
            with self.subTest(label=label):
                path.write_text(changed)
                with self.assertRaisesRegex(ValueError, "dependency closure differs"):
                    provenance.products(self.repo, self.target, self.tools)

    def test_clippy_configuration_requires_frozen_git_bytes_and_mode(self):
        self.clippy_source()
        self.clippy_products()
        path = self.repo / "codex-rs/clippy.toml"
        original = path.read_bytes()
        self.git("update-index", "--assume-unchanged", "codex-rs/clippy.toml")
        path.write_bytes(original + b"\n# changed configuration\n")
        self.assertEqual(self.git("status", "--porcelain"), "")
        with self.assertRaisesRegex(ValueError, "frozen Clippy configuration bytes or mode"):
            provenance.products(self.repo, self.target, self.tools)
        path.write_bytes(original)
        path.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "frozen Clippy configuration bytes or mode"):
            provenance.products(self.repo, self.target, self.tools)
        path.chmod(0o644)
        self.git("update-index", "--no-assume-unchanged", "codex-rs/clippy.toml")
        self.git("rm", "--cached", "codex-rs/clippy.toml")
        self.git("-c", "user.name=HIA fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "configuration is no longer tracked")
        with self.assertRaisesRegex(ValueError, "frozen source pair"):
            provenance.products(self.repo, self.target, self.tools)

    def test_replay_derives_clippy_inputs_instead_of_trusting_receipt_extras(self):
        self.clippy_source()
        lease = self.lease()
        lease.acquire()
        self.clippy_products()
        lease.finish(True)
        original = json.loads(lease.report.read_text())
        for change in ("drop provenance", "changed config identity"):
            value = copy.deepcopy(original)
            entry = next(iter(value["products"]["hia_build_scripts"].values()))
            if change == "drop provenance":
                del entry["clippy"]
            else:
                entry["clippy"]["configuration"]["codex-rs/clippy.toml"]["sha256"] = "f" * 64
            report = self.root / (change.replace(" ", "-") + ".json")
            report.write_text(json.dumps(value))
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, "compiled HIA helper source closure differs"):
                    provenance.replay(self.repo, report, lease.before["source"]["git"], "default",
                                      str(self.target), str(self.repo),
                                      {"version": "fixture rustc", "sha256": "a" * 64})

    def test_native_new_receipt_same_archives_reuses_only_native_target(self):
        selected = {"root": "first", "identity": {"archives": {"fixture.a": "a" * 64}}, "files": {}}
        with patch.object(provenance, "native_snapshot", side_effect=lambda *args: copy.deepcopy(selected)):
            lease = self.lease("native", self.root / "native-first")
            lease.acquire()
            lease.finish(True)
            lease.close()
            selected["root"] = "second"
            lease = self.lease("native", self.root / "native-second")
            self.assertTrue(lease.acquire()["reused"])
            selected["identity"]["archives"]["fixture.a"] = "b" * 64
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                lease.finish(True)

    def test_partial_origin_cannot_be_completed_by_a_later_claim(self):
        actual = provenance.atomic
        def interrupted(path, value):
            if path.name == provenance.ACTIVE:
                raise OSError("interrupted before claim")
            return actual(path, value)
        with patch.object(provenance, "atomic", side_effect=interrupted):
            with self.assertRaisesRegex(OSError, "interrupted before claim"):
                self.lease().acquire()
        with self.assertRaisesRegex(ValueError, "lacks a completed"):
            self.lease().acquire()

    def test_real_child_command_writes_only_under_held_lease(self):
        report = self.root / "command.json"
        script = ("import os; from pathlib import Path; "
                  "p=Path(os.environ['CARGO_TARGET_DIR']); "
                  "assert (p/'.hia-target-active.json').is_file(); "
                  "assert os.environ['RUSTC']=='/fixture/rustc'; "
                  "assert 'CARGO_BUILD_RUSTC' not in os.environ; "
                  "(p/'actual-child-output').write_bytes(b'child wrote under lease')")
        argv = ["target_provenance.py", "--repo", str(self.repo), "--target", str(self.target),
                "--report", str(report), "--", sys.executable, "-c", script]
        with patch.object(sys, "argv", argv), patch.dict(os.environ, {
                **self.env, "RUSTC": "/unrecorded/compiler", "CARGO_BUILD_RUSTC": "/unrecorded/override"}):
            self.assertEqual(provenance.main(), 0)
        self.assertEqual(json.loads(report.read_text())["status"], "passed")
        self.assertFalse((self.target / provenance.ACTIVE).exists())
        argv[argv.index("--report") + 1] = str(self.root / "failed-command.json")
        argv[-1] = "raise SystemExit(7)"
        with patch.object(sys, "argv", argv), patch.dict(os.environ, {
                **self.env, "RUSTC": "/unrecorded/compiler", "CARGO_BUILD_RUSTC": "/unrecorded/override"}):
            with self.assertRaisesRegex(ValueError, "failed command"):
                provenance.main()
        self.assertTrue((self.target / provenance.ACTIVE).exists())


    def current_cfg_source(self):
        self.clippy_source()
        shutil.copyfile(REPO / "codex-rs/utils/hia-native/build.rs",
                        self.repo / "codex-rs/utils/hia-native/build.rs")
        for path in (REPO / "hia").glob("cargo_*.rs"):
            shutil.copyfile(path, self.repo / "hia" / path.name)
        self.commit()
        rustc = os.environ.get("RUSTC") or subprocess.check_output(
            ["rustup", "which", "rustc"], cwd=REPO / "codex-rs", text=True).strip()
        rustc = str(Path(rustc).resolve(strict=True))
        self.tools = {"rustc": rustc, "version": subprocess.check_output([rustc, "-Vv"], text=True),
                      "files": {rustc: provenance.file_record(Path(rustc))}, "tools": {}}

    def compiled_cfg_case(self, features=(), cargo_shaped=False):
        self.current_cfg_source()
        lease = self.lease()
        lease.acquire()
        unit = "codex-utils-hia-native-c16ace67ff685448" if cargo_shaped else "hia-native-current"
        filename = "build_script_build-c16ace67ff685448" if cargo_shaped else "build_script_build-current"
        binary = self.target / "debug/build" / unit / filename
        result = lease.compile_build_script("codex-rs/utils/hia-native/build.rs", binary, features)
        self.assertEqual(result.returncode, 0, result.stderr)
        return lease, binary

    def replay_cfg_case(self, lease, report=None):
        return provenance.replay(
            self.repo, report or lease.report, lease.before["source"]["git"], "default",
            str(self.target), str(self.repo),
            {"version": self.tools["version"], "sha256": self.tools["files"][self.tools["rustc"]]["sha256"]})

    def test_current_v7_build_script_keeps_its_actual_new_include(self):
        # The real direct-rustc invocation now emits its own configuration receipt.
        # The old captured Clippy fixture above remains independent and unchanged.
        lease, binary = self.compiled_cfg_case()
        observed = provenance.products(self.repo, self.target, self.tools)
        self.assertEqual(len(observed["hia_build_scripts"]), 1)
        entry = next(iter(observed["hia_build_scripts"].values()))
        helper = "hia/cargo_sqlite_owned_resource_v7.rs"
        self.assertEqual(entry["inputs"][helper], provenance.file_record(self.repo / helper))
        depinfo = binary.with_suffix(".d")
        original = depinfo.read_text()
        spelling = " utils/hia-native/../../../" + helper
        self.assertIn(spelling, original)
        depinfo.write_text(original.replace(spelling, ""))
        self.rewrite_negative_receipt_dep_hash(binary)
        with self.assertRaisesRegex(ValueError, "^HIA build-script dependency closure differs from current source$"):
            lease.finish(True)
        self.assertTrue((self.target / provenance.ACTIVE).is_file())

    def test_actual_cfg_disabled_omits_only_conditional_helpers_and_replays(self):
        lease, _ = self.compiled_cfg_case()
        lease.finish(True)
        entry = next(iter(lease.record["products"]["hia_build_scripts"].values()))
        self.assertEqual(entry["configuration"]["features"], [])
        self.assertEqual(entry["configuration"]["kind"], "rustc-invocation")
        self.assertNotIn("hia/cargo_owned_build.rs", entry["inputs"])
        self.assertNotIn("hia/cargo_owned_object.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_fd_link_receipt.rs", entry["inputs"])
        self.assertIn("hia/cargo_native_elf_shared_fd.rs", entry["inputs"])
        self.replay_cfg_case(lease)

    def test_actual_cfg_enabled_requires_both_conditional_helpers_and_replays(self):
        lease, _ = self.compiled_cfg_case(("gaussian-pairwise-frame",))
        lease.finish(True)
        entry = next(iter(lease.record["products"]["hia_build_scripts"].values()))
        self.assertEqual(entry["configuration"]["features"], ["gaussian-pairwise-frame"])
        self.assertIn("hia/cargo_owned_build.rs", entry["inputs"])
        self.assertIn("hia/cargo_owned_object.rs", entry["inputs"])
        self.replay_cfg_case(lease)

    def rewrite_negative_receipt_dep_hash(self, binary):
        # Deliberately mutate an isolated negative-test receipt as well as .d.
        # This reaches source-closure checking after the earlier byte-binding gate.
        receipt = Path(str(binary) + provenance.build_cfg.RECEIPT_SUFFIX)
        record = json.loads(receipt.read_text())
        record["dep_info_sha256"] = provenance.file_record(binary.with_suffix(".d"))["sha256"]
        receipt.write_bytes(provenance.canonical(record) + b"\n")

    def test_actual_cfg_enabled_missing_conditional_helper_is_refused(self):
        _, binary = self.compiled_cfg_case(("gaussian-pairwise-frame",))
        depinfo = binary.with_suffix(".d")
        text = depinfo.read_text()
        spelling = " utils/hia-native/../../../hia/cargo_owned_build.rs"
        self.assertIn(spelling, text)
        depinfo.write_text(text.replace(spelling, ""))
        self.rewrite_negative_receipt_dep_hash(binary)
        with self.assertRaisesRegex(ValueError, "dependency closure differs"):
            provenance.products(self.repo, self.target, self.tools)

    def test_actual_cfg_disabled_extra_conditional_helper_is_refused(self):
        _, binary = self.compiled_cfg_case()
        depinfo = binary.with_suffix(".d")
        text = depinfo.read_text()
        first, rest = text.split("\n", 1)
        depinfo.write_text(first + " utils/hia-native/../../../hia/cargo_owned_build.rs\n" + rest)
        self.rewrite_negative_receipt_dep_hash(binary)
        with self.assertRaisesRegex(ValueError, "dependency closure differs"):
            provenance.products(self.repo, self.target, self.tools)

    def test_actual_cfg_without_invocation_evidence_is_refused(self):
        _, binary = self.compiled_cfg_case()
        Path(str(binary) + provenance.build_cfg.RECEIPT_SUFFIX).unlink()
        with self.assertRaisesRegex(ValueError, "lacks unambiguous actual configuration evidence"):
            provenance.products(self.repo, self.target, self.tools)

    def test_actual_direct_invocation_binding_tampering_is_refused(self):
        _, binary = self.compiled_cfg_case()
        receipt = Path(str(binary) + provenance.build_cfg.RECEIPT_SUFFIX)
        original = json.loads(receipt.read_text())
        for field in ("owner", "source_root", "compiler", "identity_sha256", "dep_info_sha256", "binary", "binary_sha256", "argv", "returncode"):
            with self.subTest(field=field):
                value = copy.deepcopy(original)
                if field == "compiler":
                    value[field]["sha256"] = "b" * 64
                elif field == "argv":
                    value[field][1] = "execpolicy/build.rs"
                elif field == "returncode":
                    value[field] = False
                else:
                    value[field] = "wrong-" + value[field]
                receipt.write_bytes(provenance.canonical(value) + b"\n")
                with self.assertRaisesRegex(ValueError, "configuration binding differs"):
                    provenance.products(self.repo, self.target, self.tools)
        receipt.write_bytes(provenance.canonical(original) + b"\n")

    def test_cfg_witness_report_tampering_is_refused_during_replay(self):
        lease, _ = self.compiled_cfg_case()
        lease.finish(True)
        original = copy.deepcopy(lease.record)
        for field in ("features", "owner", "compiler", "path", "raw"):
            with self.subTest(field=field):
                value = copy.deepcopy(original)
                entry = next(iter(value["products"]["hia_build_scripts"].values()))
                evidence = entry["configuration"]
                if field == "features":
                    evidence[field] = ["gaussian-pairwise-frame"]
                elif field == "compiler":
                    evidence[field]["sha256"] = "c" * 64
                else:
                    evidence[field] = "wrong-" + evidence[field]
                report = self.root / ("tampered-cfg-" + field + ".json")
                report.write_bytes(provenance.canonical(value) + b"\n")
                with self.assertRaises(ValueError):
                    self.replay_cfg_case(lease, report)

    def test_actual_report_rejects_a_second_configuration_witness_on_capture_and_replay(self):
        # The initial receipt and completed report come from actual direct rustc.
        # The extra captured Cargo JSON is deliberately foreign negative evidence.
        lease, binary = self.compiled_cfg_case(cargo_shaped=True)
        lease.finish(True)
        record = copy.deepcopy(lease.record)
        dep_name, entry = next(iter(record["products"]["hia_build_scripts"].items()))
        cfg = provenance.build_cfg
        extra_name = cfg.fingerprint_path(dep_name)
        extra = self.target / extra_name
        extra.parent.mkdir(parents=True)
        fixture = REPO / "hia/tests/fixtures/target_provenance/cargo_1_96_hia_native_default.fingerprint.json"
        extra.write_bytes(fixture.read_bytes())
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            cfg.read_configuration(
                self.target, dep_name, entry["binary"], files=record["products"]["files"],
                tools=self.tools, identity=record["inputs"]["identity"], owner=entry["owner"],
                dep_text=entry["dep_info"], source_root=str(self.repo))
        with self.assertRaisesRegex(ValueError, "lacks unambiguous actual configuration evidence"):
            provenance.products(self.repo, self.target, self.tools)
        record["products"]["files"][extra_name] = {**provenance.file_record(extra), "executable": False}
        report = self.root / "tampered-two-configuration-witnesses.json"
        report.write_bytes(provenance.canonical(record) + b"\n")
        with self.assertRaisesRegex(ValueError, "lacks unambiguous actual configuration evidence"):
            self.replay_cfg_case(lease, report)

    def test_scoped_cfg_edges_ignore_literals_and_reject_unsupported_guards(self):
        cfg = provenance.build_cfg
        text = ('const HASH: &str = r#"#"#;\n'
                'const TEXT: &str = r###"include!(\\"ghost.rs\\");"###;\n'
                '/* outer /* nested */ include!("ghost2.rs"); */\n'
                '#[cfg(feature = "x")] mod first { include!("a.rs"); }\n'
                'include!("b.rs");\n')
        edges = cfg.source_edges(text)
        self.assertEqual([path for path, _ in edges], ["a.rs", "b.rs"])
        self.assertEqual([path for path, guards in edges
                          if all(cfg.enabled(guard, set()) for guard in guards)], ["b.rs"])
        self.assertEqual([path for path, guards in edges
                          if all(cfg.enabled(guard, {"x"}) for guard in guards)], ["a.rs", "b.rs"])
        for text in ('#[cfg(target_os = "linux")] mod m { include!("a.rs"); }',
                     '#[cfg(feature = "x")] mod optional { mod child; }',
                     '#[cfg(target_os = "linux")] mod optional { mod child; }',
                     'mod optional { mod child; }',
                     '#[cfg(feature = "x")] fn f() { include!("a.rs"); }',
                     '#[cfg_attr(feature = "x", path = "a.rs")] mod m;',
                     'macro_rules! m { () => { include!("a.rs"); } }',
                     'include!(concat!("a", ".rs"));'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "unsupported"):
                cfg.source_edges(text)

    def captured_cargo_configuration(self, raw=None, path=None):
        # This is a parser/record-binding fixture, not a new Cargo execution.
        # Its fingerprint bytes were retained from an actual Cargo 1.96.0 unit.
        cfg = provenance.build_cfg
        fixture = REPO / "hia/tests/fixtures/target_provenance/cargo_1_96_hia_native_default.fingerprint.json"
        original = fixture.read_bytes()
        self.assertEqual(provenance.digest(original), "20fb81b184f7f009d478cf70df94de751fc29a0b0c79de53406d6d92e909531f")
        raw = original.decode() if raw is None else raw
        dep = "debug/build/codex-utils-hia-native-c16ace67ff685448/build_script_build-c16ace67ff685448.d"
        expected_path = cfg.fingerprint_path(dep)
        path = expected_path if path is None else path
        binary = str(Path(dep).with_suffix(""))
        tools = copy.deepcopy(self.tools)
        tools["tools"]["cargo"] = "/fixture/cargo"
        tools["files"]["/fixture/cargo"] = {"bytes": 1, "sha256": "d" * 64}
        files = {path: {"bytes": len(raw.encode()), "sha256": provenance.digest(raw.encode())},
                 binary: {"bytes": 1, "sha256": "e" * 64}}
        return cfg.configuration_record(
            "cargo-fingerprint", path, raw, files=files, tools=tools,
            identity={"source_root": str(self.repo)}, owner="codex-rs/utils/hia-native/build.rs",
            dep_name=dep, dep_text="fixture: utils/hia-native/build.rs\n", binary=binary,
            source_root=str(self.repo), target=str(self.target))

    def test_captured_cargo_active_features_are_distinct_from_declarations(self):
        evidence = self.captured_cargo_configuration()
        self.assertEqual(evidence["features"], ["default"])
        self.assertNotIn("gaussian-pairwise-frame", evidence["features"])
        self.assertIn("gaussian-pairwise-frame", json.loads(json.loads(evidence["raw"])["declared_features"]))

    def test_cargo_configuration_wrong_unit_or_flag_override_is_refused(self):
        original = json.loads(self.captured_cargo_configuration()["raw"])
        changes = [
            ("features", '["default", "default"]'),
            ("features", '["undeclared-feature"]'),
            ("rustflags", ["--cfg", 'feature="gaussian-pairwise-frame"']),
            ("rustflags", ["@unbound-response-file"]),
            ("local", [{"CheckDepInfo": {"dep_info": "another/unit", "checksum": False}}]),
        ]
        for field, replacement in changes:
            with self.subTest(field=field, replacement=replacement):
                value = copy.deepcopy(original)
                value[field] = replacement
                with self.assertRaises(ValueError):
                    self.captured_cargo_configuration(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "another build-script unit"):
            self.captured_cargo_configuration(path="debug/.fingerprint/another-unit/build-script-build-script-build.json")


if __name__ == "__main__":
    unittest.main()
