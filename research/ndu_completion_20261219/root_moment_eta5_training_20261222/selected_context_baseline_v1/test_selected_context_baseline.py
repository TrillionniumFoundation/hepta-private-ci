"""Ten fixed synthetic tests and a preregistered 16-draw variance observation.
No training/checkpoint input, optimizer update, or favorable-variance acceptance gate.
"""
from fractions import Fraction as F
import math
import unittest
import numpy as np
import torch
import model
import selected_leaf as core
import selected_context_baseline as cv

WORK, REFERENCES, REVERSE, REJECTIONS, OBSERVATIONS = [], [], [], [], []


def setup(batch=1):
    generator = {}
    for index, (name, shape) in enumerate(model.GENERATOR_SHAPES.items()):
        generator[name] = (((np.arange(math.prod(shape), dtype=np.float64) + index) % 23 - 11) / 512).reshape(shape)
    actor = dict(standard_weight=((np.arange(288, dtype=np.float64) % 13 - 6) / 256).reshape(96, 3),
                 standard_bias=np.array([-0.125, 0, 0.125]), mean=np.zeros(96), scale=np.ones(96))
    image = (np.arange(batch * 64, dtype=np.float64).reshape(batch, 64) % 17) / 16
    inputs = np.concatenate((image, np.tile(np.arange(64, dtype=np.float64) % 2, (batch, 1))), axis=1)
    args = tuple(torch.from_numpy(a) for a in
                 (inputs, image.copy(), np.array([1, 7, 3, 9][:batch], dtype=np.int64)))
    instance = model.JointLowCost(generator, actor)
    instance.set_arm("joint")
    return instance, args


