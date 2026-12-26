"""Independent full-graph checks of counterfactual states and the path scorer."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import study as c
import confirm as z
from study import g, CTX, BASE, MODEL, F, np, worlds, context

risk = worlds.risk


class CheckStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_worlds = worlds.sample(51723861, 32, 'causal_test_checks')
        train = worlds.sample(51723867, 16, 'causal_train_checks')
        cls.rank, _, cls.random = c.ranked(train)
        cls.models, _ = c.fit(train)
        cls.physics = c.physical_models()

    def test_observation(self):
        for p in self.test_worlds:
            s, t = c.successful(p)
            self.assertEqual(c.alternate(s), t)
            self.assertEqual(c.alternate(t), s)
            for x in [s, t]:
                a = c.encoded(p, x)
                self.assertTrue(np.array_equal(c.scores(c.evaluate(a)[1]), BASE.predict(p, x)['q']))
                donor = c.physical_features(p, x, BASE, BASE)
                self.assertTrue(np.array_equal(a, donor))

    def test_fee_direction(self):
        evidence = c.costs(self.test_worlds, self.models)
        self.assertLess(evidence['forward']['rms'], 1e-13)
        self.assertEqual(evidence['forward']['high_price_induces_READ'], 0)
        for label, slope in [('forward', -1.), ('clamp', 0.), ('reverse', 1.)]:
            self.assertAlmostEqual(evidence[label]['root_slopes'][1], slope)
            self.assertEqual(evidence[label]['after_switch'], 0)
        for p in self.test_worlds:
            for s in [CTX.initial(p), *c.successful(p)]:
                x = c.encoded(p, s)
                x[c.PRICE] = c.ANCHOR
                ref = c.evaluate(x)[1]
                for method in ('direct', 'adam'):
                    out = c.evaluate(x, self.models[method])[1]
                    self.assertLess(abs(out-ref).max(), 1e-13)

    def test_column_jacobian_and_optimum(self):
        train = worlds.sample(c.SEEDS['calibration'], 128, 'causal_train')
        models, info = c.fit(train)
        w = c.W[:, c.PRICE]
        direction = models['direct'].network['w1'][:, c.PRICE]-w
        blocks, target = [], []
        for pub in train:
            pub['read_price'][0] = c.ANCHOR
            for s in [CTX.initial(pub), *c.successful(pub)]:
                x = c.encoded(pub, s)
                h, _ = c.evaluate(x)
                block = c.V * (1-h*h)
                blocks.extend(block)
                target.extend([0, -int(s['tick']==0), 0, 0])
                d = np.zeros_like(x)
                d[c.PRICE] = 1e-5
                out = lambda x: c.evaluate(x, models['direct'])[1]
                observed = (out(x+d)-out(x-d))/(2e-5)
                np.testing.assert_allclose(observed, block @ (w+direction), rtol=0., atol=1e-9)
        blocks = np.array(blocks)
        normal = blocks.T @ (blocks @ (w+direction)-target) / len(target)
        multiplier = info['direct']['multiplier']
        self.assertGreater(multiplier, 0.)
        self.assertAlmostEqual(np.linalg.norm(direction)*(1+c.ANCHOR**2)**.5, 5/8, places=11)
        self.assertLess(abs(normal + (multiplier+2**-16)*direction).max(), 1e-13)

    def test_full_graph(self):
        qualified = [p for p in self.test_worlds if p['failure_probability'] > 0
                     and p['read_price'][0] != p['read_price'][1]]
        sample = [next(p for p in qualified if p['read_delay'][0] == d) for d in (1, 2)]
        plans = [c.plan(p, self.rank, self.random[12][0], self.physics, self.models) for p in sample]
        ids, _ = z.select(worlds.sample(c.SEEDS['calibration'], 128, 'causal_train'))
        for p, table, _ in plans:
            groups = dict(joint=ids, omit_joint=np.setdiff1d(self.rank, ids),
                          top12=self.rank[:12], opposite=self.rank, e6=self.rank[:0])
            _, alternative, _ = z.plan(p, groups, self.models)
            for label in alternative:
                if label in table:
                    self.assertEqual(table[label], alternative[label])
                table[label] = alternative[label]
        g.eval_init()
        for record in plans:
            p, table, _ = record
            with patch.object(g, 'LABELS', tuple(table)):
                ref = g.score(record)[0]
            for name, law in zip(c.ex.LAWS, (g.OWN, g.NOMINAL)):
                states, graph, posterior, _ = worlds.graph(CTX, BASE, law, c.ex.ENUM, p, MODEL)
                oracle = CTX.Oracle(p, law, MODEL['confusion'])
                aug = risk.augment(graph, states, Counter())
                keys = [context.canonical(s) for s in states]
                for arm in table:
                    actions = [table[arm].get(keys[i], 0) for i, fee in aug['keys']]
                    pmf = risk.policy_pmf(graph, posterior, aug, actions, Counter())
                    for field in ('payoff', 'calls'):
                        self.assertEqual(ref[name, arm][field], pmf[field])
                strategy, targets, _ = risk.teacher(graph, posterior, aug, F(1), Counter())
                for tick in (4, 6):
                    for start in (0, 1):
                        s, fee = c.failure_prefix(p, start, tick)
                        i = keys.index(context.canonical(s))
                        j = aug['index'][i, fee]
                        row = c.support(p, s, fee, oracle)
                        self.assertEqual(row[strategy[j]], max(row.values()))
                        scale, shift, base = risk.terms(fee, F(1))
                        self.assertEqual(row[0], base - risk.COST)
                        self.assertEqual(row[5]-row[0], scale*(2*posterior[i]-1-shift))
                        self.assertEqual(row[4]-row[0], scale*(1-2*posterior[i]-shift))
                        for a, target in enumerate(targets[j], 1):
                            if target is not None:
                                self.assertEqual((row[a]-row[0])/scale, target)

    def test_confirmation(self):
        d = json.loads((c.HERE/'confirmation.json').read_text())
        self.assertEqual(d['source'], sha256(Path(z.__file__).read_bytes()).hexdigest())
        self.assertEqual(d['first_sha256'], sha256((c.HERE/'results.json').read_bytes()).hexdigest())
        ids, trace = z.select(worlds.sample(c.SEEDS['calibration'], 128, 'causal_train'))
        self.assertEqual(ids.tolist(), d['signed_ids'])
        self.assertEqual(trace, d['calibration_loss_trace'])
        self.assertEqual(len(set(d['signed_ids'])), 12)
        for row in d['matched'].values():
            self.assertEqual(row['changed']+row['same'], 2*z.N)
        self.assertEqual(d['matched']['opposite']['hit'], d['matched']['opposite']['changed'])
        for e in d['evaluation'].values():
            for row in e['scores'].values():
                self.assertAlmostEqual(row['J'], row['mean'] - row['pooled_CVaR95']/4 - row['calls']/100)
        for p in worlds.sample(c.SEEDS['heldout'], 512, 'causal_test'):
            for state in c.successful(p):
                self.assertTrue(np.array_equal(BASE.predict(p, state)['q'],
                                              self.physics['raw'].predict(p, state)['q']))

    def test_result(self):
        data = json.loads((Path(__file__).parent/'results.json').read_text())
        self.assertEqual(data['script'], sha256(Path(c.__file__).read_bytes()).hexdigest())
        self.assertEqual(data['e6'], sha256(g.E6).hexdigest())
        self.assertFalse(data['smoke'] or data['adopted'])
        self.assertEqual(data['seeds'], c.SEEDS)
        o = data['observation']
        self.assertEqual(o['oriented_changed']+o['oriented_same'], 2*data['heldout'])
        self.assertEqual(o['patch']['all']['hit'], o['oriented_changed'])
        self.assertEqual(o['patch']['empty']['stayed'], o['oriented_changed'])
        for row in o['patch'].values():
            self.assertEqual(sum(row[k] for k in ('hit', 'stayed', 'other')), o['oriented_changed'])
        for e in data['evaluation'].values():
            for row in e['summary'].values():
                self.assertAlmostEqual(row['J'], row['mean'] - row['pooled_CVaR95']/4 - row['calls']/100)
                self.assertGreaterEqual(row['J']+1e-15, row['F_eta'])
            self.assertEqual(e['summary']['empty'], e['summary']['e6'])
            self.assertEqual(e['summary']['raw'], e['summary']['e6'])


if __name__ == '__main__':
    unittest.main()
