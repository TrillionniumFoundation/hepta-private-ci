"""Finite synthetic tests only; no checkpoints, dataset, optimizer or training.
Root supplies the fixed Torch epoch and immutable production/reference modules.
"""
import json
import math
import unittest

import numpy as np
import torch

import model
import reference_model
import selected_leaf as selected

DTYPE = torch.float64
SELECTED_WORK = []
REFERENCE_CALLS = []
AD_CALLS = []


def tensor(value, grad=False):
    return torch.tensor(value, dtype=DTYPE, requires_grad=grad)


def arrays(batch=2):
    generator = {}
    for index, (name, shape) in enumerate(model.GENERATOR_SHAPES.items()):
        value = ((np.arange(math.prod(shape), dtype=np.float64) + index) % 23 - 11) / 512
        generator[name] = value.reshape(shape)
    actor = dict(standard_weight=((np.arange(288, dtype=np.float64) % 13 - 6) / 256).reshape(96, 3),
                 standard_bias=np.array([-0.125, 0.0, 0.125], dtype=np.float64),
                 mean=np.zeros(96, dtype=np.float64), scale=np.ones(96, dtype=np.float64))
    image = (np.arange(batch * 64, dtype=np.float64).reshape(batch, 64) % 17) / 16
    x = np.concatenate((image, np.tile(np.arange(64, dtype=np.float64) % 2, (batch, 1))), axis=1)
    label = np.resize(np.array([1, 7, 3, 9], dtype=np.int64), batch)
    return generator, actor, (torch.from_numpy(x), torch.from_numpy(image.copy()), torch.from_numpy(label))


class NoFullTree(model.JointLowCost):
    def tree(self, *args, **kwargs):
        raise AssertionError("selected_evaluator_called_full_tree")

    def objective(self, *args, **kwargs):
        raise AssertionError("selected_evaluator_called_full_objective")


class FailingLinear(NoFullTree):
    def linear(self, name, value):
        if name == "image_refiner.2":
            raise RuntimeError("injected_selected_linear")
        return super().linear(name, value)


def setup(batch=2, arm="joint", kind=NoFullTree):
    generator, actor, args = arrays(batch)
    current, reference = kind(generator, actor), reference_model.JointLowCost(generator, actor)
    current.set_arm(arm); reference.set_arm(arm)
    return current, reference, args


def proposals(batch, concentrated=False):
    counts = selected.balanced_counts(batch)
    if concentrated:
        for width, count in zip(model.WIDTHS, counts):
            minimum = (selected.DENOMINATOR + 8 * width - 1) // (8 * width)
            count.fill_(minimum)
            count[:, 0] = selected.DENOMINATOR - minimum * (width - 1)
    return counts


