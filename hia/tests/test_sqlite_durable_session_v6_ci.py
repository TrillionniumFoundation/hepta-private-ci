"""File-backed controls for the original V6 CI evidence boundary."""
import copy
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unittest

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
import sqlite_durable_session_v6_ci as M


class EvidenceBoundary(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.repo = self.root / "current"
        self.package = self.root / "retained"
        self.original_repo = Path("/recorded/v6/source")
        self.origin = Path("/recorded/v6/output/package")
        self.package.mkdir()
        for path in (HIA / "sqlite_durable_session_v6").rglob("*"):
            if path.is_file():
                target = self.repo / "hia/sqlite_durable_session_v6" / path.relative_to(HIA / "sqlite_durable_session_v6")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
        names = ["hia/" + name for name in M.F.HELPERS]
        names += ["codex-rs/Cargo.lock", "hia/sqlite_durable_session_v6.package_contract.json"]
        for name in names:
            source = HIA.parent / name
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        self.bridge = self.package / "pic/artifacts/libhepta_sqlite_durable_session.so"
        self.artifacts = self.package / "pic/rust-artifact-inputs.json"
        M.P.put(self.bridge, b"fixture-only: not an ELF image\n", mode=0o755)
        M.P.put(self.artifacts, b"{}\n")
        inputs = {}
        for current, original in ((self.repo, self.original_repo), (self.package, self.origin)):
            for name, row in M.P.inventory(current).items():
                key = str(original / name)
                inputs[key] = {**row, "path": key}
        self.binding = {"schema": M.K.SCHEMA, "target": M.TARGET, "package": str(self.origin),
                        "input_count": len(inputs), "input_identities": inputs,
                        "source_manifest": inputs[str(self.original_repo / "hia/sqlite_durable_session_v6/source-manifest.json")],
                        "bridge": inputs[str(self.origin / self.bridge.relative_to(self.package))],
                        "artifact_manifest": inputs[str(self.origin / self.artifacts.relative_to(self.package))],
                        "rust_consumer_qualified": False, "production_writer_migrated": False}

    def check_binding(self, binding=None):
        return M.replay_binding(self.repo, self.package, self.origin, self.original_repo,
                                self.binding if binding is None else binding)

    def test_transport_checks_original_read_set_without_claiming_live_elf(self):
        self.assertEqual(self.check_binding(), self.bridge)
        self.assertFalse(self.binding["rust_consumer_qualified"])

    def test_missing_input_cannot_hide_behind_repaired_count(self):
        value = copy.deepcopy(self.binding)
        del value["input_identities"][str(self.original_repo / "hia/cargo_sqlite_durable_session_v6.rs")]
        value["input_count"] -= 1
        with self.assertRaisesRegex(ValueError, "input inventory is not complete"):
            self.check_binding(value)

    def test_missing_package_member_is_not_a_valid_smaller_inventory(self):
        self.bridge.unlink()
        with self.assertRaisesRegex(ValueError, "input inventory is not complete"):
            self.check_binding()

    def test_changed_current_helper_is_rejected(self):
        path = self.repo / "hia/cargo_sqlite_durable_session_v6.rs"
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "bytes or mode differ"):
            self.check_binding()

    def test_changed_retained_mode_is_rejected(self):
        self.bridge.chmod(stat.S_IMODE(self.bridge.stat().st_mode) ^ stat.S_IXUSR)
        with self.assertRaisesRegex(ValueError, "bytes or mode differ"):
            self.check_binding()

    def test_input_key_cannot_relabel_a_different_original_role(self):
        value = copy.deepcopy(self.binding)
        key = str(self.origin / self.bridge.relative_to(self.package))
        value["input_identities"][key]["path"] = str(self.origin / "different.so")
        with self.assertRaisesRegex(ValueError, "identity key differs"):
            self.check_binding(value)

    def test_retained_path_cannot_escape_its_original_role(self):
        value = {**M.P.regular(self.bridge), "path": str(self.origin / "../outside")}
        with self.assertRaises(ValueError):
            M.retained_identity(self.package, self.origin, value)

    def stage(self):
        output = self.root / "stage-output"
        name = M.STAGES[0]
        path = output / "reports" / (name + ".json")
        value = {"schema": M.SCHEMA, "stage": name, "status": "passed", "checks": 1,
                 "rust_consumer_qualified": False, "production_writer_migrated": False}
        identity = M.P.save(path, value)
        row = {"name": name, "status": "passed", "result": {
            "report": "/original/reports/" + name + ".json", "sha256": identity["sha256"], "checks": 1}}
        return output, path, {"output_root": "/original", "stages": [row]}

    def test_original_stage_report_must_match_actual_bytes(self):
        output, path, summary = self.stage()
        M.read_stage(output, summary, M.STAGES[0])
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "stage report differs"):
            M.read_stage(output, summary, M.STAGES[0])

    def test_duplicate_stage_cannot_replace_required_input(self):
        output, _, summary = self.stage()
        summary["stages"].append(copy.deepcopy(summary["stages"][0]))
        with self.assertRaisesRegex(ValueError, "prerequisite did not pass"):
            M.read_stage(output, summary, M.STAGES[0])

    def test_failed_stage_cannot_borrow_a_successful_report(self):
        output, _, summary = self.stage()
        summary["stages"][0]["status"] = "failed"
        with self.assertRaisesRegex(ValueError, "prerequisite did not pass"):
            M.read_stage(output, summary, M.STAGES[0])


if __name__ == "__main__":
    unittest.main()
