"""Independent finite-history, fixed-plan, media and bit-plane checks."""

from itertools import product
import unittest

import numpy as np

import experiment
import plan
import prefix


def exhaustive(service, costs, metrics, greedy=False):
    """Expand every ordered success/failure history. No merged DAG states."""
    def visit(tier, weights, age):
        index = np.ravel_multi_index(tier, (3,)*4)
        rank = value = costs[index]
        result = metrics[index].copy()
        action = -1
        if age == 4:
            return value, result, action
        for m in range(4):
            if tier[m] == 2:
                continue
            local, future = 0., 0.
            mix = np.zeros_like(result)
            for hit in (False, True):
                next_tier = list(tier)
                next_tier[m] += int(hit)
                child_weights = weights * (service[:, m] if hit else 1-service[:, m])
                if not child_weights.sum():
                    continue
                prob = child_weights.sum() / weights.sum()
                later, observed, _ = visit(next_tier, child_weights, age+1)
                future += prob*later
                local += prob*costs[np.ravel_multi_index(next_tier, (3,)*4)]
                mix += prob*observed
            objective = local if greedy else future
            if objective < rank-1e-14:
                mix[2] += 1
                rank, value, result, action = objective, future, mix, m
        return value, result, action
    return visit([0]*4, np.array([.5, .5]), 0)


def schedule_law(order, retry, service):
    """Integrate 2 regimes x 16 tapes. Inactive tape positions have fair bits."""
    pmf = np.zeros((3,)*4)
    for regime in service:
        for tape in product((0, 1), repeat=4):
            mass, cursor = .5, 0
            done = [0]*4
            for bit in tape:
                if cursor >= len(order):
                    mass *= .5
                    continue
                m = order[cursor]
                mass *= regime[m] if bit else 1-regime[m]
                done[m] = min(2, done[m]+bit)
                cursor += int(bit or not retry)
            pmf[tuple(done)] += mass
    return pmf.ravel()


class PlanTests(unittest.TestCase):
    def test_dynamic_and_myopic_against_ordered_trees(self):
        rng = np.random.default_rng(19357)
        costs = rng.random((3, 81))
        stats = np.stack([costs, rng.random((3, 81)), np.zeros_like(costs)], -1)
        for service in (plan.PROB, np.ones((2, 4)),
                        np.array([[1., 0., .8, .1], [0., 1., .1, .8]])):
            for greedy in (False, True):
                graph = plan.lattice(service)
                value, actual, choice = plan.solve(graph, costs, stats, greedy, capture=3)
                for i in range(3):
                    best, paid, act = exhaustive(service, costs[i], stats[i], greedy)
                    np.testing.assert_allclose(actual[i], paid, atol=1e-13)
                    self.assertEqual(choice[plan.EMPTY, plan.EMPTY][i], act)
                    np.testing.assert_allclose(value[i], best, atol=1e-13)

    def test_stop_on_tie_and_never_buy_useless_slot(self):
        cost = np.ones((2, 81))
        actual = np.zeros((2, 81, 3))
        for service in (plan.PROB, np.zeros((2, 4))):
            value, outcome, policy = plan.solve(plan.lattice(service), cost, actual, capture=2)
            np.testing.assert_array_equal(value, [1, 1])
            np.testing.assert_array_equal(outcome, 0)
            np.testing.assert_array_equal(policy[plan.EMPTY, plan.EMPTY], [-1, -1])

    def test_regime_persists_across_failures(self):
        graph = plan.lattice()
        after = graph[plan.EMPTY, (1, 0, 0, 0)]
        p = {m: prob for m, prob, *_ in after}
        weights = (1-plan.PROB[:, 0]) / (1-plan.PROB[:, 0]).sum()
        np.testing.assert_allclose([p[k] for k in range(4)], weights @ plan.PROB)
        self.assertGreater(p[2], plan.PROB[:, 2].mean())

    def test_every_count_allocation_and_retry_queue(self):
        counts, queues, equal = plan.open_plans()
        plans = [tuple(k for k in range(4) for _ in range(n[k]))
                 for n in product(range(5), repeat=4) if sum(n) <= 4]
        retries = [s for size in range(5) for s in product(range(4), repeat=size)
                   if all(s.count(k) <= 2 for k in range(4))]
        for rows, orderings, retry in ((counts, plans, False), (queues, retries, True)):
            pmf = [schedule_law(s, retry, plan.PROB) for s in orderings]
            np.testing.assert_allclose(rows, pmf, atol=1e-14)
            np.testing.assert_allclose(rows.sum(1), 1., atol=1e-14)
        np.testing.assert_allclose(equal, schedule_law((0, 1, 2, 3), False, plan.PROB))


class MediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        experiment.torch.set_num_threads(1)
        generator = experiment.Portfolio(experiment.ROOT.parent / 'joint/checkpoint.json')
        cls.raw = [t.double().numpy() for t in generator.tables]
        cls.decoder = plan.Decoder(cls.raw)
        cls.centers = [plan.Decoder.finish(m, t) for m, t in enumerate(cls.raw)]
        cls.coded = prefix.Prefix(cls.raw, prefix.MARGIN)

    def test_incremental_svd_projection_and_full_reconstruction(self):
        for m, t in enumerate(self.raw):
            initial = t.mean(0)
            # Compute the orthogonal projection directly from the Gram matrix.
            _, basis = np.linalg.eigh((t-initial).T @ (t-initial))
            state = None
            for j, size in enumerate((2, 4, t.shape[1])):
                keep = basis[:, -size:]
                expected = initial + (t-initial) @ keep @ keep.T
                state = self.decoder.update(m, np.arange(64), j, state)
                # Degenerate singular spaces need not have the same basis.
                np.testing.assert_allclose(np.linalg.norm(state-t), np.linalg.norm(expected-t),
                                           atol=2e-10, rtol=1e-10)
            np.testing.assert_allclose(state, t, atol=2e-10)

    def test_only_successful_requested_packets_change_media(self):
        for decoder in (self.decoder, self.coded):
            arrays = list(decoder.tiers())
            for bits in product((False, True), repeat=4):
                sequence = iter([0, 2, 2, 3])
                tape = iter(bits)
                outputs, tier, failures = decoder.run(
                    23, lambda x, f: next(sequence), lambda m: next(tape))
                self.assertEqual(tier, (int(bits[0]), 0, sum(bits[1:3]), int(bits[3])))
                np.testing.assert_array_equal(np.add(tier, failures), [1, 0, 2, 1])
                for m, y in enumerate(outputs):
                    np.testing.assert_allclose(y, arrays[m][tier[m], 23], atol=1e-11)
            calls = []
            with self.assertRaises(ValueError):
                decoder.run(23, lambda x, f: 1, lambda m: calls.append(m) or True)
            self.assertEqual(calls, [1, 1])

    def test_prefix_digits_and_every_pairwise_margin(self):
        for m, symbols in enumerate(self.coded.layers):
            target = self.centers[m]
            state = None
            integer = np.zeros_like(target)
            for j, digits in enumerate(symbols):
                self.assertTrue(((digits >= 0) & (digits < 4)).all())
                integer = 4*integer + digits
                raw = integer / (2**(2*(j+1))-1)
                if m == 1:
                    raw = 2*raw-1
                state = self.coded.update(m, np.arange(64), j, state)
                np.testing.assert_allclose(state, raw, atol=1e-14)
                if m == 0:
                    normed = self.coded.finish(0, state).reshape(64, 4, 8)
                    np.testing.assert_allclose(normed.sum(2), 1.)
                    self.assertTrue((normed > 0).all())
                    continue
                error = ((state[:, None]-target[None])**2).sum(2)
                separation = ((target[:, None]-target[None])**2).sum(2)
                gap = error - np.diag(error)[:, None]
                self.assertGreaterEqual(float((gap-prefix.MARGIN*separation).min()), -2e-7)

    def test_coarse_choice_against_exhaustive_constrained_candidates(self):
        targets = np.array([[.15], [.158]])
        words, changes = prefix.compile_head(2, targets, prefix.MARGIN)
        self.assertTrue(changes)
        for key, target in enumerate(targets[:, 0]):
            other = targets[1-key, 0]
            candidates = []
            for word in range(64):
                values = np.array([(word//16)/3, (word//4)/15, word/63])
                loss = np.square(values-target)
                allowed = (np.square(values-other)-loss >= prefix.MARGIN*(target-other)**2).all()
                candidates.append((loss.sum(), word, allowed))
            reps = [min(candidates[i:i+16]) for i in range(0, 64, 16)]
            expected = min(item for item in reps if item[2])
            self.assertEqual(int(words[key, 0]), expected[1])

    def test_dual_reference_every_exit(self):
        from model import train as spectral
        x, y, ids = experiment.train.make("train")
        _, anchors, _ = spectral([v.double().numpy() for v in x],
                                 [v.double().numpy() for v in y], ids.numpy())
        coded = prefix.Prefix(self.raw, prefix.MARGIN, anchors)
        external = [v.double().numpy() for v in experiment.train.dictionary("cpu")[1]]
        for m, levels in enumerate(coded.tiers()):
            for level in levels:
                for ref in (self.centers, anchors, external):
                    target = ref[m]
                    if m == 0:
                        tokens = target.reshape(64, 4, 8).argmax(2)
                        distance = -np.log(level.reshape(64, 4, 8)[:, np.arange(4), tokens]).sum(2)
                    else:
                        distance = ((level[:, None] - target[None])**2).sum(2)
                        if ref is not external:
                            separation = ((target[:, None]-target[None])**2).sum(2)
                            margin = distance - np.diag(distance)[:, None]
                            self.assertTrue(np.all(margin >= prefix.MARGIN*separation-2e-7))
                    np.testing.assert_array_equal(distance.argmin(1), np.arange(64))

    def test_restricted_candidate_infeasibility_differs_from_full_six_bits(self):
        # Under four representatives, a viable suffix can be discarded. The
        # full-domain witness below shows why a failure has restricted scope.
        targets = np.array([[.20], [.21]])
        with self.assertRaises(ArithmeticError):
            prefix.compile_head(2, targets, prefix.MARGIN)
        for i, word in enumerate((12, 16)):
            y = np.array([(word//16)/3, (word//4)/15, word/63])
            gap = (y-targets[1-i, 0])**2 - (y-targets[i, 0])**2
            self.assertTrue(np.all(gap >= prefix.MARGIN*.01**2))

    def test_planning_independent_of_external_settlement(self):
        # Alter truths and score templates only. Check all model-side outputs.
        prior = np.random.default_rng(54).dirichlet(np.ones(64), size=7)
        truth = prior.argmax(1)
        reference = [t.double().numpy() for t in experiment.train.dictionary('cpu')[1]]
        def measure(ids, targets):
            return experiment.measure(prior, ids, self.raw, targets, plan.PROB, self.decoder)
        a = measure(truth, reference)
        b = measure((truth+1) % 64, [np.roll(v, 2, axis=0) for v in reference])
        for k in ['predicted_feedback_ce', 'min_model_advantage', 'first', 'checked_calls']:
            self.assertEqual(a[k], b[k])
        self.assertEqual(a["checked"], len(prior))
        self.assertNotEqual(a['methods']['feedback']['ce'], b['methods']['feedback']['ce'])


if __name__ == '__main__':
    unittest.main()