def words_for(counts, indices):
    return tuple((count.cumsum(-1) - count).gather(1, index)
                 + count.gather(1, index) // 2 for count, index in zip(counts, indices))


def index_plan(batch, sizes):
    return tuple((torch.arange(n, dtype=torch.int64)[None, :].repeat(batch, 1) * 17 + 3) % width
                 for width, n in zip(model.WIDTHS, sizes))


def run_selected(current, args, counts, words, **kwargs):
    work = selected.new_work()
    SELECTED_WORK.append(dict(role="selected_call", work=work))
    result = selected.selected_moment(current, *args, counts, words, work=work, **kwargs)
    return result, work


def reference_leaves(reference, args):
    event = dict(contexts=len(args[0]), planned_linear_mac=646432 * len(args[0]),
                 planned_moment_exp=320 * len(args[0]), returned=False)
    REFERENCE_CALLS.append(event)
    tree = reference.tree(args[0])
    mass = reference.terminal_mass(tree, reference.action_probabilities(tree))
    quality = reference.flat_rewards(tree, args[1], args[2])
    moment = reference_model._root_moment_eta5(mass, quality, reference.costs)
    event["returned"] = True
    return mass, quality, moment



def reference_default(reference, args):
    event = dict(contexts=len(args[0]), planned_linear_mac=646432 * len(args[0]),
                 planned_moment_exp=0, returned=False, role="default_objective")
    REFERENCE_CALLS.append(event)
    result = reference.objective(*args)
    event["returned"] = True
    return result


def gradients(loss, parameters, **kwargs):
    event = dict(parameter_tensors=len(parameters), returned=False)
    AD_CALLS.append(event)
    result = torch.autograd.grad(loss, parameters, **kwargs)
    event["returned"] = True
    return result


def importance(mass, quality, cost, proposal):
    work = selected.new_work()
    entry = dict(role="importance_unit", work=work, returned=False)
    SELECTED_WORK.append(entry)
    result = selected._importance_term(mass, quality, cost, proposal, work)
    entry["returned"] = True
    return result


class SelectedLeafTests(unittest.TestCase):
    def close(self, actual, expected, rtol=2e-11, atol=2e-12):
        self.assertTrue(math.isfinite(float(actual)) and math.isfinite(float(expected)))
        self.assertTrue(math.isclose(float(actual), float(expected), rel_tol=rtol, abs_tol=atol),
                        (float(actual), float(expected)))

    def tensors_close(self, actual, expected, rtol=2e-10, atol=2e-11):
        self.assertEqual(tuple(actual.shape), tuple(expected.shape))
        self.assertTrue(bool(torch.isfinite(actual).all()) and bool(torch.isfinite(expected).all()))
        self.assertTrue(torch.allclose(actual, expected, rtol=rtol, atol=atol))

    def test_01_support_boundaries_and_explicit_rng(self):
        current, _, args = setup()
        counts = proposals(2, concentrated=True)
        indices = tuple(torch.arange(width)[None, :].repeat(2, 1) for width in model.WIDTHS)
        words = tuple(count.cumsum(-1) - 1 for count in counts)
        batch, plans = selected._plan(*args, counts, words)
        self.assertEqual(batch, 2)
        for width, count, expected, (index, chosen, q) in zip(model.WIDTHS, counts, indices, plans):
            self.assertTrue(torch.equal(index, expected))
            self.assertTrue(torch.equal(chosen, count))
            self.assertTrue(bool((q >= 1 / (8 * width)).all()))
            self.assertFalse(q.requires_grad)
        before = torch.random.get_rng_state().clone()
        g1 = torch.Generator(device="cpu").manual_seed(42)
        g2 = torch.Generator(device="cpu").manual_seed(42)
        a = selected.make_words(g1, 2, (1, 2, 3, 4, 5))
        b = selected.make_words(g2, 2, (1, 2, 3, 4, 5))
        self.assertTrue(all(torch.equal(x, y) for x, y in zip(a, b)))
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))

    def test_02_selected_values_match_full_tree(self):
        current, reference, args = setup()
        counts = proposals(2, concentrated=True)
        indices = tuple(torch.tensor([[0, width - 1, min(width - 1, 17)],
                                      [min(width - 1, 7), 0, width - 1]], dtype=torch.int64)
                        for width in model.WIDTHS)
        result, _ = run_selected(current, args, counts, words_for(counts, indices))
        mass, quality, _ = reference_leaves(reference, args)
        offset = 0
        for route, width, index in zip(model.ROUTES, model.WIDTHS, indices):
            row = result["strata"][route]
            self.assertTrue(torch.equal(row["leaf"], index))
            self.tensors_close(row["mass"], mass.gather(1, offset + index))
            self.tensors_close(row["quality"], quality.gather(1, offset + index))
            self.assertTrue(torch.equal(row["physical_cost"], reference.costs[offset + index]))
            offset += width

    def test_03_no_full_tree_and_per_operator_mac(self):
        current, _, args = setup()
        counts, sizes = proposals(2), (1, 2, 3, 4, 5)
        result, work = run_selected(current, args, counts, words_for(counts, index_plan(2, sizes)))
        self.assertEqual(work["planned_mac"], 210560)
        self.assertEqual(work["linear_returned_mac"], 210560)
        self.assertEqual(work["moment_exp_returned_elements"], 30)
        expected = [("draft/encoder.0", 2 * 128 * 32),
                    ("draft/encoder.2", 2 * 32 * 16),
                    ("draft/text_head", 2 * 16 * 10),
                    ("draft/image_head", 2 * 16 * 64)]
        for route, n in zip(model.ROUTES, sizes):
            expected.append((route + "/actor0", 2 * n * 96 * 3))
            if route in ("T", "TI"):
                expected.extend([(route + "/text_refiner.0", 2 * n * 90 * 32),
                                 (route + "/text_refiner.2", 2 * n * 32 * 10),
                                 (route + "/actor_t", 2 * n * 96 * 3)])
                if route == "TI":
                    expected.extend([(route + "/image_refiner.0", 2 * n * 90 * 32),
                                     (route + "/image_refiner.2", 2 * n * 32 * 64)])
            elif route in ("I", "IT"):
                expected.extend([(route + "/image_refiner.0", 2 * n * 90 * 32),
                                 (route + "/image_refiner.2", 2 * n * 32 * 64),
                                 (route + "/actor_i", 2 * n * 96 * 3)])
                if route == "IT":
                    expected.extend([(route + "/text_refiner.0", 2 * n * 90 * 32),
                                     (route + "/text_refiner.2", 2 * n * 32 * 10)])
        self.assertEqual([(e["name"], e["mac"]) for e in work["linear_events"]], expected)
        self.assertTrue(work["completed"] and all(e["returned"] for e in work["linear_events"]))
        self.assertIsNone(work["first_error"])
        self.assertEqual(tuple(result["estimated_moment"].shape), (2,))

    def test_04_full_support_expectation_and_all_parameter_gradients(self):
        for arm in ("actor_only", "generator_only", "joint"):
            with self.subTest(arm=arm):
                current, reference, args = setup(arm=arm)
                counts = proposals(2, concentrated=True)
                all_leaves = tuple(torch.arange(width)[None, :].repeat(2, 1) for width in model.WIDTHS)
                result, work = run_selected(current, args, counts, words_for(counts, all_leaves), arm=arm)
                expected = sum((row["importance_moment"] * row["proposal"]).sum(-1)
                               for row in result["strata"].values())
                _, _, full = reference_leaves(reference, args)
                self.tensors_close(expected, full)
                active = [(n, p) for n, p in current.named_parameters() if p.requires_grad]
                original = dict(reference.named_parameters())
                got = gradients(expected.mean(), [p for _, p in active], allow_unused=True)
                wanted = gradients(full.mean(), [original[n] for n, _ in active], allow_unused=True)
                for (name, _), a, b in zip(active, got, wanted):
                    with self.subTest(parameter=name):
                        self.assertEqual(a is None, b is None)
                        if a is not None:
                            self.tensors_close(a, b)
                self.assertEqual(work["linear_returned_mac"], 2 * 2182112)
                self.assertEqual(work["moment_exp_returned_elements"], 640)

    def test_05_one_leaf_each_stratum_independent_scalar_formula(self):
        current, reference, args = setup()
        counts = proposals(2, concentrated=True)
        indices = index_plan(2, (1, 1, 1, 1, 1))
        result, work = run_selected(current, args, counts, words_for(counts, indices))
        mass, quality, _ = reference_leaves(reference, args)
        expected = []
        for x in range(2):
            terms, offset = [], 0
            for width, count, index in zip(model.WIDTHS, counts, indices):
                leaf = int(index[x, 0])
                p, reward, cost = float(mass[x, offset + leaf].detach()), float(quality[x, offset + leaf].detach()), float(reference.costs[offset + leaf])
                terms.append(p * math.exp(-5 * (reward - 5e-6 * cost))
                             * selected.DENOMINATOR / int(count[x, leaf]))
                offset += width
            expected.append(math.fsum(terms))
        self.tensors_close(result["estimated_moment"].detach(), tensor(expected))
        self.close(result["loss"].detach(), math.fsum(expected) / 2)
        self.assertEqual(work["linear_returned_mac"], 65536)
        self.assertEqual(work["moment_exp_returned_elements"], 10)

    def test_06_probability_gradient_and_stopped_proposal(self):
        z = tensor(0.3, True)
        p = z.sigmoid()
        mass = torch.stack((p, 1 - p))
        q = tensor([0.25, 0.75], True)
        term = importance(mass, tensor([0.2, 0.8]), tensor([0.0, 0.0]), q)
        loss = (q.detach() * term).sum()
        dz, dq = gradients(loss, [z, q], allow_unused=True)
        probability = 1 / (1 + math.exp(-0.3))
        self.close(dz, probability * (1 - probability) * (math.exp(-1) - math.exp(-4)))
        self.assertIsNone(dq)
        self.assertNotEqual(float(dz), 0)

    def test_07_reward_gradient(self):
        z = tensor(0.4, True)
        q = tensor([0.75, 0.25])
        term = importance(tensor([0.25, 0.75]), torch.stack((z, z.new_tensor(0.7))),
                          tensor([0.0, 0.0]), q)
        dz, = gradients((q * term).sum(), [z])
        self.close(dz, -1.25 * math.exp(-2))
        self.assertLess(float(dz), 0)

    def test_08_fixed_cost_probability_gradient(self):
        z = tensor(-0.2, True)
        p, q = z.sigmoid(), tensor([0.25, 0.75])
        mass, costs = torch.stack((p, 1 - p)), tensor([6080.0, 14496.0])
        term = importance(mass, tensor([0.5, 0.5]), costs, q)
        dz, = gradients((q * term).sum(), [z], retain_graph=True)
        dc, = gradients((mass * costs).sum(), [z])
        probability = 1 / (1 + math.exp(0.2))
        dp = probability * (1 - probability)
        oracle = dp * (math.exp(-5 * (0.5 - 5e-6 * 6080))
                       - math.exp(-5 * (0.5 - 5e-6 * 14496)))
        self.close(dz, oracle)
        self.close(dc, dp * (6080 - 14496))
        self.assertFalse(costs.requires_grad)
        self.assertNotEqual(float(dz), 0)

    def test_09_sample_count_weighted_context_batches(self):
        current, _, args = setup(batch=4)
        counts = proposals(4, concentrated=True)
        indices = index_plan(4, (1, 1, 1, 1, 1))
        words = words_for(counts, indices)
        full, _ = run_selected(current, args, counts, words)
        parts = []
        for cut in (slice(0, 1), slice(1, None)):
            part, _ = run_selected(current, tuple(a[cut] for a in args),
                                   tuple(c[cut] for c in counts), tuple(w[cut] for w in words))
            parts.append(part["loss"])
        weighted = (parts[0] + 3 * parts[1]) / 4
        self.close(full["loss"].detach(), weighted.detach())
        parameters = [p for p in current.parameters() if p.requires_grad]
        a = gradients(full["loss"], parameters, allow_unused=True)
        b = gradients(weighted, parameters, allow_unused=True)
        for x, y in zip(a, b):
            self.assertEqual(x is None, y is None)
            if x is not None:
                self.tensors_close(x, y)

    def test_10_original_default_and_state_are_unchanged(self):
        current, reference, args = setup(kind=model.JointLowCost)
        before_state = {n: t.detach().clone() for n, t in current.state_dict().items()}
        before_rng = torch.random.get_rng_state().clone()
        before = reference_default(current, args)
        counts = proposals(2)
        run_selected(current, args, counts, words_for(counts, index_plan(2, (1, 1, 1, 1, 1))))
        after, original = reference_default(current, args), reference_default(reference, args)
        self.assertEqual(set(before), set(after))
        self.assertEqual(set(before), set(original))
        for name in before:
            self.assertTrue(torch.equal(before[name], after[name]), name)
            self.assertTrue(torch.equal(before[name], original[name]), name)
        left = [(n, p) for n, p in current.named_parameters() if p.requires_grad]
        right = dict(reference.named_parameters())
        a = gradients(-after["utility"].mean(), [p for _, p in left], allow_unused=True)
        b = gradients(-original["utility"].mean(), [right[n] for n, _ in left], allow_unused=True)
        for x, y in zip(a, b):
            self.assertEqual(x is None, y is None)
            if x is not None:
                self.assertTrue(torch.equal(x, y))
        self.assertTrue(all(torch.equal(t, before_state[n]) for n, t in current.state_dict().items()))
        self.assertTrue(torch.equal(before_rng, torch.random.get_rng_state()))

    def test_11_invalid_contracts_reject_before_forward(self):
        current, _, args = setup()
        counts = proposals(2)
        words = words_for(counts, index_plan(2, (1, 1, 1, 1, 1)))
        variants = []
        bad = tuple(c.clone() for c in counts); bad[0][0, 0] = 0
        variants.append((args, bad, words, {}, "proposal_support_floor"))
        bad = tuple(c.clone() for c in counts); bad[0][0, 0] += 1
        variants.append((args, bad, words, {}, "proposal_count_sum"))
        bad_words = tuple(w.clone() for w in words); bad_words[0][0, 0] = selected.DENOMINATOR
        variants.append((args, counts, bad_words, {}, "draw_range"))
        variants.append((args, counts[:-1], words, {}, "five_route_plans"))
        variants.append((args, counts, (words[0][:, :0], *words[1:]), {}, "draw_shape"))
        variants.append((args, (counts[0].to(DTYPE), *counts[1:]), words, {}, "proposal_count_shape"))
        target = args[1].clone(); target[0, 0] = float("nan")
        variants.append(((args[0], target, args[2]), counts, words, {}, "input_domain"))
        variants.append((args, counts, words, {"static": True}, "stochastic_dynamic_tree_only"))
        variants.append((args, counts, words, {"greedy": True}, "stochastic_dynamic_tree_only"))
        variants.append((args, counts, words, {"arm": "static_T"}, "dynamic_training_arm"))
        variants.append((args, counts, words, {"arm": "actor_only"}, "training_arm_flags"))
        for arguments, c, u, options, message in variants:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    run_selected(current, arguments, c, u, **options)
                work = SELECTED_WORK[-1]["work"]
                self.assertEqual(work["linear_attempted_mac"], 0)
                self.assertFalse(work["completed"])
                self.assertEqual(work["first_error"]["type"], "ValueError")

    def test_12_budget_and_partial_failure_ledger(self):
        current, _, args = setup()
        counts = proposals(2)
        words = words_for(counts, index_plan(2, (1, 1, 1, 1, 1)))
        with self.assertRaisesRegex(ValueError, "forward_plan_exceeds_budget"):
            run_selected(current, args, counts, words, forward_mac_limit=65535)
        rejected = SELECTED_WORK[-1]["work"]
        self.assertEqual(rejected["planned_mac"], 65536)
        self.assertEqual(rejected["linear_attempted_mac"], 0)
        failing, _, _ = setup(kind=FailingLinear)
        with self.assertRaisesRegex(RuntimeError, "injected_selected_linear"):
            run_selected(failing, args, counts, words)
        work = SELECTED_WORK[-1]["work"]
        self.assertEqual(len(work["linear_events"]), 15)
        self.assertEqual(sum(e["returned"] for e in work["linear_events"]), 14)
        self.assertEqual(work["linear_events"][-1]["name"], "TI/image_refiner.2")
        self.assertEqual(work["linear_attempted_mac"] - work["linear_returned_mac"], 4096)
        self.assertEqual(work["moment_exp_returned_elements"], 4)
        self.assertFalse(work["completed"])
        self.assertEqual(work["first_error"], dict(type="RuntimeError", message="injected_selected_linear"))


