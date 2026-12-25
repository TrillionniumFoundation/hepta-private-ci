"""Eight bounded shape/budget regressions; original v1 remains a fixed reference.
No checkpoints, training data, optimizer, full tree, proposal RNG or model mutation by production code.
"""
import math
import unittest
import numpy as np
import torch
import model
import selected_leaf as current
import selected_leaf_v1 as legacy

WORK = []
REJECTIONS = []
AD_CALLS = []
CONTRACT_CALLS = []
UNITS = []


def arrays(batch):
    generator = {}
    for i, (name, shape) in enumerate(model.GENERATOR_SHAPES.items()):
        raw = ((np.arange(math.prod(shape), dtype=np.float64) + i) % 23 - 11) / 512
        generator[name] = raw.reshape(shape)
    actor = dict(standard_weight=((np.arange(288, dtype=np.float64) % 13 - 6) / 256).reshape(96, 3),
                 standard_bias=np.array([-0.125, 0, 0.125], dtype=np.float64),
                 mean=np.zeros(96, dtype=np.float64), scale=np.ones(96, dtype=np.float64))
    image = (np.arange(batch * 64, dtype=np.float64).reshape(batch, 64) % 17) / 16
    inputs = np.concatenate((image, np.tile(np.arange(64, dtype=np.float64) % 2, (batch, 1))), axis=1)
    labels = np.array([1, 7][:batch], dtype=np.int64)
    return generator, actor, tuple(torch.from_numpy(v) for v in (inputs, image.copy(), labels))


def setup(batch=1):
    generator, actor, args = arrays(batch)
    instance = model.JointLowCost(generator, actor)
    instance.set_arm("joint")
    return instance, args


