"""Test real Git/source archives and ELF transport without product claims."""
import copy
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qualification_custody as custody
import qualification_transport as transport


class EvidenceTransportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-transport-fixture-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "source"
        self.repo.mkdir()
        (self.repo / "source.txt").write_text("actual archive fixture\n")
        (self.repo / "source-link").symlink_to("source.txt")
        for arguments in (("init", "-q"), ("add", "."),
                          ("-c", "user.name=HIA fixture", "-c", "user.email=fixture@example.invalid",
                           "commit", "-qm", "original fixture")):
            subprocess.run(["git", "-C", str(self.repo), *arguments], check=True, capture_output=True)
        self.output = self.root / "run"
        (self.output / "logs").mkdir(parents=True)
        self.target = self.root / "target"
        self.target.mkdir()
        native = self.output / "native"
        native.mkdir()
        real_elf = Path(shutil.which("true")).resolve(strict=True)
        shutil.copyfile(real_elf, native / "bound-native-input")
        self.executable = self.target / "fixture-tests"
        shutil.copyfile(real_elf, self.executable)
        self.executable.chmod(0o755)
        self.inventory = self.output / "logs/fixture-compiled-custody.stdout"
        data = {"test-count": 1, "rust-build-meta": {
            "target-directory": str(self.target), "non-test-binaries": {}},
            "rust-suites": {"fixture-package": {"binary-id": "fixture-package",
                "binary-path": str(self.executable), "package-name": "fixture-package",
                "status": "listed", "testcases": {"one_case": {
                    "kind": "test", "ignored": False, "filter-match": {"status": "matches"}}}}}}
        self.inventory.write_text(json.dumps(data))
        self.config = self.output / "nextest.toml"
        self.config.write_text('[profile.local]\nretries=0\n')
        self.run = SimpleNamespace(output=self.output, summary={
            "output_root": str(self.output), "source_root": str(self.repo),
            "cargo_targets": {"default": str(self.target), "native": str(self.root / "unused-native")},
            "external_configuration_hashes": {str(self.config): custody.sha(self.config)},
            "external_artifact_hashes": {}, "stages": [],
            "qualification_scope": "transport-parser-fixture", "product_qualified": False})
        source = {"name": "current-source-retention", "status": "passed",
                  "result": custody.archive_source(self.run, self.repo)}
        bundle = custody.capture(self.run, self.inventory, "fixture-package", "default-fixture")
        result = {"inventory": custody.identity(self.inventory),
                  "compiled_test_ids": bundle["compiled_test_ids"], "preserved": bundle,
                  "configuration": custody.identity(self.config),
                  "actual_ELFs_after_execution": custody.verify_preserved(bundle, True)}
        self.compiled = {"name": "fixture-compiled-custody", "status": "passed", "result": result}
        snapshot = {"name": "native-artifacts-before-consumers", "status": "passed",
                    "result": custody.native_inventory(native)}
        self.run.summary["stages"] = [source, self.compiled, snapshot]
        final = {"name": "current-source-native-and-retained-ELFs-final", "status": "passed",
                 "result": custody.finish(self.run, self.repo, source, snapshot["result"])}
        self.run.summary["stages"].append(final)
        archived = {"name": transport.STAGE, "status": "running"}
        self.run.summary["stages"].append(archived)
        archived["result"] = transport.freeze(self.run)
        archived["status"] = "passed"
        self.download = self.root / "download"
        (self.download / "logs").mkdir(parents=True)
        shutil.copyfile(self.output / transport.ARCHIVE, self.download / transport.ARCHIVE)
        shutil.copyfile(self.inventory, self.download / "logs" / self.inventory.name)

    def replay(self):
        entries = transport.replay(self.repo, self.download, self.run.summary)
        return transport.replay_bundle(self.download, self.run.summary, entries, self.compiled)

    def test_download_replays_without_old_target_and_preserves_modes_inside_archive(self):
        self.target.rename(self.root / "retired-target")
        shutil.rmtree(self.output / "preserved")
        (self.download / transport.ARCHIVE).chmod(0o644)
        _, identities = self.replay()
        self.assertEqual(identities, [["fixture-package", "one_case"]])
        with tarfile.open(self.download / transport.ARCHIVE, "r:gz") as archive:
            saved = self.compiled["result"]["preserved"]["executables"][0]["preserved"]
            member = archive.getmember(transport.relative(self.run.summary, saved["path"]))
            self.assertEqual(member.mode, 0o755)
            self.assertEqual(archive.extractfile(member).read(4), b"\x7fELF")
        self.assertFalse(self.run.summary["product_qualified"])

    def test_changed_source_or_compiled_inventory_is_rejected(self):
        source = self.repo / "source.txt"
        old = source.read_bytes()
        source.write_bytes(old + b"changed\n")
        with self.assertRaises(ValueError):
            self.replay()
        source.write_bytes(old)
        inventory = self.download / "logs" / self.inventory.name
        inventory.write_bytes(inventory.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "inventory bytes"):
            self.replay()

    def test_changed_archive_is_rejected_before_readmission(self):
        path = self.download / transport.ARCHIVE
        raw = bytearray(path.read_bytes())
        raw[len(raw) // 2] ^= 1
        path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "archive differs"):
            self.replay()

    def rewrite_archive(self, change):
        path = self.download / transport.ARCHIVE
        members = []
        with tarfile.open(path, "r:gz") as archive:
            for member in archive:
                members.append((copy.copy(member), archive.extractfile(member).read()))
        change(members)
        with tarfile.open(path, "w:gz") as archive:
            for member, raw in members:
                archive.addfile(member, io.BytesIO(raw))
        self.run.summary["retained_evidence_archive"]["archive"] = {
            **custody.identity(path), "path": str(self.output / transport.ARCHIVE)}

    def test_rehashed_archive_cannot_change_modes_or_omit_retained_elf(self):
        original = (self.download / transport.ARCHIVE).read_bytes()
        receipt = copy.deepcopy(self.run.summary["retained_evidence_archive"]["archive"])
        saved = self.compiled["result"]["preserved"]["executables"][0]["preserved"]
        name = transport.relative(self.run.summary, saved["path"])
        def mode(members):
            next(member for member, _ in members if member.name == name).mode = 0o644
        self.rewrite_archive(mode)
        with self.assertRaisesRegex(ValueError, "mode differs"):
            self.replay()
        (self.download / transport.ARCHIVE).write_bytes(original)
        self.run.summary["retained_evidence_archive"]["archive"] = receipt
        self.rewrite_archive(lambda members: members.__setitem__(slice(None),
                             [row for row in members if row[0].name != name]))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.replay()

    def test_missing_post_execution_custody_is_rejected(self):
        self.compiled["result"]["actual_ELFs_after_execution"]["current_target_verified"] = False
        with self.assertRaisesRegex(ValueError, "checked after execution"):
            self.replay()


if __name__ == "__main__":
    unittest.main()