def plan(args, samples=1, complete=False):
    batch = len(args[0])
    counts = list(core.balanced_counts(batch))
    words = []
    for pos, width in enumerate(model.WIDTHS):
        if complete:
            floor = (core.DENOMINATOR + 8 * width - 1) // (8 * width)
            counts[pos] = torch.full((batch, width), floor, dtype=torch.int64)
            counts[pos][:, 0] += core.DENOMINATOR - width * floor
            index = torch.arange(width, dtype=torch.int64).expand(batch, width)
        else:
            index = args[2][:, None] * (1 if width == 10 else 11)
            index = index.expand(batch, samples)
        count = counts[pos]
        words.append((count.cumsum(-1) - count).gather(1, index) + count.gather(1, index) // 2)
    return tuple(counts), tuple(words)


def call(instance, args, baseline, counts=None, words=None, **kwargs):
    if counts is None:
        counts, words = plan(args)
    work = cv.new_work()
    WORK.append(dict(role="cv_call", work=work))
    value = cv.selected_context_baseline(instance, *args, counts, words, baseline,
                                        work=work, **kwargs)
    return value, work


def reference(instance, args, root=True):
    row = dict(batch=len(args[0]), linear_mac=646432 * len(args[0]),
               moment_exp=320 * len(args[0]) if root else 0, returned=False)
    REFERENCES.append(row)
    value = instance.objective(*args, objective_mode="root_moment_eta5" if root else "mean_utility")
    row["returned"] = True
    return value


def gradient(loss, instance, role, retain=False):
    parameters = tuple(instance.parameters())
    if len(parameters) != 18:
        raise AssertionError("eighteen_fixed_parameters")
    row = dict(role=role, parameter_tensors=18, parameter_elements=sum(p.numel() for p in parameters),
               returned=False)
    REVERSE.append(row)
    result = torch.autograd.grad(loss, parameters, retain_graph=retain)
    row["returned"] = True
    return result


def squared_variance(values, probability):
    mean = sum(p * v for p, v in zip(probability, values))
    return sum(p * (v - mean) ** 2 for p, v in zip(probability, values))


class ContextBaselineTests(unittest.TestCase):
    def close(self, left, right):
        torch.testing.assert_close(left, right, rtol=3e-10, atol=3e-12)

    def test_01_zero_baseline_preserves_values_and_eighteen_gradients(self):
        instance, args = setup()
        other, _ = setup()
        counts, words = plan(args)
        current, work = call(instance, args, torch.zeros(1, dtype=torch.float64), counts, words)
        old_work = core.new_work()
        WORK.append(dict(role="core_call", work=old_work))
        old = core.selected_moment(other, *args, counts, words, work=old_work)
        self.assertTrue(torch.equal(current["estimated_moment"], old["estimated_moment"]))
        self.assertTrue(torch.equal(current["loss"], old["loss"]))
        for a, b in zip(gradient(current["loss"], instance, "zero_cv"),
                        gradient(old["loss"], other, "original")):
            self.assertTrue(torch.equal(a, b))
        self.assertEqual(work["selected"], old_work)
        self.assertEqual(work["scalar_returned"], 28)

    def test_02_complete_proposal_weighted_value_and_gradient_match_root(self):
        instance, args = setup()
        other, _ = setup()
        counts, words = plan(args, complete=True)
        baseline = torch.tensor([0.25], dtype=torch.float64)
        current, work = call(instance, args, baseline, counts, words)
        expected = baseline.clone()
        total_mass = baseline.new_zeros(1)
        for route in model.ROUTES:
            row = current["strata"][route]
            expected = expected + (row["proposal"] * current["centered_importance"][route]).sum(-1)
            total_mass = total_mass + row["mass"].sum(-1)
        actual = reference(other, args)
        self.close(expected, actual["root_moment_eta5"])
        self.close(total_mass, torch.ones_like(total_mass))
        maximum = 0.0
        for a, b in zip(gradient(expected.mean(), instance, "complete_weighted_cv"),
                        gradient(actual["root_moment_eta5"].mean(), other, "complete_root")):
            self.close(a, b)
            maximum = max(maximum, float((a - b).abs().max()))
        OBSERVATIONS.append(dict(kind="full_weighted_gradient_check", max_absolute_gradient_difference=maximum,
                                 normalization_residual=float((total_mass - 1).abs().max()),
                                 comparison_scope="F64 fixed tolerances, not bitwise real-law equality"))
        self.assertEqual(work["selected"]["linear_returned_mac"], 2182112)
        self.assertEqual(work["selected"]["moment_exp_returned_elements"], 320)

    def test_03_signed_estimate_and_partial_reduction_cost_are_retained(self):
        raw = dict(estimated_moment=torch.tensor([0.5], dtype=torch.float64),
                   loss=torch.tensor(0.5, dtype=torch.float64), strata={})
        for index, route in enumerate(model.ROUTES):
            raw["strata"][route] = dict(
                mass=torch.tensor([[0.5 if index == 0 else 0]], dtype=torch.float64),
                proposal=torch.tensor([[0.25 if index == 0 else 1]], dtype=torch.float64),
                importance_moment=torch.tensor([[0.5 if index == 0 else 0]], dtype=torch.float64))
        work = cv.new_work()
        WORK.append(dict(role="reducer_unit", work=work))
        result = cv._reduce(raw, torch.ones(1, dtype=torch.float64), work)
        self.assertEqual(result["loss"].item(), -0.5)
        self.assertTrue(work["reduction_completed"])
        self.assertFalse(work["completed"])
        partial = cv.new_work()
        WORK.append(dict(role="scalar_unit", work=partial))
        cv._scalar(partial, "returned_add", 1, lambda: torch.tensor(1.0) + 1.0)
        entered = []
        def failing():
            entered.append("failed")
            raise RuntimeError("fixed_scalar_failure")
        with self.assertRaisesRegex(RuntimeError, "^fixed_scalar_failure$"):
            cv._scalar(partial, "attempted_failure", 1, failing)
        def forbidden():
            entered.append("forbidden")
            return torch.tensor(0.0)
        with self.assertRaisesRegex(ValueError, "^control_variate_scalar_budget$"):
            cv._scalar(partial, "over_cap", cv.MAX_REDUCTION_OPS, forbidden)
        self.assertEqual(entered, ["failed"])
        self.assertEqual((partial["scalar_attempted"], partial["scalar_returned"]), (2, 1))
        self.assertEqual([r["returned"] for r in partial["reduction_events"]], [True, False])

    def test_04_mean_baseline_is_not_a_variance_optimum(self):
        probability = (F(1, 2), F(1, 2))
        p, f = (F(99, 100), F(1, 100)), (F(1, 100), F(1))
        mean = sum(a * b for a, b in zip(p, f))
        raw = tuple(a * b / q for a, b, q in zip(p, f, probability))
        centered = tuple(mean + a * (b - mean) / q for a, b, q in zip(p, f, probability))
        self.assertEqual(raw, (F(99, 5000), F(1, 50)))
        self.assertEqual(centered, (F(149, 500000), F(19751, 500000)))
        self.assertEqual(squared_variance(raw, probability), F(1, 100000000))
        self.assertEqual(squared_variance(centered, probability), F(96059601, 250000000000))
        # Separate gradient counterexample: h=(1,1), v=(1,-1), b=1, q=(1/2,1/2).
        self.assertEqual(squared_variance((F(2), F(2)), probability), 0)
        self.assertEqual(squared_variance((F(0), F(4)), probability), 4)
        OBSERVATIONS.append(dict(kind="exact_two_leaf_counterexamples",
            scalar_raw_variance="1/100000000", scalar_cv_variance="96059601/250000000000",
            gradient_raw_variance="0", gradient_cv_variance="4",
            scope="two distinct fixed examples; no automatic full-model variance inference"))

    def test_05_invalid_baselines_reject_before_any_selected_forward(self):
        instance, args = setup()
        cases = [
            (torch.ones((1, 1), dtype=torch.float64), "frozen_context_baseline"),
            (torch.ones(1, dtype=torch.float32), "frozen_context_baseline"),
            (torch.ones(1, dtype=torch.float64, requires_grad=True), "frozen_context_baseline"),
            (torch.tensor([float("nan")], dtype=torch.float64), "baseline_finite_range"),
            (torch.tensor([-0.1], dtype=torch.float64), "baseline_finite_range"),
            (torch.tensor([2.1], dtype=torch.float64), "baseline_finite_range"),
        ]
        for value, expected in cases:
            row = dict(kind="baseline", expected=expected, returned_rejection=False)
            REJECTIONS.append(row)
            with self.assertRaisesRegex(ValueError, "^" + expected + "$"):
                call(instance, args, value)
            work = WORK[-1]["work"]
            self.assertFalse(work["selected_started"])
            self.assertEqual(work["selected"]["linear_attempted_mac"], 0)
            self.assertFalse(work["completed"])
            self.assertEqual(work["first_error"], dict(type="ValueError", message=expected))
            row["returned_rejection"] = True

    def test_06_duplicate_two_draws_preserve_value_and_record_higher_cost(self):
        instance, args = setup()
        baseline = torch.tensor([0.25], dtype=torch.float64)
        counts, words = plan(args)
        first, work1 = call(instance, args, baseline, counts, words)
        repeated = tuple(w.repeat(1, 2) for w in words)
        second, work2 = call(instance, args, baseline, counts, repeated)
        self.close(first["estimated_moment"], second["estimated_moment"])
        for a, b in zip(gradient(first["loss"], instance, "single_draw"),
                        gradient(second["loss"], instance, "duplicated_draw")):
            self.close(a, b)
        self.assertEqual(work1["selected"]["linear_returned_mac"], 32768)
        self.assertEqual(work2["selected"]["linear_returned_mac"], 59744)
        self.assertEqual((work1["scalar_returned"], work2["scalar_returned"]), (28, 48))
        # Deliberate duplicate words test reduction only, not independence or variance halving.

    def test_07_context_weighted_batches_preserve_the_same_fixed_objective(self):
        instance, args = setup(4)
        baseline = torch.tensor([0.1, 0.2, 0.3, 0.4], dtype=torch.float64)
        counts, words = plan(args)
        whole, _ = call(instance, args, baseline, counts, words)
        pieces = []
        for cut in (slice(0, 1), slice(1, None)):
            part, _ = call(instance, tuple(a[cut] for a in args), baseline[cut],
                           tuple(c[cut] for c in counts), tuple(w[cut] for w in words))
            pieces.append(part["loss"])
        weighted = (pieces[0] + 3 * pieces[1]) / 4
        self.close(whole["loss"], weighted)
        for a, b in zip(gradient(whole["loss"], instance, "whole_batch"),
                        gradient(weighted, instance, "weighted_split")):
            self.close(a, b)

    def test_08_original_dynamic_and_budget_rejections_remain_effective(self):
        instance, args = setup()
        for options, expected in [
            (dict(static=True), "stochastic_dynamic_tree_only"),
            (dict(greedy=True), "stochastic_dynamic_tree_only"),
            (dict(forward_mac_limit=32767), "forward_plan_exceeds_budget"),
        ]:
            row = dict(kind="core", expected=expected, returned_rejection=False)
            REJECTIONS.append(row)
            with self.assertRaisesRegex(ValueError, "^" + expected + "$"):
                call(instance, args, torch.tensor([0.25], dtype=torch.float64), **options)
            work = WORK[-1]["work"]
            self.assertTrue(work["selected_started"])
            self.assertEqual(work["selected"]["linear_attempted_mac"], 0)
            self.assertFalse(work["completed"])
            self.assertEqual(work["first_error"], work["selected"]["first_error"])
            row["returned_rejection"] = True

    def test_09_no_full_tree_or_hidden_rng_and_original_default_is_unchanged(self):
        instance, args = setup()
        state = {name: value.detach().clone() for name, value in instance.state_dict().items()}
        rng = torch.random.get_rng_state().clone()
        before = reference(instance, args, root=False)
        entered = []
        def forbidden(*args, **kwargs):
            entered.append(True)
            raise AssertionError("full-tree operation entered")
        names = ("draft", "tree", "objective", "mlp", "action_probabilities", "flat_rewards")
        for name in names:
            setattr(instance, name, forbidden)
        baseline = torch.tensor([0.25], dtype=torch.float64)
        original = baseline.clone()
        try:
            call(instance, args, baseline)
        finally:
            for name in names:
                delattr(instance, name)
        after = reference(instance, args, root=False)
        self.assertEqual(entered, [])
        self.assertTrue(torch.equal(baseline, original))
        self.assertTrue(torch.equal(rng, torch.random.get_rng_state()))
        self.assertEqual(set(before), set(after))
        for name in before:
            self.assertTrue(torch.equal(before[name], after[name]))
        self.assertTrue(all(torch.equal(value, state[name]) for name, value in instance.state_dict().items()))

    def test_10_fixed_sixteen_draw_full_gradient_variance_is_reported(self):
        instance, args = setup()
        initial = reference(instance, args)["root_moment_eta5"].detach().clone()
        counts = core.balanced_counts(1)
        generator = torch.Generator(device="cpu").manual_seed(1511103)
        raw_gradients, cv_gradients = [], []
        row = dict(kind="fixed_paired_gradient_variance", draws=16, seed=1511103,
                   parameter_tensors=18, completed=False, variance_benefit_required=False,
                   sample_sets_started=0, sample_sets_returned=0, gradient_values=0,
                   statistics_scalar_attempted=0, statistics_scalar_returned=0, statistics_events=[])
        OBSERVATIONS.append(row)
        for _ in range(16):
            row["sample_sets_started"] += 1
            words = core.make_words(generator, 1)
            row["sample_sets_returned"] += 1
            result, _work = call(instance, args, initial, counts, words)
            raw = gradient(result["raw_estimated_moment"].mean(), instance, "variance_raw", retain=True)
            centered = gradient(result["loss"], instance, "variance_cv")
            raw_gradients.append(torch.cat([g.detach().reshape(-1) for g in raw]))
            row["gradient_values"] += 14471
            cv_gradients.append(torch.cat([g.detach().reshape(-1) for g in centered]))
            row["gradient_values"] += 14471
        values = []
        for collected in (raw_gradients, cv_gradients):
            matrix = torch.stack(collected)
            self.assertEqual(tuple(matrix.shape), (16, 14471))
            self.assertTrue(bool(torch.isfinite(matrix).all()))
            event = dict(scalar_ops=64 * 14471, returned=False)
            row["statistics_events"].append(event)
            row["statistics_scalar_attempted"] += event["scalar_ops"]
            variance = float((matrix - matrix.mean(0)).square().sum() / 15)
            event["returned"] = True
            row["statistics_scalar_returned"] += event["scalar_ops"]
            self.assertTrue(math.isfinite(variance) and variance >= 0)
            values.append(variance)
        ratio = None if values[0] == 0 else values[1] / values[0]
        row.update(completed=True, parameter_elements=14471,
                   frozen_baseline=float(initial.item()), raw_trace_sample_variance=values[0],
                   cv_trace_sample_variance=values[1], ratio=ratio if ratio is not None and math.isfinite(ratio) else None,
                   interpretation="paired finite sample observation only; no exact variance ordering or convergence claim")
