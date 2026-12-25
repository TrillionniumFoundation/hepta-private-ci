"""Sixteen fixed synthetic contract/graph cases. No fit, real dataset or selection."""
import math
import unittest
from fractions import Fraction as F
import numpy as np
import torch
import model
import selected_leaf as old
import selected_metrics as sm
import full_metrics as fm
import same_mu_contract as mu

WORK, REVERSE, REJECTIONS, OBSERVATIONS = [], [], [], []
DEFAULT_IDS = (30, 10, 20)
DEFAULT_C = (20, 30)


def f64(value, grad=False):
    return torch.tensor(value, dtype=torch.float64, requires_grad=grad)


def ledger(role, maker):
    work = maker()
    WORK.append(dict(role=role, work=work))
    return work


def contract(ids=DEFAULT_IDS, subset=DEFAULT_C, baseline=None, synthetic=True):
    if baseline is None:
        baseline = f64([[.5, -.25, .25, .5]] * len(subset))
    work = ledger("contract", mu.new_work)
    result = mu.Contract(torch.tensor(ids), torch.tensor(subset), baseline,
                         work=work, synthetic=synthetic)
    return result


def begin(c, dual=None, counts=None):
    if dual is None:
        dual = torch.zeros((c.m, 4), dtype=torch.float64)
    work = ledger("step", mu.new_work)
    return c.begin(dual, work=work, context_counts=counts)


def table(theta, ids):
    slope = {30: 1., 10: 2., 20: 4.}
    return torch.stack([torch.stack((.5 + slope[i] * theta,
        theta.new_tensor(-.25), theta.new_tensor(.25), theta.new_tensor(.5))) for i in ids])


def reverse(value, parameters, role, retain=False):
    parameters = tuple(parameters)
    event = dict(role=role, tensors=len(parameters), elements=sum(p.numel() for p in parameters),
                 returned=False)
    REVERSE.append(event)
    result = torch.autograd.grad(value, parameters, retain_graph=retain)
    event["returned"] = True
    return result


def fixture(batch=1):
    generator = {}
    for index, (name, shape) in enumerate(model.GENERATOR_SHAPES.items()):
        generator[name] = (((np.arange(math.prod(shape), dtype=np.float64) + index) % 23 - 11) / 512).reshape(shape)
    actor = dict(standard_weight=((np.arange(288, dtype=np.float64) % 13 - 6) / 256).reshape(96, 3),
                 standard_bias=np.array([-.125, 0, .125]), mean=np.zeros(96), scale=np.ones(96))
    target = (np.arange(batch * 64, dtype=np.float64).reshape(batch, 64) % 17) / 16
    inputs = np.concatenate((target, np.tile(np.arange(64, dtype=np.float64) % 2, (batch, 1))), axis=1)
    args = tuple(torch.from_numpy(a) for a in
                 (inputs, target.copy(), np.array([1, 7][:batch], dtype=np.int64)))
    instance = model.JointLowCost(generator, actor)
    instance.set_arm("joint")
    return instance, args