def plan(batch):
    counts = current.balanced_counts(batch)
    token = torch.tensor([1, 7][:batch], dtype=torch.int64)[:, None]
    words = []
    for width, count in zip(model.WIDTHS, counts):
        index = token if width == 10 else 11 * token
        words.append((count.cumsum(-1) - count).gather(1, index) + count.gather(1, index) // 2)
    words = tuple(words)
    return counts, words


def call(module, instance, args, role):
    counts, words = plan(len(args[0]))
    work = module.new_work()
    WORK.append(dict(role=role, work=work))
    answer = module.selected_moment(instance, *args, counts, words,
        work=work, forward_mac_limit=32768 * len(args[0]))
    return answer, work


def gradient(answer, instance, role):
    row = dict(role=role, parameter_count=18, returned=False)
    AD_CALLS.append(row)
    parameters = tuple(instance.parameters())
    if len(parameters) != 18:
        raise AssertionError("fixed_eighteen_parameters")
    result = torch.autograd.grad(answer["loss"], parameters)
    row["returned"] = True
    return result


class ShapeBudgetTests(unittest.TestCase):
    def rejected(self, tag, instance, expected):
        counts, words = plan(1)
        args = arrays(1)[2]
        work = current.new_work()
        WORK.append(dict(role="candidate_call", work=work))
        row = dict(tag=tag, expected=expected, observed=None, passed=False)
        REJECTIONS.append(row)
        try:
            current.selected_moment(instance, *args, counts, words, work=work,
                                    forward_mac_limit=32768)
        except ValueError as exc:
            row["observed"] = str(exc)
        else:
            self.fail("invalid model was admitted")
        self.assertEqual(row["observed"], expected)
        self.assertEqual(work["first_error"], dict(type="ValueError", message=expected))
        self.assertIsNone(work["planned_mac"])
        self.assertFalse(work["completed"])
        self.assertEqual(work["linear_events"], [])
        for key in ("linear_attempted_mac", "linear_returned_mac",
                    "moment_exp_attempted_elements", "moment_exp_returned_elements"):
            self.assertEqual(work[key], 0)
        row["passed"] = True

    def test_01_original_values_and_gradients_are_bit_identical(self):
        candidate, args = setup(2)
        reference, _ = setup(2)
        new, new_work = call(current, candidate, args, "candidate_call")
        old, old_work = call(legacy, reference, args, "legacy_call")
        self.assertTrue(torch.equal(new["estimated_moment"], old["estimated_moment"]))
        self.assertTrue(torch.equal(new["loss"], old["loss"]))
        for route in ("STOP", "T", "TI", "I", "IT"):
            self.assertEqual(set(new["strata"][route]), set(old["strata"][route]))
            for name in new["strata"][route]:
                self.assertTrue(torch.equal(new["strata"][route][name], old["strata"][route][name]))
        for a, b in zip(gradient(new, candidate, "candidate"), gradient(old, reference, "legacy")):
            self.assertTrue(torch.equal(a, b))
        self.assertEqual(new_work, old_work)
        self.assertEqual(new_work["linear_attempted_mac"], 65536)
        self.assertEqual(new_work["moment_exp_returned_elements"], 10)

    def test_02_large_external_weight_is_rejected_before_forward(self):
        instance, _ = setup()
        instance.theta["encoder__0__weight"] = torch.nn.Parameter(
            torch.zeros((1, 128), dtype=torch.float64).expand(262144, 128))
        instance.theta["encoder__0__bias"] = torch.nn.Parameter(
            torch.zeros(1, dtype=torch.float64).expand(262144))
        self.assertEqual(instance.theta["encoder__0__weight"].untyped_storage().nbytes(), 1024)
        self.assertEqual(instance.theta["encoder__0__bias"].untyped_storage().nbytes(), 8)
        guard = dict(role="legacy_model_gate_only", returned=False,
                     first_linear_mac=33554432, advertised_plan=32768, forward_called=False)
        CONTRACT_CALLS.append(guard)
        legacy._model(instance, "joint")
        guard["returned"] = True
        self.assertEqual(262144 * 128, 33554432)
        self.assertGreater(33554432, 32768)
        self.rejected("large_encoder", instance, "fixed_parameter_shapes_types")

    def test_03_every_generator_parameter_shape_is_checked(self):
        self.assertEqual(len(model.GENERATOR_SHAPES), 16)
        for name, shape in model.GENERATOR_SHAPES.items():
            with self.subTest(name=name):
                instance, _ = setup()
                name_key = model.key(name)
                instance.theta[name_key] = torch.nn.Parameter(
                    instance.theta[name_key].detach().reshape((1,) + shape))
                self.rejected(name, instance, "fixed_parameter_shapes_types")

    def test_04_missing_and_extra_generator_keys_are_rejected(self):
        missing, _ = setup()
        del missing.theta["text_head__bias"]
        self.rejected("missing_key", missing, "fixed_theta_keys")
        extra, _ = setup()
        extra.theta["extra"] = torch.nn.Parameter(torch.zeros(1, dtype=torch.float64))
        self.rejected("extra_key", extra, "fixed_theta_keys")

    def test_05_actor_weight_and_bias_shapes_are_checked(self):
        for name, shape in (("alpha", (96, 4)), ("beta", (1, 3))):
            with self.subTest(name=name):
                instance, _ = setup()
                setattr(instance, name, torch.nn.Parameter(torch.zeros(shape, dtype=torch.float64)))
                self.rejected(name, instance, "fixed_parameter_shapes_types")

    def test_06_parameter_and_module_types_are_closed(self):
        instance, _ = setup()
        instance.theta = torch.nn.Module()
        self.rejected("module_replacement", instance, "fixed_model_registration")
        class OtherParameterDict(torch.nn.ParameterDict):
            pass
        instance, _ = setup()
        instance.theta = OtherParameterDict(dict(instance.theta.items()))
        self.rejected("parameter_dict_subclass", instance, "fixed_model_registration")
        instance, _ = setup()
        instance.theta._parameters["text_head__bias"] = instance.theta["text_head__bias"].detach()
        self.rejected("plain_theta_tensor", instance, "fixed_parameter_shapes_types")
        instance, _ = setup()
        instance._parameters["alpha"] = instance.alpha.detach()
        self.rejected("plain_actor_tensor", instance, "fixed_parameter_shapes_types")
        instance, _ = setup()
        instance.extra = torch.nn.Module()
        self.rejected("extra_module", instance, "fixed_model_registration")
        instance, _ = setup()
        instance._buffers["mean"] = torch.nn.Parameter(torch.zeros(96, dtype=torch.float64))
        self.rejected("parameter_as_buffer", instance, "fixed_plain_buffers")
        instance, _ = setup()
        del instance.alpha
        self.rejected("missing_actor_registration", instance, "fixed_model_registration")
        instance, _ = setup()
        instance.extra_parameter = torch.nn.Parameter(torch.zeros(1, dtype=torch.float64))
        self.rejected("extra_actor_registration", instance, "fixed_model_registration")

    def test_07_operation_reservation_precedes_call_and_preserves_partial_work(self):
        work = current.new_work()
        work["planned_mac"] = 8192
        WORK.append(dict(role="operation_unit", work=work))
        row = dict(actual_operation_entries=0, over_budget_called=False, passed=False)
        UNITS.append(row)
        value = torch.ones((1, 128), dtype=torch.float64)
        weight = torch.ones((32, 128), dtype=torch.float64)
        def good():
            row["actual_operation_entries"] += 1
            return torch.nn.functional.linear(value, weight)
        answer = current._op(work, "fixed_linear", value, 32, good)
        self.assertTrue(torch.equal(answer, torch.full((1, 32), 128.0, dtype=torch.float64)))
        larger = torch.ones((1, 129), dtype=torch.float64)
        larger_weight = torch.ones((32, 129), dtype=torch.float64)
        def forbidden():
            row["over_budget_called"] = True
            return torch.nn.functional.linear(larger, larger_weight)
        with self.assertRaisesRegex(ValueError, "^linear_operation_exceeds_plan$"):
            current._op(work, "would_exceed", larger, 32, forbidden)
        self.assertFalse(row["over_budget_called"])
        self.assertEqual(work["linear_attempted_mac"], 4096)
        self.assertEqual(len(work["linear_events"]), 1)
        def failed():
            row["actual_operation_entries"] += 1
            raise RuntimeError("bounded_operation_failure")
        with self.assertRaisesRegex(RuntimeError, "^bounded_operation_failure$"):
            current._op(work, "attempted_failure", value, 32, failed)
        self.assertEqual(work["linear_attempted_mac"], 8192)
        self.assertEqual(work["linear_returned_mac"], 4096)
        self.assertEqual([e["returned"] for e in work["linear_events"]], [True, False])
        self.assertEqual(row["actual_operation_entries"], 2)
        row["passed"] = True

    def test_08_model_subclass_and_used_method_shadows_are_rejected(self):
        class OtherModel(model.JointLowCost):
            pass
        generator, actor, _ = arrays(1)
        self.rejected("model_subclass", OtherModel(generator, actor), "fixed_model_class")
        for name in ("linear", "context", "features", "reward"):
            with self.subTest(name=name):
                instance, _ = setup()
                called = []
                def changed(*args, **kwargs):
                    called.append(True)
                    raise AssertionError("changed operation was called")
                setattr(instance, name, changed)
                self.rejected("method_" + name, instance, "fixed_selected_operations")
                self.assertEqual(called, [])
