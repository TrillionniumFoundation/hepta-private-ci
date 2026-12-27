"""Mock tensor tests for restoration and all-parameter autograd invocation."""

from contextlib import nullcontext
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from full_parameter_probe import full_jacobian
from parameter_identity import FullParameterIdentity


class FakeTensor:
    def __init__(self, array, requires_grad=False):
        self.array = np.array(array, copy=True)
        self.requires_grad = requires_grad
        self.grad = None
        self.device = SimpleNamespace(type="cpu")
        self.is_sparse = False

    @property
    def dtype(self):
        return self.array.dtype

    @property
    def shape(self):
        return self.array.shape

    def numel(self):
        return self.array.size

    def detach(self):
        return self

    def cpu(self):
        return self

    def contiguous(self):
        return self

    def numpy(self):
        return self.array

    def requires_grad_(self, value):
        self.requires_grad = value
        return self

    def copy_(self, source):
        self.array[...] = source.array
        return self

    def untyped_storage(self):
        return SimpleNamespace(data_ptr=lambda: self.array.__array_interface__["data"][0])


class FakeModel:
    def __init__(self):
        self.params = {"backbone.weight": FakeTensor(np.array([0.25, -0.5], dtype=np.float32)),
                       "embed_out.weight": FakeTensor(np.array([0.125], dtype=np.float32))}
        self.bufs = {"position_index": FakeTensor(np.arange(4, dtype=np.int64)),
                     "rotary.inv_freq": FakeTensor(np.array([1.0, 0.125], dtype=np.float32))}
        self.training = False
        self.child = SimpleNamespace(training=False)
        self.alias = False

    def named_parameters(self, remove_duplicate=True):
        entries = list(self.params.items())
        if self.alias and not remove_duplicate:
            entries.append(("alias.backbone", self.params["backbone.weight"]))
        return iter(entries)

    def named_buffers(self, remove_duplicate=True):
        return iter(self.bufs.items())

    def modules(self):
        return iter([self, self.child])


def fake_torch():
    return SimpleNamespace(no_grad=nullcontext, from_numpy=FakeTensor,
                           float32=np.dtype("float32"))


class FullParameterStateTest(unittest.TestCase):
    def setUp(self):
        self.backend = fake_torch()
        self.scope = patch.dict(sys.modules, {"torch": self.backend})
        self.scope.start()
        self.addCleanup(self.scope.stop)

    def test_install_exception_restores_parameters_buffers_and_metadata(self):
        model = FakeModel()
        model.alias = True
        identity = FullParameterIdentity(model)
        original = identity.parent_sha
        blocks = {"backbone.weight": np.array([[1.0, 2.0], [3.0, 4.0]]),
                  "embed_out.weight": np.array([[5.0], [6.0]])}
        with self.assertRaisesRegex(RuntimeError, "forced forward failure"):
            with identity.install(blocks, np.array([0.01, -0.02]), "synthetic") as record:
                self.assertGreater(record["summary"]["backbone_changed_storage_words"], 0)
                self.assertGreater(record["summary"]["head_changed_storage_words"], 0)
                model.bufs["position_index"].array[:] += 17
                model.bufs["rotary.inv_freq"].array[:] *= 2
                identity.enable_all_parameter_gradients()
                model.child.training = True
                raise RuntimeError("forced forward failure")
        self.assertTrue(identity.check_parent())
        self.assertEqual(identity.state_sha(), original)
        self.assertTrue(identity.installations[0]["restoration_verified"])
        self.assertEqual(identity.aliases["parameter"]["alias.backbone"], "backbone.weight")

    def test_partial_installation_overflow_restores_earlier_parameter(self):
        model = FakeModel()
        identity = FullParameterIdentity(model)
        blocks = {"backbone.weight": np.ones((2, 2)),
                  "embed_out.weight": np.array([[1e40], [0.0]])}
        with self.assertRaises(FloatingPointError):
            with identity.install(blocks, np.array([1.0, 0.0]), "overflow"):
                self.fail("overflowing update must not reach forward")
        self.assertTrue(identity.check_parent())
        self.assertTrue(identity.installations[-1]["restoration_verified"])

    def test_autograd_requests_every_parameter_and_two_separate_outputs(self):
        model = FakeModel()
        identity = FullParameterIdentity(model)
        identity.enable_all_parameter_gradients()
        calls = []
        def gradient(output, inputs, **kwargs):
            calls.append((output, inputs, kwargs))
            if output == "output0":
                return FakeTensor(np.array([1.0, 2.0], dtype=np.float32)), None
            return FakeTensor(np.array([3.0, 4.0], dtype=np.float32)), FakeTensor(np.array([5.0], dtype=np.float32))
        self.backend.autograd = SimpleNamespace(grad=gradient)
        counts = {}
        blocks = full_jacobian(["output0", "output1"], identity.parameters, counts)
        self.assertEqual([call[0] for call in calls], ["output0", "output1"])
        self.assertTrue(all(call[1] == tuple(identity.parameters.values()) for call in calls))
        self.assertEqual([call[2]["retain_graph"] for call in calls], [True, False])
        self.assertTrue(all(call[2]["allow_unused"] and not call[2]["create_graph"] and not call[2]["materialize_grads"] for call in calls))
        np.testing.assert_array_equal(blocks["backbone.weight"], np.array([[1.0, 2.0], [3.0, 4.0]]))
        np.testing.assert_array_equal(blocks["embed_out.weight"], np.array([[0.0], [5.0]]))
        self.assertTrue(all(block.dtype == np.dtype("float64") for block in blocks.values()))
        self.assertEqual(counts["autograd"]["parameter_blocks_requested"], 4)
        self.assertEqual(counts["autograd"]["unused_blocks_materialized_as_zero"], [{"output_row": 0, "name": "embed_out.weight"}])
        identity.restore("after_mock_autograd")
        self.assertTrue(identity.check_parent())

    def test_distinct_parameters_with_shared_storage_are_rejected(self):
        model = FakeModel()
        model.params["embed_out.weight"].array = model.params["backbone.weight"].array
        with self.assertRaisesRegex(ValueError, "share storage"):
            FullParameterIdentity(model)


if __name__ == "__main__":
    unittest.main()
