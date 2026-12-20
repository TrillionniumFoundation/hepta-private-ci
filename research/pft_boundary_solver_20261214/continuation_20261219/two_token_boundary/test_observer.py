"""Torch-free mocks inspect actual observer arguments, accounting and state guard."""
from contextlib import nullcontext
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from boundary_io import Writer
from boundary_observer import CandidateGuard, Observer

HERE = Path(__file__).resolve().parent


class Tensor:
    def __init__(self, data):
        self.data = np.asarray(data)
        self.device = SimpleNamespace(type="cpu")
        self.requires_grad, self.grad = False, None

    def __getitem__(self, item):
        return Tensor(self.data[item])

    def unsqueeze(self, axis):
        return Tensor(np.expand_dims(self.data, axis))

    def detach(self):
        return self

    def cpu(self):
        return self

    def contiguous(self):
        return self

    def numpy(self):
        return self.data


def fake_torch(preparation_failure=False):
    def ones_like(value):
        if preparation_failure:
            raise RuntimeError("injected mask preparation failure")
        return Tensor(np.ones_like(value.data))
    return SimpleNamespace(from_numpy=Tensor, arange=lambda n, dtype: Tensor(np.arange(n, dtype=dtype)),
                           long=np.int64, ones_like=ones_like, inference_mode=nullcontext)


class ObserverTests(unittest.TestCase):
    def test_actual_call_explicit_prefix_mask_positions_and_full_vocabulary_shape(self):
        captured = []
        def model(**kwargs):
            captured.append(kwargs)
            return SimpleNamespace(hidden_states=[Tensor(np.ones((1, 129, 128), dtype=np.float32))],
                                   logits=Tensor(np.zeros((1, 1, 50304), dtype=np.float32)))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            writer = Writer(root, root, 1024**2, 1024**2)
            p = json.loads((HERE / "PROTOCOL.json").read_text())
            observer = Observer(model, p, writer)
            x = np.zeros((1, 129), dtype=np.int64)
            x[0, -1] = 285
            with patch.dict(sys.modules, {"torch": fake_torch()}):
                observed = observer.observe(x, "parent_prefix_2")
            self.assertEqual(observed["logits"].shape, (1, 50304))
            arguments = captured[0]
            np.testing.assert_array_equal(arguments["input_ids"].data, x)
            np.testing.assert_array_equal(arguments["attention_mask"].data, np.ones_like(x))
            np.testing.assert_array_equal(arguments["position_ids"].data, np.arange(129)[None, :])
            np.testing.assert_array_equal(arguments["cache_position"].data, np.arange(129))
            self.assertEqual({key: arguments[key] for key in
                ("past_key_values", "use_cache", "output_hidden_states", "logits_to_keep", "return_dict")},
                {"past_key_values": None, "use_cache": False, "output_hidden_states": True,
                 "logits_to_keep": 1, "return_dict": True})
            self.assertEqual((observer.counts["calls_completed"], observer.counts["model_invocations_started"],
                              observer.counts["model_invocations_returned"], observer.counts["input_token_visits_completed"]),
                             (1, 1, 1, 129))

    def test_preparation_and_model_failure_have_different_actual_invocation_counts(self):
        for preparation in (True, False):
            with self.subTest(preparation=preparation), tempfile.TemporaryDirectory() as directory:
                def fail(**_kwargs):
                    raise RuntimeError("injected model failure")
                root = Path(directory)
                observer = Observer(fail, {"maximum_normal_forwards": 6}, Writer(root, root, 1024**2, 1024**2))
                with patch.dict(sys.modules, {"torch": fake_torch(preparation)}), self.assertRaises(RuntimeError):
                    observer.observe(np.zeros((1, 128), dtype=np.int64), "candidate_greedy_1")
                self.assertEqual((observer.counts["calls_started"], observer.counts["calls_completed"],
                                  observer.counts["model_invocations_started"], observer.counts["model_invocations_returned"]),
                                 (1, 0, 0 if preparation else 1, 0))
                receipt = json.loads((root / "FORWARD_01_FINISHED.json").read_text())
                self.assertFalse(receipt["record"]["completed"])

    def test_guard_checks_unchanged_words_buffers_and_metadata(self):
        head = Tensor(np.zeros((300, 3), dtype=np.float32))
        other = Tensor(np.zeros(2, dtype=np.float32))
        buffer = Tensor(np.ones(2, dtype=np.float32))
        parameters, buffers = {"embed_out.weight": head, "other": other}, {"inv_freq": buffer}
        module = SimpleNamespace(training=False)
        model = SimpleNamespace(named_parameters=lambda: parameters.items(), named_buffers=lambda: buffers.items())
        saved = {"parameter": {key: value.data.copy() for key, value in parameters.items()},
                 "buffer": {key: value.data.copy() for key, value in buffers.items()}}
        identity = SimpleNamespace(model=model, parameters=parameters, buffers=buffers, saved=saved,
                                   flags={name: False for name in parameters}, modes=[(module, False)],
                                   state_sha=lambda: "mock-sha")
        classes = np.asarray([0, 285])
        head.data[classes] = 1
        expected = head.data[classes].copy()
        guard = CandidateGuard(identity)
        words = SimpleNamespace(numpy_words=lambda value: value.data.copy())
        with patch.dict(sys.modules, {"parameter_identity": words}):
            self.assertTrue(guard.check(classes, expected, "valid")["verified"])
            other.data[0] = -0.0
            with self.assertRaisesRegex(ValueError, "immutable"):
                guard.check(classes, expected, "signed_zero_change")
            other.data[0] = 0.0
            buffer.data[0] = 2
            with self.assertRaisesRegex(ValueError, "immutable"):
                guard.check(classes, expected, "buffer_change")
            buffer.data[0] = 1
            other.grad = object()
            with self.assertRaisesRegex(ValueError, "gradient"):
                guard.check(classes, expected, "grad_change")


if __name__ == "__main__":
    unittest.main()
