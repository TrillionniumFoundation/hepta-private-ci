"""Synthetic full affine replacement, exclusive storage and rollback checks."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import struct
import time
import types
import unittest

import torch
import capture_io
import g_model

SYNTHETIC_FORWARD_CALLS = 0


class ReplayTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(33007)
        class Predictor:
            def __init__(self):
                self.model = torch.nn.Module()
                self.model.decoder = torch.nn.Sequential(torch.nn.Linear(64, 64), torch.nn.Tanh(),
                    torch.nn.Linear(64, 4096), torch.nn.Tanh()).double().eval()
                self.model.eval()
            def forward(self, source, lengths, generation):
                global SYNTHETIC_FORWARD_CALLS
                SYNTHETIC_FORWARD_CALLS += 1
                return self.model.decoder(source[:, :64])
            def modules(self):
                return self.model.modules()
        self.predictor = Predictor()
        self.refs = {"speech." + name: p for name, p in self.predictor.model.named_parameters()}
        self.ids = g_model.identities(torch, self.refs)
        self.state = {n: (id(p), p._version, p.requires_grad, p.dtype, p.device) for n, p in self.refs.items()}
        self.saved = {n: self.refs[n].detach().clone() for n in g_model.EDIT_NAMES}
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

    def payload(self, zero=False):
        values = {g_model.EDIT_NAMES[0]: torch.sin(torch.arange(262144, dtype=torch.float64)).reshape(4096, 64) / 512,
                  g_model.EDIT_NAMES[1]: torch.linspace(-.1, .1, 4096, dtype=torch.float64)}
        if zero:
            values = {name: torch.zeros_like(value) for name, value in values.items()}
            values[g_model.EDIT_NAMES[0]][0, 0] = -0.0
        raw = b"".join(capture_io.tensor_bytes(torch, values[name]) for name in g_model.EDIT_NAMES)
        ids = {**self.ids, **{name: capture_io.tensor_identity(torch, value) for name, value in values.items()}}
        return raw, ids

    def test_arbitrary_full_parameter_replacement_and_restore(self):
        base = g_model.replay(torch, self.predictor, self.refs, self.data, "fixture-original", None, self.modules, self.counts, self.output)
        raw, ids = self.payload()
        g_model.install(torch, self.refs, raw, ids, self.counts)
        changed = g_model.replay(torch, self.predictor, self.refs, self.data, "fixture-new", base["h"], self.modules, self.counts, self.output)
        self.assertFalse(torch.equal(changed["reconstruction"], base["reconstruction"]))
        g_model.restore(torch, self.refs, self.saved, self.ids, self.state, self.counts)
        restored = g_model.replay(torch, self.predictor, self.refs, self.data, "fixture-original", base["h"], self.modules, self.counts, self.output)
        for name in ("h", "z", "mse", "y", "reconstruction"):
            self.assertEqual(capture_io.tensor_bytes(torch, restored[name]), capture_io.tensor_bytes(torch, base[name]))
        self.assertEqual(self.counts["predictor_completed"], 24)

    def test_signed_zero_and_corrupt_payload_gate(self):
        raw, ids = self.payload(True)
        self.assertEqual(raw[:8], struct.pack("<Q", 1 << 63))
        g_model.install(torch, self.refs, raw, ids, self.counts)
        actual = g_model.replay(torch, self.predictor, self.refs, self.data, "fixture-zero", None, self.modules, self.counts, self.output)
        self.assertTrue(bool((actual["reconstruction"] == 0).all()))
        g_model.restore(torch, self.refs, self.saved, self.ids, self.state, self.counts)
        bad = struct.pack("<d", float("nan")) + raw[8:]
        with self.assertRaises(ValueError):
            g_model.install(torch, self.refs, bad, ids, self.counts)
        self.assertEqual(g_model.identities(torch, self.refs), self.ids)

    def test_identity_failure_restores_partial_install(self):
        raw, ids = self.payload()
        ids[g_model.EDIT_NAMES[0]] = {**ids[g_model.EDIT_NAMES[0]], "sha256": "0" * 64}
        with self.assertRaises(ValueError):
            g_model.install(torch, self.refs, raw, ids, self.counts)
        g_model.restore(torch, self.refs, self.saved, self.ids, self.state, self.counts)
        self.assertEqual(g_model.identities(torch, self.refs), self.ids)
        self.assertEqual(self.counts["parameter_edits_completed"], 0)

    def test_alias_rejected_before_mutation(self):
        alias = {**self.refs, "speech.unsupported_alias": self.refs[g_model.EDIT_NAMES[0]].view(-1)}
        with self.assertRaisesRegex(ValueError, "alias"):
            g_model.require_exclusive_selected_storage(torch, alias)
        self.assertEqual(g_model.identities(torch, self.refs), self.ids)
        self.assertEqual(self.counts["parameter_edit_attempts"], 0)

    def test_actual_2080_call_cap_and_hook_cleanup(self):
        self.counts["predictor_attempts"] = self.counts["predictor_completed"] = 2072
        g_model.replay(torch, self.predictor, self.refs, self.data, "fixture-last", None, self.modules, self.counts, self.output)
        self.assertEqual(self.counts["predictor_completed"], 2080)
        with self.assertRaisesRegex(ValueError, "call cap"):
            g_model.replay(torch, self.predictor, self.refs, self.data, "fixture-over", None, self.modules, self.counts, self.output)
        self.assertEqual(self.counts["predictor_completed"], 2080)
        self.assertFalse(self.predictor.model.decoder[2]._forward_hooks)
        self.assertFalse(self.predictor.model.decoder[3]._forward_hooks)


def pin(path):
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    names = ["capture_io.py", "scalar_arithmetic.py", "edit_scalar_math.py", "g_model.py", "test_head_eval.py"]
    before = [pin(here / name) for name in names]
    assert platform.python_version() == "3.12.3" and str(torch.__version__) == "2.9.1+cpu"
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    started, cpu = time.monotonic(), time.process_time()
    stream = io.StringIO()
    outcome = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ReplayTests))
    assert before == [pin(here / name) for name in names]
    result = {"schema": "hepta.head-refit.replay-synthetic-qualification.v1", "status": "PASS" if outcome.wasSuccessful() else "FAILED",
        "tests_run": outcome.testsRun, "log": stream.getvalue(), "sources": before,
        "synthetic_Predictor_calls": SYNTHETIC_FORWARD_CALLS, "real_checkpoint_loads": 0, "real_Predictor_calls": 0,
        "real_train_validation_test_lineage_external_inputs_read": False,
        "wall_seconds": time.monotonic() - started, "CPU_seconds": time.process_time() - cpu,
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "runtime": {"python": platform.python_version(), "torch": str(torch.__version__)}}
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    destination = Path(args.output)
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    assert destination.read_bytes() == raw
    print(json.dumps({"status": result["status"], "result": pin(destination), "log": result["log"]}))
    return 0 if outcome.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
