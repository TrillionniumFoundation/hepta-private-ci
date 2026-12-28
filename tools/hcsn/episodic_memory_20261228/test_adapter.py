"""Independent small-model adapter lifetime tests; Torch is required to execute."""

import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from . import memory
from .adapter import MemoryStem, load_edited
from .compile_patch import compile_patch
from ..direct_stem_20261227.program import build


class AdapterLifetimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import torch
        except ImportError as exc:
            raise unittest.SkipTest(
                "Torch unavailable; no adapter execution claimed"
            ) from exc
        torch.set_num_threads(2)
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        build("smoke", root / "parent", chunk_mib=1)
        compile_patch(root / "parent", root / "patch")
        cls.model, cls.loaded = load_edited(root / "parent", root / "patch")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.bank = memory.empty()
        self.frontiers = {}
        self.keys = np.eye(32, dtype="<f4")
        self.values = (
            np.random.default_rng(8223).uniform(-0.7, 0.7, (4, 32)).astype("<f4")
        )
        self.consumer = MemoryStem(self.model, self.loaded)

    def add(self, index, *, expires_at=None):
        source = f"source-{index}"
        frontier = {
            "source_revision": 1,
            "source_digest": hashlib.sha256(self.values[index].tobytes()).hexdigest(),
        }
        self.frontiers[source] = frontier
        self.bank, _ = memory.put(
            self.bank,
            memory_id=str(index),
            scope_id="alpha",
            key32=self.keys[index],
            value32=self.values[index],
            source_id=source,
            **frontier,
            expires_at=expires_at,
            expected_generation=self.bank.generation,
            expected_digest=self.bank.digest,
        )

    def consume(self, indices, *, now=10, state=None, scope="alpha", frontiers=None):
        return self.consumer.consume(
            self.bank,
            self.keys[indices],
            scope_id=scope,
            now=now,
            state=state,
            source_frontiers=self.frontiers if frontiers is None else frontiers,
        )

    def test_unconsumed_expired_record_does_not_poison_valid_state(self):
        self.add(0, expires_at=5)
        self.add(1)
        first = self.consume([1], now=10)
        self.assertEqual(first["status"], "Hit")
        second = self.consume([1], now=11, state=first["state"])
        self.assertEqual(second["status"], "Hit")
        np.testing.assert_array_equal(second["exact_value32"], self.values[[1]])

    def test_consumed_record_expiry_refuses_continuation_before_forward(self):
        self.add(0, expires_at=15)
        first = self.consume([0], now=10)
        saved = [[tensor.clone() for tensor in pair] for pair in first["state"].tensors]
        with patch(
            __package__ + ".adapter.forward_checked",
            side_effect=AssertionError("forward called"),
        ):
            with self.assertRaises(ValueError):
                self.consume([0], now=15, state=first["state"])
        for original, retained in zip(saved, first["state"].tensors):
            for expected, actual in zip(original, retained):
                np.testing.assert_array_equal(
                    actual.cpu().numpy(), expected.cpu().numpy()
                )

    def test_bank_scope_frontier_and_time_changes_refuse_old_state(self):
        self.add(0)
        original_bank = self.bank
        first = self.consume([0])
        changed_frontier = {
            "source-0": {**self.frontiers["source-0"], "source_revision": 2}
        }
        with patch(
            __package__ + ".adapter.forward_checked",
            side_effect=AssertionError("forward called"),
        ):
            for kwargs in (
                {"scope": "beta"},
                {"frontiers": changed_frontier},
                {"now": 9},
            ):
                with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                    self.consume([0], state=first["state"], **kwargs)
            self.add(1)
            with self.assertRaises(ValueError):
                self.consume([0], state=first["state"])
        self.bank = original_bank
        stale = self.consume([0], frontiers=changed_frontier)
        self.assertEqual(stale["status"], "Rejected")
        self.assertEqual(stale["forward_calls"], 0)

    def test_rejected_whole_batch_keeps_state_and_does_no_forward(self):
        self.add(0)
        first = self.consume([0])
        with patch(
            __package__ + ".adapter.forward_checked",
            side_effect=AssertionError("forward called"),
        ):
            result = self.consume([0, 2], state=first["state"])
        self.assertEqual(result["status"], "Rejected")
        self.assertEqual(result["forward_calls"], 0)
        self.assertIs(result["state"], first["state"])

    def test_same_event_history_streaming_and_cell_numeric_shape(self):
        for index in range(4):
            self.add(index)
        whole = self.consume([0, 1, 2, 3])
        prefix = self.consume([0, 1])
        suffix = self.consume([2, 3], state=prefix["state"])
        streamed = np.concatenate(
            (prefix["decoded_value32"], suffix["decoded_value32"])
        )
        np.testing.assert_allclose(
            streamed, whole["decoded_value32"], atol=1e-4, rtol=0
        )
        for field in ("drive_q24", "prediction_q24"):
            self.assertEqual(whole[field].shape, (4, 32))
            self.assertEqual(whole[field].dtype, np.int64)
            self.assertTrue(np.all(np.abs(whole[field]) <= 8 * (1 << 24)))
        np.testing.assert_array_equal(whole["exact_value32"], self.values)


if __name__ == "__main__":
    unittest.main(verbosity=2)