if __name__ == "__main__":
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(SelectedLeafTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    calls = [row["work"] for row in SELECTED_WORK if row["role"] == "selected_call"]
    units = [row for row in SELECTED_WORK if row["role"] == "importance_unit"]
    observed = dict(selected_calls=len(calls), selected_completed=sum(w["completed"] for w in calls),
        importance_units=len(units), reference_calls=len(REFERENCE_CALLS), reverse_calls=len(AD_CALLS),
        attempted_mac=sum(w["linear_attempted_mac"] for w in calls),
        returned_mac=sum(w["linear_returned_mac"] for w in calls),
        moment_exp_returned=sum(row["work"]["moment_exp_returned_elements"] for row in SELECTED_WORK),
        reference_returned_mac=sum(e["planned_linear_mac"] for e in REFERENCE_CALLS if e["returned"]),
        reference_moment_exp=sum(e["planned_moment_exp"] for e in REFERENCE_CALLS if e["returned"]))
    expected = dict(selected_calls=23, selected_completed=10, importance_units=3, reference_calls=8,
        reverse_calls=14, attempted_mac=13907008, returned_mac=13902912,
        moment_exp_returned=2050, reference_returned_mac=10342912, reference_moment_exp=3200)
    passed = result.wasSuccessful() and result.testsRun == 12 and observed == expected
    print(json.dumps(dict(schema="hepta.selected-leaf.synthetic-test-work.v1",
        tests_run=result.testsRun, passed=passed, observed=observed, expected=expected,
        selected_and_unit_work=SELECTED_WORK, reference_calls=REFERENCE_CALLS,
        reverse_calls=AD_CALLS, optimizer_updates=0, checkpoints_or_training_data_read=False,
        scope="synthetic numerical tests; not a training or physical qualification"), sort_keys=True), flush=True)
    raise SystemExit(0 if passed else 1)
