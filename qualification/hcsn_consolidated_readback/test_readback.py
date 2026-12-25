"""Mutation controls for the consumed original readback; no dynamics are run."""

import json
from pathlib import Path
import shutil
import tempfile
import unittest

from qualification.hcsn_consolidated_readback import readback


class ConsumedReadbackControls(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name) / "repo"
        self.snapshot = Path(self.directory.name) / "snapshot"
        self.snapshot.mkdir()
        manifest = readback.load_manifest(readback.ROOT)
        self.manifest = manifest
        self.storage_reader, self.storage_index, self.retained = readback.load_snapshot_storage(
            readback.ROOT, manifest
        )
        for row in manifest["files"]:
            raw = readback.read_snapshot_source(
                readback.ROOT, row, self.storage_reader, self.storage_index, self.retained
            )
            target = self.root / row["source"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        sources = set(readback.CURRENT_WORKFLOWS)
        sources.add(readback.CURRENT_REQUEST)
        sources.add("qualification/hcsn_consolidated_readback/SNAPSHOT.json")
        sources.add(readback.RETAINED_MANIFEST)
        sources.add(readback.STORAGE_READER)
        sources.update(self.storage_reader.INDEX_SHA256)
        sources.update(self.retained.values())
        for row in manifest["files"]:
            name = row["source"]
            if name not in self.retained and name in self.storage_index:
                current = readback.read_regular(readback.ROOT, name)
                if readback.digest(current) != row["sha256"]:
                    sources.add(self.storage_index[name]["stored_path"])
        for relative in sources:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(readback.ROOT / relative, target)

    def reject_changed_bytes(self, relative):
        target = self.root / relative
        raw = bytearray(target.read_bytes())
        self.assertTrue(raw)
        raw[len(raw) // 2] ^= 1
        target.write_bytes(raw)
        with self.assertRaises(ValueError):
            readback.prepare_snapshot(self.root, self.snapshot)

    def test_exact_snapshot_keeps_live_successor_and_originals_separate(self):
        before = (self.root / readback.CURRENT_REQUEST).read_bytes()
        manifest = readback.prepare_snapshot(self.root, self.snapshot)
        readback.verify_unchanged_snapshot(self.snapshot, manifest)
        self.assertEqual((self.root / readback.CURRENT_REQUEST).read_bytes(), before)
        self.assertEqual(readback.digest(before), readback.CURRENT_REQUEST_SHA256)
        self.assertEqual(
            readback.digest((self.snapshot / readback.CURRENT_REQUEST).read_bytes()),
            "0db12c26ccf722406f62542e35d34982122986f077dc5a3f0806b2e89e10d23b",
        )
        for relative in readback.CURRENT_WORKFLOWS:
            self.assertNotEqual(
                (self.root / relative).read_bytes(),
                (self.snapshot / relative).read_bytes(),
            )

    def test_consumed_admission_changed_key_rejects(self):
        self.reject_changed_bytes(
            "qualification/hcsn_currentstate_n256_firststep_dense_oracle_hosted/evidence/attempt001-20261119/originals/ADMISSION.json"
        )

    def test_original_red_cannot_be_promoted(self):
        path = (
            self.root
            / "qualification/hcsn_currentstate_n256_warm1_sparse/evidence/attempt001-20261119/originals/TERMINAL.json"
        )
        record = json.loads(path.read_text())
        self.assertEqual(record["original_bitwise_gate"], "RED")
        record["original_bitwise_gate"] = "PASS"
        path.write_text(json.dumps(record))
        with self.assertRaises(ValueError):
            readback.prepare_snapshot(self.root, self.snapshot)

    def test_result_archive_corruption_rejects(self):
        self.reject_changed_bytes(
            "qualification/hcsn_currentstate_n256_warm1_sparse/evidence/attempt001-20261119/artifact-14501927547.zip"
        )

    def test_current_request_cannot_roll_back_to_original(self):
        archived = (
            self.root
            / "qualification/hcsn_consolidated_readback/originals/terminal-publication-REQUEST.json"
        )
        shutil.copyfile(archived, self.root / readback.CURRENT_REQUEST)
        with self.assertRaisesRegex(
            ValueError, "current coupling repair request drift"
        ):
            readback.prepare_snapshot(self.root, self.snapshot)

    def test_original_workflow_bytes_cannot_be_rebased(self):
        self.reject_changed_bytes(
            "qualification/hcsn_consolidated_readback/originals/hcsn-currentstate-n256-warm1-sparse.yml"
        )

    def test_current_workflow_cannot_reenable_launcher(self):
        path = (
            self.root
            / ".github/workflows/hcsn-currentstate-n256-firststep-dense-oracle-hosted.yml"
        )
        with path.open("a") as output:
            output.write(
                "\n      - run: python -m qualification.hcsn_currentstate_n256_firststep_dense_oracle_hosted.launcher\n"
            )
        with self.assertRaisesRegex(ValueError, "current readback workflow drift"):
            readback.prepare_snapshot(self.root, self.snapshot)

    def test_original_source_freeze_drift_rejects(self):
        self.reject_changed_bytes(
            "qualification/hcsn_currentstate_n256_warm1_sparse/FREEZE.json"
        )

    def test_recorded_source_head_drift_rejects(self):
        self.reject_changed_bytes(
            "qualification/hcsn_currentstate_n256_warm1_sparse/evidence/attempt001-20261119/HOSTED_IDENTITY.json"
        )

    def test_new_manifest_cannot_bless_changed_bytes(self):
        self.reject_changed_bytes(
            "qualification/hcsn_consolidated_readback/SNAPSHOT.json"
        )

    def test_source_link_rejects(self):
        path = self.root / readback.CURRENT_REQUEST
        raw = path.read_bytes()
        external = Path(self.directory.name) / "external.json"
        external.write_bytes(raw)
        path.unlink()
        path.symlink_to(external)
        with self.assertRaisesRegex(ValueError, "source link"):
            readback.prepare_snapshot(self.root, self.snapshot)

    def test_relaunched_output_rejects(self):
        manifest = readback.prepare_snapshot(self.root, self.snapshot)
        (self.snapshot / "RUN_OUTPUT").mkdir()
        with self.assertRaisesRegex(ValueError, "consumed execution was relaunched"):
            readback.verify_unchanged_snapshot(self.snapshot, manifest)

    def test_retained_sources_work_without_live_original_paths(self):
        for name in self.retained:
            (self.root / name).unlink()
        manifest = readback.prepare_snapshot(self.root, self.snapshot)
        readback.verify_unchanged_snapshot(self.snapshot, manifest)
        self.assertEqual(len(manifest["files"]), 190)

    def test_retained_member_drift_rejects_even_with_exact_live_original(self):
        name = next(
            row["source"] for row in self.manifest["files"]
            if row["source"] in self.retained and row["bytes"] > 0
        )
        self.reject_changed_bytes(self.retained[name])

    def test_retained_inventory_cannot_bless_changed_bytes(self):
        self.reject_changed_bytes(readback.RETAINED_MANIFEST)

    def test_registered_container_corruption_rejects(self):
        row = next(
            row for row in self.manifest["files"]
            if row["source"] not in self.retained
            and row["source"] in self.storage_index
            and readback.digest(readback.read_regular(readback.ROOT, row["source"]))
            != row["sha256"]
        )
        name = row["source"]
        shutil.copyfile(readback.ROOT / name, self.root / name)
        self.reject_changed_bytes(self.storage_index[name]["stored_path"])

    def test_retained_member_link_rejects(self):
        relative = next(iter(self.retained.values()))
        target = self.root / relative
        external = Path(self.directory.name) / "external-retained"
        external.write_bytes(target.read_bytes())
        target.unlink()
        target.symlink_to(external)
        with self.assertRaisesRegex(ValueError, "source link"):
            readback.prepare_snapshot(self.root, self.snapshot)



if __name__ == "__main__":
    unittest.main()
