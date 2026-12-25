"""Exact resume and atomic rejection checks for the frozen CPU Torch bundle."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from selected_state import (compare_checkpoints, named_parameters, optimizer_contract,
                            restore_checkpoint, save_checkpoint)
from selected_train import initialization, load_inputs, update


class SelectedStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        cls.data, cls.generator_arrays, cls.actor_arrays = load_inputs(Path(__file__).parent)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory, self.seed = Path(temporary.name), 8173
        self.batches = np.random.default_rng(self.seed).integers(
            0, len(self.data["x"]), size=(3, 4), dtype=np.int64)
        self.source = self.fresh(self.seed, 2)
        self.checkpoint = self.directory / "saved.npz"
        save_checkpoint(self.checkpoint, *self.source, self.batches, 2, self.seed)
        with np.load(self.checkpoint, allow_pickle=False) as source:
            self.arrays = {name: source[name].copy() for name in source.files}

    def fresh(self, seed, steps=0):
        state = initialization(self.generator_arrays, self.actor_arrays, seed)
        for indices in self.batches[:steps]:
            update(*state, self.data, indices, "selected")
        return state

    def snapshot(self, state):
        model, critic, optimizer, sampling = state
        parameters = named_parameters(model, critic)
        tensors = {"parameter::" + name: value.detach().clone() for name, value in parameters.items()}
        for name, parameter in parameters.items():
            tensors.update({field + "::" + name: value.detach().clone()
                            for field, value in optimizer.state.get(parameter, {}).items()})
        tensors.update({"buffer::" + name: value.detach().clone() for name, value in model.named_buffers()})
        tensors["sampling"] = sampling.get_state().clone()
        return tensors

    def assert_snapshots_equal(self, actual, expected):
        self.assertEqual(actual.keys(), expected.keys())
        for name in expected:
            torch.testing.assert_close(actual[name], expected[name], rtol=0, atol=0, msg=name)

    def corrupt(self, key, value):
        arrays = dict(self.arrays)
        arrays[key] = value
        path = self.directory / "corrupt.npz"
        np.savez_compressed(path, **arrays)
        return path

    def assert_rejected_without_mutation(self, path, target=None):
        target = self.fresh(self.seed + 1, 1) if target is None else target
        with torch.no_grad():
            next(target[0].parameters()).add_(0.125)
        before = self.snapshot(target)
        contract = optimizer_contract(target[2], named_parameters(*target[:2]))
        with self.assertRaises((ValueError, RuntimeError)):
            restore_checkpoint(path, *target)
        self.assert_snapshots_equal(self.snapshot(target), before)
        self.assertEqual(optimizer_contract(target[2], named_parameters(*target[:2])), contract)

    def test_round_trip_restores_parameters_adam_batches_metadata_and_rng(self):
        restored = self.fresh(self.seed + 1)
        metadata, batches = restore_checkpoint(self.checkpoint, *restored)
        self.assertEqual(metadata, json.loads(self.arrays["metadata"].tobytes()))
        np.testing.assert_array_equal(batches, self.batches)
        self.assertEqual(batches.dtype, np.dtype(np.int64))
        self.assert_snapshots_equal(self.snapshot(restored), self.snapshot(self.source))
        for name, value in self.arrays.items():
            if name.startswith(("parameter::", "exp_avg::", "exp_avg_sq::")):
                self.assertEqual(value.dtype, np.dtype(np.float64))
            elif name.startswith("step::"):
                self.assertEqual(value.dtype, np.dtype(np.float32))
                self.assertEqual(value.item(), 2)

    def test_resumed_next_update_matches_paths_and_every_final_checkpoint_array(self):
        restored = self.fresh(self.seed + 1)
        metadata, batches = restore_checkpoint(self.checkpoint, *restored)
        original_row = update(*self.source, self.data, self.batches[2], "selected")
        restored_row = update(*restored, self.data, batches[metadata["step"]], "selected")
        comparable = [{key: value for key, value in row.items() if not key.endswith("_ns")}
                      for row in (original_row, restored_row)]
        self.assertEqual(comparable[0], comparable[1])
        self.assert_snapshots_equal(self.snapshot(restored), self.snapshot(self.source))
        original_path, restored_path = self.directory / "continuous.npz", self.directory / "resumed.npz"
        save_checkpoint(original_path, *self.source, self.batches, 3, self.seed)
        save_checkpoint(restored_path, *restored, batches, metadata["step"] + 1, metadata["seed"])
        self.assertTrue(compare_checkpoints(original_path, restored_path, tolerance=0.0)["passed"])
        with np.load(original_path, allow_pickle=False) as original, np.load(restored_path, allow_pickle=False) as resumed:
            self.assertEqual(set(original.files), set(resumed.files))
            for name in original.files:
                self.assertEqual(original[name].dtype, resumed[name].dtype)
                np.testing.assert_array_equal(original[name], resumed[name], err_msg=name)

    def test_changed_buffer_value_shape_dtype_or_hyperparameter_rejects_atomically(self):
        for change in ("value", "shape", "dtype", "learning_rate"):
            with self.subTest(change=change):
                target = self.fresh(self.seed + 1, 1)
                if change == "learning_rate":
                    target[2].param_groups[-1]["lr"] *= 2
                else:
                    name, buffer = next((name, value) for name, value in target[0].named_buffers()
                                        if value.is_floating_point() and value.numel())
                    replacement = buffer + 1 if change == "value" else buffer.unsqueeze(0)
                    if change == "dtype":
                        replacement = buffer.float() if buffer.dtype != torch.float32 else buffer.double()
                    owner_name, _, attribute = name.rpartition(".")
                    owner = target[0].get_submodule(owner_name) if owner_name else target[0]
                    setattr(owner, attribute, replacement)
                self.assert_rejected_without_mutation(self.checkpoint, target)

    def test_late_parameter_moment_and_adam_clock_corruption_rejects_atomically(self):
        last_name = next(reversed(named_parameters(*self.source[:2])))
        for field in ("parameter", "exp_avg", "exp_avg_sq", "step"):
            with self.subTest(field=field):
                key = field + "::" + last_name
                dtype = np.float64 if field == "step" else np.float32
                self.assert_rejected_without_mutation(self.corrupt(key, self.arrays[key].astype(dtype)))
        self.assert_rejected_without_mutation(
            self.corrupt("step::" + last_name, np.array(1, dtype=np.float32)))

    def test_rng_dtype_shape_and_invalid_uint8_state_reject_before_any_copy(self):
        sampling = self.arrays["sampling"]
        for invalid in (sampling.astype(np.int64), sampling[None, :], sampling[:1]):
            with self.subTest(dtype=invalid.dtype, shape=invalid.shape):
                self.assert_rejected_without_mutation(self.corrupt("sampling", invalid))

    def test_batch_schedule_and_strict_integer_metadata_reject_atomically(self):
        invalid_batches = (self.batches.astype(np.int32), self.batches.astype(np.float64),
                           self.batches.reshape(-1), -np.ones_like(self.batches))
        for batches in invalid_batches:
            with self.subTest(dtype=batches.dtype, shape=batches.shape):
                self.assert_rejected_without_mutation(self.corrupt("batches", batches))
        for key, value in (("step", True), ("seed", False), ("step", 2.0),
                           ("seed", float(self.seed)), ("step", -1), ("step", len(self.batches) + 1)):
            with self.subTest(key=key, value=value):
                metadata = json.loads(self.arrays["metadata"].tobytes())
                metadata[key] = value
                encoded = np.frombuffer(json.dumps(metadata, sort_keys=True).encode(), dtype=np.uint8)
                self.assert_rejected_without_mutation(self.corrupt("metadata", encoded))


if __name__ == "__main__":
    unittest.main()
