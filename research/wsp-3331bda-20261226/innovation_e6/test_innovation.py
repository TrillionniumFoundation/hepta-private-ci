import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from unittest import TestCase, main
from unittest.mock import patch
import edits as e
import plans as p
import evaluate as v
from scipy.optimize import minimize


class Check(TestCase):
    def test_projection(self):
        rng = e.np.random.default_rng(9302163)
        for _ in range(40):
            q = rng.normal(size=6)
            q[0] = 0.
            desired = int(rng.integers(1,4))
            mask = rng.random(6) > .5
            mask[[desired,0,4,5]] = True
            delta = e.projection(q, mask, desired)
            def slack(d):
                changed = q.copy()
                changed[1:4] += d
                return e.np.array([changed[desired]-changed[a]-e.MARGIN for a in range(6)
                                   if mask[a] and a != desired])
            self.assertGreaterEqual(slack(delta).min(), -1.e-13)
            opt = minimize(lambda d: .5*(d@d), e.np.zeros(3), method='SLSQP',
                           constraints=dict(type='ineq', fun=slack),
                           options=dict(ftol=1.e-11))
            self.assertTrue(opt.success)
            self.assertLess(abs(delta@delta-2*opt.fun), 1.e-8)
            h = rng.normal(size=49)
            W = e.rank_one(delta, h)
            noise = rng.normal(size=W.shape)
            noise -= e.rank_one(noise@h, h)
            self.assertTrue(e.np.allclose(W@h, delta))
            self.assertLess(e.np.linalg.norm(W), e.np.linalg.norm(W+noise))

    def test_rollback(self):
        public = e.worlds.sample(9302164,1,'pair')[0]
        public.update(read_delay=[2,1,1,1,1,1], read_price=[.12,.01]+[.05]*4)
        s = e.CTX.initial(public)
        before = ((2, e.NONE),(1, e.FAIL))
        audit, counts = [], e.Counter()
        with patch.object(p, 'force', side_effect=[{'staged': True}, ValueError('stale')]):
            self.assertEqual(p.swap(public,s,before,True,audit,counts),before)
        self.assertFalse(audit)
        self.assertEqual(counts['pair_rollback'],1)
        self.assertEqual(p.swap(public,s,before,False,audit,counts),((1,e.NONE),(2,e.FAIL)))
        for a in (e.FAIL,0,1):
            end, f = p.replay(public,s,((2,e.NONE),(1,a)))
            new, g = p.replay(public,s,((1,e.NONE),(2,a)))
            self.assertLess(g,f)
            self.assertEqual(p.comparable(end),p.comparable(new))
            self.assertEqual(e.BASE.predict(public,end),e.BASE.predict(public,new))
        self.assertEqual(e.sha256(e.codec.canonical(e.MODEL['network'])).hexdigest(),e.PIN)
        for block in (e.np.ones((1,49)), e.np.ones((3,49))*e.np.inf):
            with self.assertRaises(ValueError):
                e.write_rows(3,block)

    def test_equal_price_rounding(self):
        public = e.worlds.sample(v.TEST,341,'innovation_iid')[340]
        root = e.CTX.initial(public)
        old = ((1,-2),(1,-2),(2,-2),(1,-1),(3,-2),(2,-1))
        new = ((1,-2),(1,-2),(1,-2),(2,-1),(3,-2),(2,-1))
        d = lambda i: p.replay(public,root,new[:i])[1]-p.replay(public,root,old[:i])[1]
        self.assertEqual(d(4),e.F(-3,2**58))
        self.assertEqual(d(6),e.F(1,2**58))
        self.assertEqual(old,p.scheduled(public,old,{},True,[],e.Counter()))

    def test_consistency(self):
        test = e.worlds.sample(9302165,60,'checking')
        edits, info = e.fit([e.example(z) for z in test[:20]])
        self.assertLess(info['direct']['stationarity'],1.e-11)
        p.initialize(edits)
        count = 0
        for w in test[20:]:
            p.root_logit(w, True)
            _, rows, _, counters, _ = p.plan(w)
            count += counters['dual_committed']
            self.assertEqual(counters['dual_committed'],counters['belief_committed'])
            for path, slices in rows:
                self.assertEqual(slices[e.ARMS.index('belief')],slices[e.ARMS.index('dual')])
                self.assertEqual(slices[e.ARMS.index('schedule')][1],slices[e.ARMS.index('suffix')][1])
        self.assertGreater(count,0)
        actions = {():1}
        with self.assertRaises(AssertionError):
            p.check_policy(actions,(),4)

    def test_single_bias_and_separation(self):
        import confirm
        world = e.worlds.sample(5339648,1,'smoke')[0]
        with patch.object(e.context,'load_independent',side_effect=AssertionError('leak')):
            _,_,_,count,_,norm = confirm.generate(world)
        self.assertEqual(count['opportunities'],1)
        self.assertEqual(count['patches'],1)
        self.assertEqual(count['decoder_mismatch'],0)
        self.assertLess(norm,e.R2)
        actor = e.CTX.initial(world)
        target = next(i for i in (1,2)
                      if i != e.action(world,actor,e.BASE.predict(world,actor)))
        with patch.object(confirm.codec,'restore',wraps=e.codec.restore) as rollback:
            with patch.object(confirm.codec,'decode',side_effect=ValueError('simulated read failure')):
                with self.assertRaises(ValueError):
                    confirm.scalar(world,actor,target)
            # The codec can reject the input during validation before a candidate exists.
            self.assertEqual(rollback.call_count,0)
        with patch.object(confirm.codec,'restore',wraps=e.codec.restore) as rollback:
            with patch.dict(e.CTX.deploy,{'NumpyPolicy':lambda model: e.BASE}):
                with self.assertRaisesRegex(ValueError,'post-round'):
                    confirm.scalar(world,actor,target)
            self.assertEqual(rollback.call_count,1)

    def test_risk(self):
        F = e.F
        a = ({F(-1): F(1,10),F(1): F(9,10)},F(4,5),F(1),F(9,10))
        b = ({F(-2): F(1,100),F(1): F(99,100)},F(97,100),F(1),F(99,100))
        self.assertEqual(v.compare(a,b),(True,True,False,False))
        pooled = v.aggregate([a,b])
        ref = e.worlds.pool([dict(payoff=d[0],calls=d[2]) for d in [a,b]],F(1))
        self.assertEqual(pooled['J'],ref['J'])
        self.assertEqual(pooled['CVaR95'],ref['pooled_CVaR95'])
        weights = e.np.array([[1.,0.],[0.,1.],[.5,.5]]*3)
        actual = v.bootstrap([a,b],weights,pooled)
        expected = [float(v.aggregate(rows)['J']) for rows in ([a],[b],[a,b])]
        self.assertTrue(e.np.allclose(actual,expected*3))


if __name__ == '__main__':
    main()
