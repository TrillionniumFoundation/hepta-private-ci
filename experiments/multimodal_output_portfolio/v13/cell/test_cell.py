"""Independent consistency checks. Run with python3 -B -m unittest -v test_cell."""
import itertools
import math
import os
import unittest
from pathlib import Path

import numpy as np
import torch
from scipy.integrate import quad

import experiment as e
import report
import projection
import renewal
import frozen
import verify


class CellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_passage_and_reset_vs_killed_density(self):
        # Integrate the absorbing density instead of reusing the analytic CDF.
        for v, mu, sig in [(0., .35, .7), (.9, .8, .4), (.75, -1.4, .8), (-.2, .1, 1.3)]:
            dt, b = .5, 1.0
            d, scale = b-v, sig*math.sqrt(dt)
            def density(z):
                def g(m):
                    return math.exp(-.5*((z-m-mu*dt)/scale)**2)/(math.sqrt(2*math.pi)*scale)
                return g(v) - math.exp(2*mu*d/sig**2)*g(2*b-v)
            hit, surv, image = e.passage(*torch.tensor([d, mu, sig], dtype=torch.float64), dt)
            exact_surv = quad(density, -np.inf, b, epsabs=1e-12)[0]
            exact_reset = quad(lambda t: t*density(t), -np.inf, b, epsabs=1e-12)[0]
            self.assertAlmostEqual(float(hit), 1-exact_surv, 10)
            self.assertAlmostEqual(float(surv), exact_surv, 10)
            self.assertAlmostEqual(float((v+mu*dt)*surv-2*d*image), exact_reset, 10)

    def test_second_moment_and_renewal(self):
        mu, sig, b, dt = .35, .7, 1., .5
        p, m, v2 = renewal.kernel(0., dt, mu, sig, b)
        s = sig*math.sqrt(dt)
        def killed(x):
            g = lambda shift: math.exp(-.5*((x-mu*dt-shift)/s)**2)/(math.sqrt(2*math.pi)*s)
            return g(0.) - math.exp(2*mu*b/sig**2)*g(2*b)
        self.assertAlmostEqual(v2, quad(lambda x: x*x*killed(x), -np.inf, b)[0], 10)
        exact, collapsed = renewal.solve(24, dt, mu, sig, b)
        # Integrate the next event including the point mass at zero.
        q2 = p*p + quad(lambda x: renewal.kernel(x, dt, mu, sig, b)[0]*killed(x), -12., b)[0]
        self.assertAlmostEqual(q2, exact[1, 0], 10)
        self.assertAlmostEqual(renewal.kernel(m, dt, mu, sig, b)[0], collapsed[1, 0], 10)
        self.assertGreater(q2-collapsed[1, 0], .09)
        saved = report.read('renewal')
        np.testing.assert_allclose(exact, saved['exact'], atol=1e-12)
        np.testing.assert_allclose(collapsed, saved['collapsed'], atol=1e-12)

    def test_projection_and_vectorized_inference(self):
        saved = report.read('projection')
        for count, row in projection.constant().items():
            self.assertAlmostEqual(row['maximum_error'],
                                   saved['constant'][str(count)]['maximum_error'], 10)
        v, w = np.zeros((1, 1, 1)), np.ones((1, 1, 1))
        drift = saved['drifts'][0]
        rates = []
        for mu in drift:
            v, w, event = frozen.transition(v, w, np.array([[mu]]), np.array([[0.]]),
                                            np.array([.7]), np.array([1.]), 8)
            rates.append(float(event[0, 0]))
        np.testing.assert_allclose(rates, saved['projected']['8']['event_probabilities'][0], atol=1e-9)
        for label, result in saved['projected'].items():
            err = np.abs(np.array(result['event_probabilities'])-saved['bridge'])
            self.assertAlmostEqual(err.mean(), result['mae'], 12)
        self.assertLess(saved['projected']['64']['mae']+2*saved['simultaneous_radius'],
                        saved['projected']['0']['mae'])

    def test_edges_and_gradients(self):
        d = torch.tensor([-.7, 0., .1, .2, 1., 15.], dtype=torch.float64, requires_grad=True)
        mu = torch.tensor([0., 0., -1., .1, 2., -3.], dtype=torch.float64, requires_grad=True)
        sig = torch.tensor([.2, .1, .6, .3, .8, .5], dtype=torch.float64, requires_grad=True)
        p, q, image = e.passage(d, mu, sig, .5)
        torch.testing.assert_close(p+q, torch.ones_like(p))
        torch.testing.assert_close(p[:2], torch.ones_like(p[:2]))
        torch.testing.assert_close((image+q)[:2], torch.zeros_like(q[:2]))
        grads = torch.autograd.grad((p+image).sum(), (d, mu, sig))
        self.assertTrue(all(t.isfinite().all() for t in grads))

    def test_packet_risk_matches_all_sixteen_outcomes(self):
        prob = torch.tensor([[.1, .7, .6, .99], [0., 1., 1., 1.], [1.]*4], dtype=torch.float64)
        exact = torch.zeros(3, dtype=prob.dtype)
        for bits in itertools.product([0, 1], repeat=e.N):
            yes = torch.tensor(bits).bool()
            chance = torch.where(yes, prob, 1-prob).prod(-1)
            reward = sum(bits)/(2*e.N) + .5*all(bits)
            exact += math.exp(-e.BETA*reward)*chance
        torch.testing.assert_close(e.risk_factor(prob), exact, atol=1e-13, rtol=1e-13)

    def test_equal_start_and_causal_packet(self):
        params = []
        for mode in ('hepta', 'ordinary', 'steep', 'endpoint', 'hit_only'):
            torch.manual_seed(67)
            model = e.Sequence(mode, read='mean')
            params.append(torch.cat([p.detach().flatten() for p in model.parameters()]))
            x = torch.randn(3, e.N, e.BINS, 12)
            with torch.no_grad():
                y = model(x)
                x[:, -1] += torch.randn_like(x[:, -1])
                z = model(x)
                torch.testing.assert_close(y[:, :-1], z[:, :-1], rtol=0., atol=0.)
                self.assertFalse(torch.equal(y[:, -1], z[:, -1]))
                self.assertTrue(torch.equal(e.reverse_history(e.reverse_history(x)), x))
        self.assertTrue(all(torch.equal(params[0], q) for q in params[1:]))

    def test_frozen_replay_and_counterfactuals(self):
        result = verify.verify()
        self.assertEqual(result['frozen_replays'], len(e.SEEDS))
        self.assertEqual(result['interventions']['0']['changed'], 0)
        torch.manual_seed(612)
        net = e.Sequence('hepta', read='mean')
        x = torch.randn(4, e.N, e.BINS, 12)
        with torch.no_grad():
            torch.testing.assert_close(frozen.projected(net, x, 0), net(x),
                                       atol=1e-5, rtol=1e-5)

    def test_saved_packets_and_bootstrap(self):
        for key in ['pilot', 'reset_dev', 'mean_dev', 'memory_dev', 'primary', 'controls', 'longer']:
            case = report.read(key)
            fit = set(case['split']['fit'])
            held = np.array(case['split']['packets']).ravel().tolist()+case['split']['dropped']
            self.assertEqual(len(set(held)), len(held))
            if case['settings']['final']:
                self.assertEqual(fit, set(range(270)))
                self.assertEqual(set(held), set(range(370)))
            else:
                self.assertFalse(fit.intersection(held))
                self.assertEqual(fit.union(held), set(range(270)))
        summary = report.build()
        saved = report.read('summary')
        self.assertEqual(summary['selected'], 'mean_dev')
        for name, delta in summary['hepta_minus'].items():
            np.testing.assert_allclose(delta['interval'], saved['hepta_minus'][name]['interval'],
                                       rtol=0., atol=1e-12)
        self.assertEqual(summary['models'], saved['models'])

    @unittest.skipUnless(os.getenv('CELL_WHEEL'), 'set CELL_WHEEL to verify raw source and SVC')
    def test_recreate_inputs_and_baseline(self):
        for final, name in [(False, 'pilot'), (True, 'primary')]:
            tensors, split = e.prepare(Path(os.environ['CELL_WHEEL']), final)
            case = report.read(name)
            self.assertEqual(case['split'], split)
            self.assertEqual(tensors[-1].tolist(), case['truth'])
            self.assertTrue(all(t.isfinite().all() for t in tensors))
            for k, entry in e.baseline(tensors).items():
                self.assertEqual(entry['predictions'], case['baseline'][k]['predictions'])


if __name__ == '__main__':
    unittest.main()
