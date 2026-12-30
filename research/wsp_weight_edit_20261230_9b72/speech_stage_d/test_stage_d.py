"""Targeted synthetic I/O, restoration and frozen-selection checks; no checkpoints."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import types
import unittest

import capture_io
import d_model

try:
    import torch
except ImportError:
    torch = None


class SelectionTests(unittest.TestCase):
    def test_frozen_member_hashes_and_novelty_boundary(self):
        here = Path(__file__).resolve().parent
        rule_raw = (here / "HOLDOUT_RULE.declared.json").read_bytes()
        rule = json.loads(rule_raw)
        manifest = json.loads((here / "lineage_private/MANIFEST.private.json").read_bytes())
        self.assertEqual(manifest["rule_sha256"], hashlib.sha256(rule_raw).hexdigest())
        self.assertEqual(manifest["cross_project_unexposed_count"], 0)
        self.assertEqual(manifest["cross_project_exposed_count"], 3000)
        self.assertEqual(manifest["lineage_exposure_count"], 384)
        self.assertEqual(manifest["lineage_eligible_count"], 2616)
        self.assertEqual(len({r["filename"] for r in manifest["records"]}), 64)
        ranks = [r["ranking_sha256"] for r in manifest["records"]]
        self.assertEqual(ranks, sorted(ranks))
        self.assertFalse(rule["pristine_holdout"])
        for row in manifest["records"]:
            self.assertEqual(row["ranking_sha256"], hashlib.sha256((rule["selection_namespace"] + row["filename"]).encode()).hexdigest())

    def test_prepared_pcm_exact_every_row(self):
        here = Path(__file__).resolve().parent / "lineage_private"
        manifest = json.loads((here / "MANIFEST.private.json").read_bytes())
        for name, pin in manifest["files"].items():
            raw = (here / name).read_bytes()
            self.assertEqual(len(raw), pin["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), pin["sha256"])
        pcm = (here / "speech.lineage_unseen.s16le").read_bytes()
        lengths = struct.unpack("<64I", (here / "speech.lineage_unseen.valid.u32le").read_bytes())
        for index, row in enumerate(manifest["records"]):
            piece = pcm[index * 8192:(index + 1) * 8192]
            self.assertEqual(row["valid_samples"], lengths[index])
            self.assertEqual(hashlib.sha256(piece).hexdigest(), row["pcm_prefix_sha256"])
            self.assertEqual(piece[lengths[index] * 2:], bytes((4096 - lengths[index]) * 2))

    def test_selection_precedes_preparation(self):
        here = Path(__file__).resolve().parent / "lineage_private"
        before = json.loads((here / "MEMBERS.frozen.private.json").read_bytes())
        after = json.loads((here / "MANIFEST.private.json").read_bytes())
        self.assertEqual(before["files"], {})
        self.assertEqual(before["records"], after["records"])
        self.assertEqual(before["rule"], after["rule"])
        self.assertEqual(before["model_evaluations"], 0)


@unittest.skipIf(torch is None, "torch unavailable: run in original CPU environment before science")
class NativeReplayTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        torch.manual_seed(33007)
        class Predictor:
            def __init__(self):
                self.model = torch.nn.Module()
                self.model.decoder = torch.nn.Sequential(torch.nn.Linear(64, 64), torch.nn.Tanh(),
                    torch.nn.Linear(64, 4096), torch.nn.Tanh()).double().eval()
                self.model.eval()
            def forward(self, source, lengths, generation):
                return self.model.decoder(source[:, :64])
            def modules(self):
                return self.model.modules()
        self.predictor = Predictor()
        self.refs = {"speech." + name: p for name, p in self.predictor.model.named_parameters()}
        self.ids = d_model.identities(torch, self.refs)
        self.state = {n: (id(p), p._version, p.requires_grad, p.dtype, p.device) for n, p in self.refs.items()}
        self.saved = {n: self.refs[n].detach().clone() for n in d_model.EDIT_NAMES}
        self.counts = {k: 0 for k in ("parameter_edit_attempts", "parameter_edits_completed", "restore_attempts",
            "restores_completed", "predictor_attempts", "predictor_completed")}
        source = torch.randn(64, 4096, dtype=torch.float64) / 50
        self.data = {"source": source, "target": source.clone(), "lengths": torch.full((64,), 4096, dtype=torch.int64)}
        def terminal(kind, reconstruction, target, lengths):
            mask = torch.arange(4096)[None, :] < lengths[:, None]
            loss = ((reconstruction - target).square() * mask).sum(1) / lengths
            return -.25 - .5 * loss, loss
        self.modules = {"training_models": types.SimpleNamespace(terminal=terminal)}
        self.output = types.SimpleNamespace(guard=lambda: None)

    def candidate(self, k):
        scaled = {n: self.saved[n] * k for n in d_model.EDIT_NAMES}
        payload = b"".join(capture_io.tensor_bytes(torch, scaled[n]) for n in d_model.EDIT_NAMES)
        ids = {**self.ids, **{n: capture_io.tensor_identity(torch, p) for n, p in scaled.items()}}
        return payload, ids

    def test_complete_replay_install_and_restore(self):
        baseline = d_model.replay(torch, self.predictor, self.refs, self.data, "synthetic-parent", None, self.modules, self.counts, self.output)
        payload, ids = self.candidate(.125)
        d_model.install(torch, self.refs, payload, ids, self.counts)
        edited = d_model.replay(torch, self.predictor, self.refs, self.data, "synthetic-edit", baseline["h"], self.modules, self.counts, self.output)
        self.assertFalse(torch.equal(edited["reconstruction"], baseline["reconstruction"]))
        d_model.restore(torch, self.refs, self.saved, self.ids, self.state, self.counts)
        restored = d_model.replay(torch, self.predictor, self.refs, self.data, "synthetic-parent", baseline["h"], self.modules, self.counts, self.output)
        for key in ("h", "z", "y", "mse", "reconstruction"):
            self.assertEqual(capture_io.tensor_bytes(torch, restored[key]), capture_io.tensor_bytes(torch, baseline[key]))
        self.assertEqual(self.counts["predictor_completed"], 24)
        self.assertEqual(self.counts["restores_completed"], 1)

    def test_signed_zero_payload_and_silence(self):
        payload, ids = self.candidate(0.)
        self.assertIn(struct.pack("<Q", 1 << 63), [payload[i:i + 8] for i in range(0, len(payload), 8)])
        d_model.install(torch, self.refs, payload, ids, self.counts)
        actual = d_model.replay(torch, self.predictor, self.refs, self.data, "synthetic-zero", None, self.modules, self.counts, self.output)
        self.assertTrue(bool((actual["reconstruction"] == 0).all()))
        self.assertEqual(payload, b"".join(capture_io.tensor_bytes(torch, self.refs[n]) for n in d_model.EDIT_NAMES))
        d_model.restore(torch, self.refs, self.saved, self.ids, self.state, self.counts)

    def test_hash_mismatch_restores_partial_install(self):
        payload, ids = self.candidate(.25)
        ids[d_model.EDIT_NAMES[0]] = {**ids[d_model.EDIT_NAMES[0]], "sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "all selected and unselected"):
            d_model.install(torch, self.refs, payload, ids, self.counts)
        d_model.restore(torch, self.refs, self.saved, self.ids, self.state, self.counts)
        self.assertEqual(d_model.identities(torch, self.refs), self.ids)
        self.assertEqual(self.counts["parameter_edits_completed"], 0)
        self.assertEqual(self.counts["restores_completed"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
