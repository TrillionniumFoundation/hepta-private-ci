"""Observer ownership and execution-law identity regression tests."""

from dataclasses import FrozenInstanceError
import json
import unittest

import torch
from torch import nn

from .mechanism_data import batch
from .model import tensor_digest
from .sampled_execution_contract_v3 import (
    RestorationObserver, model_execution_snapshot, observer_snapshot, validate_observer,
)
from .sampled_model_v3 import SampledJointGeneratorV3


class SampledExecutionContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def target(self):
        return batch([1], "sampled-contract-unit")[1]

    def test_owned_observer_clones_target_and_binds_namespace_source(self):
        target = self.target(); same = {name: value.clone() for name, value in target.items()}
        observer = RestorationObserver(target, namespace="sampled-contract-unit", source_id=1)
        before = observer_snapshot(observer)
        target["image"].fill_(0.)
        self.assertEqual(before, observer_snapshot(observer))
        self.assertAlmostEqual(observer(same), 1., places=7)
        self.assertNotIn("target", before)
        self.assertEqual(validate_observer(observer, source_id=1), before)
        with self.assertRaisesRegex(ValueError, "source_id"):
            validate_observer(observer, source_id=2)
        with self.assertRaises(FrozenInstanceError):
            observer.namespace = "changed"

    def test_unregistered_callable_subclass_and_private_storage_mutation_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact registered"):
            observer_snapshot(lambda _: 1.)
        class Substitute(RestorationObserver):
            pass
        with self.assertRaisesRegex(ValueError, "exact registered"):
            observer_snapshot(Substitute(self.target(), namespace="n", source_id=0))
        observer = RestorationObserver(self.target(), namespace="n", source_id=0)
        observer._target["image"].fill_(0.)
        with self.assertRaisesRegex(ValueError, "storage changed"):
            observer_snapshot(observer)

    def test_observer_rejects_extra_target_fields_and_invalid_labels(self):
        target = self.target()
        with self.assertRaisesRegex(ValueError, "schema"):
            RestorationObserver({**target, "private_hint": torch.zeros(1)}, namespace="n", source_id=0)
        target["text"][0, 0] = 63
        with self.assertRaisesRegex(ValueError, "ontology"):
            RestorationObserver(target, namespace="n", source_id=0)

    def test_all_declared_modes_observations_and_boundaries_have_closed_snapshots(self):
        for mode in ("dual", "single", "no_adaptation", "ordinary"):
            for boundary in ("direct", "fixed"):
                model = SampledJointGeneratorV3(2, depth=2, mode=mode, boundary=boundary)
                before = torch.random.get_rng_state().clone()
                snapshot = model_execution_snapshot(model)
                self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
                self.assertEqual(snapshot, model_execution_snapshot(model))
                self.assertEqual(snapshot, json.loads(json.dumps(snapshot)))
                self.assertEqual(snapshot["config"]["mode"], mode)
        for observation in ("full_public", "ordered_core", "summary_matched", "summary_small"):
            for hidden in (2, 3):
                model_execution_snapshot(SampledJointGeneratorV3(2, observation=observation, controller_width=hidden))

    def test_same_weights_cannot_hide_changed_core_or_observation_attributes(self):
        mutations = ((lambda m: setattr(m.core, "mode", "ordinary")),
                     (lambda m: setattr(m.core.layers[0], "mode", "ordinary")),
                     (lambda m: setattr(m, "observation", "summary_small")),
                     (lambda m: setattr(m, "token_limit", 3)),
                     (lambda m: setattr(m.core.layers[0].norm, "eps", .1)))
        for mutate in mutations:
            model = SampledJointGeneratorV3(2)
            before = tensor_digest(model.state_dict())
            mutate(model)
            self.assertEqual(before, tensor_digest(model.state_dict()))
            with self.assertRaisesRegex(ValueError, "attributes"):
                model_execution_snapshot(model)

    def test_local_global_hooks_and_instance_methods_are_rejected(self):
        model = SampledJointGeneratorV3(2)
        handle = model.actor.register_forward_hook(lambda module, arguments, output: output)
        try:
            with self.assertRaisesRegex(ValueError, "hooks"):
                model_execution_snapshot(model)
        finally:
            handle.remove()
        handle = torch.nn.modules.module.register_module_forward_hook(lambda module, arguments, output: output)
        try:
            with self.assertRaisesRegex(ValueError, "hooks"):
                model_execution_snapshot(model)
        finally:
            handle.remove()
        model.actor.forward = lambda _: torch.zeros(1, 7, dtype=torch.float64)
        with self.assertRaisesRegex(ValueError, "overrides"):
            model_execution_snapshot(model)

    def test_module_structure_parameter_shape_and_precision_are_checked(self):
        model = SampledJointGeneratorV3(2)
        model.actor[1] = nn.ReLU()
        with self.assertRaisesRegex(ValueError, "module type"):
            model_execution_snapshot(model)
        model = SampledJointGeneratorV3(2)
        model.actor[0].in_features += 1
        with self.assertRaisesRegex(ValueError, "attributes"):
            model_execution_snapshot(model)
        model = SampledJointGeneratorV3(2).float()
        with self.assertRaisesRegex(ValueError, "float64"):
            model_execution_snapshot(model)

    def test_training_flags_and_nonpersistent_buffers_are_bound(self):
        model = SampledJointGeneratorV3(2, observation="summary_matched")
        before = model_execution_snapshot(model); parameter_sha = tensor_digest(model.state_dict())
        model.actor.eval()
        after = model_execution_snapshot(model)
        self.assertEqual(parameter_sha, tensor_digest(model.state_dict()))
        self.assertNotEqual(before, after)
        before = after
        model._lift_scales.mul_(2.)
        after = model_execution_snapshot(model)
        self.assertEqual(parameter_sha, tensor_digest(model.state_dict()))
        self.assertNotEqual(before, after)
        self.assertFalse(after["buffers"]["_lift_scales"]["persistent"])


if __name__ == "__main__":
    unittest.main()