def leaf_plan(args, complete=False):
    counts = list(old.balanced_counts(len(args[0])))
    words = []
    for position, width in enumerate(model.WIDTHS):
        if complete:
            floor = (old.DENOMINATOR + 8 * width - 1) // (8 * width)
            counts[position] = torch.full((len(args[0]), width), floor, dtype=torch.int64)
            counts[position][:, 0] += old.DENOMINATOR - width * floor
            index = torch.arange(width).expand(len(args[0]), width)
        else:
            index = args[2][:, None] * (1 if width == 10 else 11)
        count = counts[position]
        words.append((count.cumsum(-1) - count).gather(1, index) + count.gather(1, index) // 2)
    return tuple(counts), tuple(words)


def selected(instance, args, complete=False, **kwargs):
    work = ledger("selected_metrics", sm.new_work)
    counts, words = leaf_plan(args, complete)
    return sm.selected_metrics(instance, *args, counts, words, work=work, **kwargs), work


def full(instance, args, **kwargs):
    work = ledger("full_metrics", fm.new_work)
    return fm.full_metrics(instance, *args, work=work, **kwargs), work


class SameMuTests(unittest.TestCase):
    def close(self, left, right):
        torch.testing.assert_close(left, right, rtol=3e-10, atol=3e-12)

    def rejected(self, label, operation, exception=ValueError):
        row = dict(case=label, observed=False, error=None)
        REJECTIONS.append(row)
        with self.assertRaises(exception) as caught:
            operation()
        row["observed"] = True
        row["error"] = dict(type=type(caught.exception).__name__, message=str(caught.exception))

    def test_01_explicit_ids_and_uniform_population_weight(self):
        c, theta = contract(), f64(1 / 16, True)
        dual = f64([[.25, 0, 0, 0], [.75, 0, 0, 0]])
        ticket = begin(c, dual).bind(torch.tensor([20, 10, 30]))
        result = ticket.form(table(theta, [20, 10, 30]))
        self.close(result["uniform_root"], f64(.5 + 7 / 48))
        self.close(result["loss"], f64(.5 + 29687 / 98304))
        self.close(result["vertices"][:, 0], f64([2563 / 16384, 2557 / 16384]))
        self.close(reverse(result["loss"], [theta], "exact_uniform_weight")[0], f64(29687 / 6144))
        ticket.next_dual()
        OBSERVATIONS.append(dict(case="N3_C2_permuted_ID", exact_gradient="29687/6144",
                                 wrong_population_factor_is_rejected_by_expected_value=True))

    def test_02_nonuniform_context_importance_is_not_self_normalized(self):
        c, theta = contract(), f64(1 / 16, True)
        dual = f64([[.25, 0, 0, 0], [.75, 0, 0, 0]])
        counts, weights, losses = torch.tensor([524288, 262144, 262144]), [.5, .25, .25], []
        for identifier in DEFAULT_IDS:
            ticket = begin(c, dual, counts).bind(torch.tensor([identifier]))
            losses.append(ticket.form(table(theta, [identifier]))["loss"])
            ticket.next_dual()
        expectation = sum(weight * loss for weight, loss in zip(weights, losses))
        self.close(expectation, f64(.5 + 29687 / 98304))
        self.close(reverse(expectation, [theta], "nonuniform_context_expectation")[0], f64(29687 / 6144))
        self.assertFalse(torch.isclose(sum(losses) / 3, expectation))

    def test_03_repeated_contexts_scatter_and_absent_vertices(self):
        ticket = begin(contract()).bind(torch.tensor([30, 30, 10]))
        result = ticket.form(table(f64(1 / 16), [30, 30, 10]))
        self.close(result["point_differences"][:, 0], f64([0, 1 / 8]))
        self.close(result["vertices"][:, 0], f64([511 / 8192, 513 / 8192]))
        ticket.next_dual()

    def test_04_old_dual_snapshot_cannot_be_replaced_by_current_update(self):
        c, theta, dual = contract(), f64(1 / 8, True), torch.zeros((2, 4), dtype=torch.float64)
        ticket = begin(c, dual)
        dual.fill_(.125)
        result = ticket.bind(torch.tensor([30, 10, 20])).form(table(theta, [30, 10, 20]))
        updated = ticket.next_dual()
        self.assertTrue(bool((updated["dual"][:, 0] > 0).all()))
        self.assertTrue(bool((result["dual_used"] == 0).all()))
        self.close(reverse(result["loss"], [theta], "old_dual_after_advance")[0], f64(7 / 3))
        next_ticket = begin(c, updated["dual"]).bind(torch.tensor([30, 10, 20]))
        next_result = next_ticket.form(table(theta.detach(), [30, 10, 20]))
        self.assertGreater(float(next_result["constraints"]), 0.)
        next_ticket.next_dual()

    def test_05_incorrect_state_order_is_a_preserved_rejection(self):
        c = contract()
        early = begin(c)
        self.rejected("advance_before_statistics", early.next_dual)
        first = dict(early.work["first_error"])
        self.rejected("reuse_failed_ticket", lambda: early.bind(torch.tensor([30])))
        self.assertEqual(early.work["first_error"], first)
        other = contract()
        pending = begin(other)
        self.rejected("second_prepare_while_pending", lambda: begin(other))
        pending.bind(torch.tensor([10])).form(table(f64(0), [10]))
        pending.next_dual()

    def test_06_same_batch_noisy_argmax_has_wrong_gradient(self):
        theta = f64(1 / 8, True)
        means = torch.stack((.5 + theta, .5 - theta))
        estimates = [means + f64([z, -z]) for z in (.25, -.25)]
        selected_values = [(1 - mu.EPSILON) * e.mean() + mu.EPSILON * e.max() for e in estimates]
        noisy = sum(selected_values) / 2
        exact = (1 - mu.EPSILON) * means.mean() + mu.EPSILON * means.max()
        self.close(noisy - exact, f64(1 / 4096))
        self.close(reverse(noisy, [theta], "noisy_argmax", retain=True)[0], f64(0))
        self.close(reverse(exact, [theta], "true_active_gradient")[0], f64(1 / 512))

    def test_07_projected_dual_cap_does_not_prove_hard_feasibility(self):
        work = ledger("projection_unit", mu.new_work)
        value, inward = mu.project_dual(f64([[.75, .75, -.25, 0]]), work)
        self.close(value, f64([[.5, .5, 0, 0]]))
        self.assertFalse(inward)
        self.assertEqual(work["scalar_returned"], 23)
        zero, _ = mu.project_dual(f64([[-1, -2, 0, 0]]), ledger("projection_unit", mu.new_work))
        self.assertTrue(bool((zero == 0).all()))
        # min(theta in [0,1]) max(lambda in [0,1]) [-2theta + lambda*theta]
        self.assertLess(-2 * 1 + 1 * 1, -2 * 0 + 1 * 0)
        self.assertGreater(1, 0)  # minimizer theta=1 violates theta<=0
        c = contract(ids=(30,), subset=(30,), baseline=f64([[1., -.25, .25, .5]]))
        ticket = begin(c, f64([[1., 0, 0, 0]])).bind(torch.tensor([30]))
        signed = ticket.form(f64([[.25, -.5, .25, .5]]))
        self.close(signed["loss"], f64(-.5))
        ticket.next_dual()

    def test_08_baseline_is_stopped_and_copied(self):
        baseline = f64([[.5, -.25, .25, .5]] * 2)
        c = contract(baseline=baseline)
        baseline[:, 0].zero_()
        ticket = begin(c).bind(torch.tensor([30, 10, 20]))
        result = ticket.form(table(f64(0), [30, 10, 20]))
        self.assertTrue(bool((result["point_differences"] == 0).all()))
        ticket.next_dual()
        self.rejected("baseline_requires_grad", lambda: contract(baseline=f64([[.5, -.25, .25, .5]] * 2, True)))

    def test_09_invalid_inputs_and_partial_arithmetic_are_retained(self):
        self.rejected("duplicate_training_ids", lambda: contract(ids=(30, 30, 20)))
        self.rejected("subset_outside_training", lambda: contract(subset=(99, 30)))
        for label, value in (("negative_dual", f64([[-.25, 0, 0, 0], [0, 0, 0, 0]])),
                             ("dual_above_cap", f64([[1, 0, 0, 0], [1, 0, 0, 0]])),
                             ("dual_requires_grad", f64([[0] * 4] * 2, True))):
            self.rejected(label, lambda value=value: begin(contract(), value))
        for values in ([0, 524288, 524288], [524288, 262144, 262143]):
            self.rejected("bad_context_proposal", lambda values=values: begin(contract(), counts=torch.tensor(values)))
        self.rejected("unknown_batch_id", lambda: begin(contract()).bind(torch.tensor([99])))
        for values in ([[float("nan"), 0, 0, 0]], [[16385., 0, 0, 0]], [[.5, 0, 0]], [[.5, .25, .25, .5]]):
            ticket = begin(contract()).bind(torch.tensor([30]))
            self.rejected("bad_metric_table", lambda values=values, ticket=ticket: ticket.form(f64(values)))
            self.assertIsNotNone(ticket.work["first_error"])
        unit = ledger("scalar_unit", mu.new_work)
        def fail():
            raise ArithmeticError("planned_return_failure")
        self.rejected("entered_scalar_throws", lambda: mu._scalar(unit, "throw", 7, fail), ArithmeticError)
        self.rejected("pre_reservation_scalar_cap", lambda: mu._scalar(unit, "overcap", mu.MAX_SCALAR, lambda: 0))
        self.assertEqual((unit["scalar_attempted"], unit["scalar_returned"]), (7, 0))

    def test_10_probability_reward_and_physical_cost_gradients_keep_their_signs(self):
        theta = f64(0., True)
        p = theta.sigmoid()
        g0, g1 = .5 + theta / 4, .25 - theta / 8
        c0, c1 = 6080., 14496.
        exps = dict(kind="two_leaf_exp", torch_attempted=0, torch_returned=0,
                    math_attempted=0, math_returned=0)
        OBSERVATIONS.append(exps)
        def exponential(kind, value):
            exps[kind + "_attempted"] += 1
            result = torch.exp(value) if kind == "torch" else math.exp(value)
            exps[kind + "_returned"] += 1
            return result
        e0, e1 = exponential("torch", -5 * (g0 - model.FEE * c0)), exponential("torch", -5 * (g1 - model.FEE * c1))
        moment = p * e0 + (1 - p) * e1
        quality = p * g0 + (1 - p) * g1
        pixel, cost = p * .25 + (1 - p) * .75, (p * c0 + (1 - p) * c1) / 18000
        c = contract(ids=(30,), subset=(30,))
        ticket = begin(c, f64([[.25] * 4])).bind(torch.tensor([30]))
        result = ticket.form(torch.stack((moment, -quality, pixel, cost))[None, :])
        v0, v1 = exponential("math", -5 * (.5 - model.FEE * c0)), exponential("math", -5 * (.25 - model.FEE * c1))
        dm = .25 * (v0 - v1) - 5 * (.5 * v0 / 4 - .5 * v1 / 8)
        dq, dp, dc = .25 * (.5 - .25) + .5 / 4 - .5 / 8, -.5 / 4, (c0 - c1) / (4 * 18000)
        expected = 1.25 * dm - .25 * dq + .25 * dp + .25 * dc
        self.close(reverse(result["loss"], [theta], "two_leaf_all_channels")[0], f64(expected))
        self.assertNotEqual(dc, 0.)
        ticket.next_dual()
        OBSERVATIONS.append(dict(case="two_leaf_probability_and_reward", torch_exp=2, oracle_math_exp=2,
                                 derivative=expected, fixed_cost_derivative_via_probability=dc))

    def test_11_same_mu_difference_is_not_difference_of_worst_values(self):
        eps = F(1, 512)
        support = lambda x: (1 - eps) * sum(x) / len(x) + eps * max(x)
        base, current = [F(1), F(1, 2)], [F(7, 8), F(5, 8)]
        self.assertEqual(support(current) - support(base), -F(1, 4096))
        self.assertEqual(support([a - b for a, b in zip(current, base)]), F(1, 4096))
        OBSERVATIONS.append(dict(case="same_mu_counterexample", separate_worst_difference="-1/4096",
                                 same_mu_support="1/4096"))

    def test_12_full_dimensions_keep_outside_subset_objective(self):
        ids, subset = tuple(range(1078)), tuple(reversed(range(512)))
        c = contract(ids, subset, synthetic=False)
        dual = torch.zeros((512, 4), dtype=torch.float64)
        dual[0, 0] = .5
        ticket = begin(c, dual).bind(torch.tensor([1077]))
        result = ticket.form(f64([[.75, -.25, .25, .5]]))
        self.close(result["loss"], f64(.75))
        self.assertTrue(bool((result["vertices"] == 0).all()))
        self.close(ticket.next_dual()["dual"], dual)
        OBSERVATIONS.append(dict(case="production_shapes_only", actual_training_ID_binding=False))

    def test_13_selected_original_moment_and_all_eighteen_gradients_are_unchanged(self):
        current, args = fixture()
        previous, _ = fixture()
        def forbidden(*args, **kwargs):
            raise AssertionError("full_tree_must_not_run")
        for name in ("tree", "draft", "objective", "action_probabilities", "flat_rewards"):
            setattr(current, name, forbidden)
        value, work = selected(current, args)
        ow = ledger("old_selected", old.new_work)
        original = old.selected_moment(previous, *args, *leaf_plan(args), work=ow)
        self.assertTrue(torch.equal(value["estimated_moment"], original["estimated_moment"]))
        for left, right in zip(reverse(value["loss"], current.parameters(), "new_selected_moment"),
                               reverse(original["loss"], previous.parameters(), "old_selected_moment")):
            self.assertTrue(torch.equal(left, right))
        self.assertEqual(work["metric_scalar_returned"], 2284)
        self.assertEqual(work["linear_returned_mac"], 32768)

    def test_14_complete_nonuniform_leaf_weighting_matches_four_full_metrics(self):
        current, args = fixture()
        previous, _ = fixture()
        estimate, work = selected(current, args, complete=True)
        rows = []
        for route in model.ROUTES:
            r = estimate["strata"][route]
            rows.append(torch.stack(((r["proposal"] * r["importance_moment"]).sum(-1),
                -(r["proposal"] * r["importance_quality"]).sum(-1),
                (r["proposal"] * r["importance_pixel"]).sum(-1),
                (r["proposal"] * r["importance_cost"]).sum(-1) / 18000), -1))
        expectation = torch.stack(rows, 0).sum(0)
        reference, fw = full(previous, args)
        self.close(expectation, reference["metrics"])
        weights = f64([.5, .125, .25, .125])
        for left, right in zip(reverse((expectation * weights).sum(), current.parameters(), "selected_four_metrics"),
                               reverse((reference["metrics"] * weights).sum(), previous.parameters(), "full_four_metrics")):
            self.close(left, right)
        self.assertEqual(work["linear_returned_mac"], 2182112)
        self.assertEqual(work["metric_scalar_returned"], 85129)
        self.assertEqual(fw["metric_scalar_returned"], 35128)

    def test_15_wrong_token_quality_does_not_determine_pixel_error(self):
        image = torch.zeros((1, 1, 64), dtype=torch.float64, requires_grad=True)
        target, token, label = torch.ones((1, 64), dtype=torch.float64), torch.tensor([[0]]), torch.tensor([1])
        work = ledger("pixel_unit", sm.new_work)
        pixel = sm._pixel(image, target, work, "wrong_token")
        quality = model.JointLowCost.reward(image, token, target, label)
        self.close(pixel, f64([[1.]]))
        self.close(quality, f64([[0.]]))
        self.close(reverse(pixel.sum(), [image], "pixel_image_gradient", retain=True)[0],
                   torch.full_like(image, -1 / 32))
        self.close(reverse(quality.sum(), [image], "wrong_token_quality_gradient")[0], torch.zeros_like(image))
        self.assertEqual(work["metric_scalar_returned"], 447)

    def test_16_full_snapshot_reuses_tree_and_refuses_insufficient_budgets(self):
        instance, args = fixture(2)
        values, work = full(instance, args)
        ref_work = dict(batch=2, planned_mac=1292864, returned_mac=0,
                        moment_exp_attempted=640, moment_exp=0, returned=False)
        WORK.append(dict(role="original_full_reference", work=ref_work))
        original = instance.objective(*args, objective_mode="root_moment_eta5")
        ref_work.update(returned_mac=1292864, moment_exp=640, returned=True)
        for name in ("quality", "macs", "utility", "route_mass", "root_moment_eta5"):
            self.assertTrue(torch.equal(values[name], original[name]))
        self.assertEqual(work["metric_scalar_returned"], 69936)
        one, args1 = fixture()
        self.rejected("selected_budget_before_forward", lambda: selected(one, args1, forward_mac_limit=32767))
        self.rejected("selected_greedy_not_allowed", lambda: selected(one, args1, greedy=True))
        self.rejected("full_budget_before_forward", lambda: full(one, args1, forward_mac_limit=646431))
