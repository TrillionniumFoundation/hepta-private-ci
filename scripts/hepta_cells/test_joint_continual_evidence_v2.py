"""Data-release, immutable artifact and seed-denominator checks for v2."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from .joint_continual_evidence_v2 import PanelArchive, aggregate, seal_fit, verify_fit
from .joint_continual_selection_v2 import POLICIES
from .joint_continual_support import panel


class EvidenceV2Tests(unittest.TestCase):
    def setUp(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "research/seven_cell_audit_20261219/joint_continual_protocol_v2.json"
        )
        self.p = json.loads(path.read_text())

    def test_saved_panel_reuses_exact_arrays_and_rejects_mutation(self):
        data = panel(self.p, 103, 1, 0, 0, "train", 2, clock=2)
        with tempfile.TemporaryDirectory() as directory:
            archive = PanelArchive(Path(directory) / "panels", self.p, "fit")
            first = archive.retain("train-0", data, logical_tick=2, arm="joint")
            self.assertEqual(
                first,
                archive.retain("train-0", data, logical_tick=2, arm="enumeration"),
            )
            with np.load(archive.root / "train-0.npz", allow_pickle=False) as saved:
                for key in ("episodes", "features", "labels"):
                    np.testing.assert_array_equal(saved[key], data[key])
            changed = dict(data, labels=1 - data["labels"])
            with self.assertRaisesRegex(ValueError, "changed"):
                archive.retain("train-0", changed, logical_tick=2, arm="joint")
            with self.assertRaisesRegex(ValueError, "incomplete"):
                archive.finish(["train-0", "train-1"])
            archive.finish(["train-0"])

    def test_early_feedback_and_postseal_marker_are_rejected_before_write(self):
        data = panel(self.p, 103, 1, 0, 0, "train", 2, clock=2)
        with tempfile.TemporaryDirectory() as directory:
            archive = PanelArchive(Path(directory) / "fit", self.p, "fit")
            with self.assertRaisesRegex(ValueError, "deadline"):
                archive.retain("early", data, logical_tick=1, arm="joint")
            self.assertEqual(list(archive.root.iterdir()), [])
            after = PanelArchive(Path(directory) / "post", self.p, "postseal")
            with self.assertRaisesRegex(ValueError, "seal"):
                after.retain("late", data, logical_tick=2, arm="scoring-only")
            self.assertEqual(list(after.root.iterdir()), [])

    def test_fit_seal_detects_changed_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "receipt.json").write_text('{"steps":8}\n')
            case = dict(root=root, fit_evidence_sha256=seal_fit(root))
            verify_fit(case)
            (root / "receipt.json").write_text('{"steps":9}\n')
            with self.assertRaisesRegex(ValueError, "differs"):
                verify_fit(case)

    def test_three_correlations_are_one_seed_unit_and_cases_must_be_complete(self):
        seeds, correlations = [103, 104], [0, 1, 2]
        reports = [
            dict(
                seed=seed,
                correlation=self.p["correlations"][rho],
                arms={
                    arm: dict(primary_nll=float(rho + j))
                    for j, arm in enumerate(POLICIES)
                },
            )
            for seed in seeds
            for rho in correlations
        ]
        summary = aggregate(reports, seeds, correlations, self.p)
        self.assertEqual(len(summary), 2)
        self.assertEqual(
            [row["joint_minus_enumeration"] for row in summary], [-1.0, -1.0]
        )
        for broken in (
            reports[:-1],
            reports + [reports[0]],
            reports[:-1] + [reports[0]],
        ):
            with self.assertRaisesRegex(ValueError, "case set"):
                aggregate(broken, seeds, correlations, self.p)


if __name__ == "__main__":
    unittest.main()
