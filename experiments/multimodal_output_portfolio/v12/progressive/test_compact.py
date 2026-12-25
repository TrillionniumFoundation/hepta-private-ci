"""Regression tests for the compact feedback controller and service integration."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import compact as c
from compact import np, torch


class Compact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.g = c.load(c.oracle)
        cls.record = json.loads(Path(__file__).with_name("compact.json").read_bytes())
        cls.one, cls.emp = [c.restore(cls.record["controllers"][k]) for k in ("one_hot","empirical")]

    def test_bits(self):
        # Independent decoder: read a string of bits rather than shifts across two bytes.
        for blob in (self.one, self.emp):
            self.assertEqual(len(blob),360)
            bits = "".join(f"{x:08b}"[::-1] for x in blob)
            a = np.array([int(bits[i:i+3][::-1],2) for i in range(0,len(bits),3)])
            np.testing.assert_array_equal(c.unpack(blob).T.ravel(),a)
        for code, pos in ((-1,0),(64,0),(False,0),(0,-1),(0,15)):
            with self.assertRaises(ValueError):
                c.read(self.one,code,pos)
        with self.assertRaises(ValueError):
            c.read(self.one[1:],0,0)
        with self.assertRaises(ValueError):
            c.read(bytes([7])+self.one[1:],0,0)
        broken = dict(self.record["controllers"]["one_hot"],sha256="0"*64)
        with self.assertRaises(ValueError):
            c.restore(broken)

    def test_stop_and_illegal_calls(self):
        stop = bytes(c.SIZE)
        _, x, f, events = c.deliver(self.g.decoder,stop,0,lambda m:self.fail("dispatch after stop"))
        self.assertEqual((sum(x),sum(f),events),(0,0,[0]))
        with self.assertRaises(ValueError):
            c.certify(self.g,stop)
        with self.assertRaises(ValueError):
            c.deliver(self.g.decoder,self.one,0,lambda m:1)
        # Three consecutive successes would require a nonexistent third text layer.
        invalid = sum(1 << (3*i) for i in (0,2,6)).to_bytes(c.SIZE,"little")
        with self.assertRaises(ValueError):
            c.deliver(self.g.decoder,invalid,0,lambda m:True)

    def test_persistent_regime_and_early_exits(self):
        # Stop after a text success. Retry text exactly once after failure.
        # The two consecutive failures have positive correlation from the shared regime.
        term = np.zeros((81,1))
        term[0,0] = 1.
        def plan(bits):
            return np.array([int(not bits or bits==(False,))])
        loss, _, debits = c.enumerate_law(plan,term,term)
        self.assertAlmostEqual(loss[0],(.05**2+.45**2)/2)
        self.assertAlmostEqual(debits[0],1.25)
        with self.assertRaises(ValueError):
            c.enumerate_law(lambda bits:np.array([-1]),term,term)

    def test_repeated_code_fit_and_fallback(self):
        x, targets, ids = c.train.make("train")
        with torch.no_grad():
            code = self.g.network.net(x,self.g.network.tables).argmax(1).numpy()
        y = [v.double().numpy() for v in targets]
        fit, counts = c.training_moments(self.g,code,y,ids.numpy())
        np.testing.assert_array_equal(counts,self.record["training"]["counts"])
        self.assertEqual(np.flatnonzero(counts==0).tolist(),[60,61,62,63])
        for k in self.record["changed_codes"]:
            tier = [v[:,[k]] for v in self.g.decoder.tiers()]
            # Direct per-request moment average with no label aggregation.
            u = c.qualities(tier,[v[code==k] for v in y])[0]
            np.testing.assert_allclose(np.exp(-2*u[:,0]).mean(1),fit[:,k],atol=1.e-13,rtol=0)
        base = {node:q.argmax(0) for node,q in self.g.lookup.items()}
        empirical, opt = c.bellman(self.g.graph,fit)
        for node in empirical:
            empirical[node][counts==0] = base[node][counts==0]
        for policy, blob in ((base,self.one),(empirical,self.emp)):
            self.assertEqual(c.compile_tree(self.g.graph,policy)[0],blob)
            self.assertEqual(c.check_paths(self.g,blob,policy),
                             {"paths":1024,"attempted":4096,"media_arrays":4096})
        np.testing.assert_array_equal(c.unpack(self.one)[:,counts==0],c.unpack(self.emp)[:,counts==0])
        baseline = c.evaluate(self.g.graph,fit,lambda node:base[node])
        self.assertTrue((opt<=baseline+1.e-13).all())
        self.assertGreater(c.ce(opt[code]),c.ce(baseline[code]))

    def test_gate_recomputes_only_uncertain_rows(self):
        self.assertLessEqual(c.certify(self.g,self.one),c.MAX_ONE_HOT_EXCESS)
        rng = np.random.default_rng(47492522)
        p = rng.dirichlet(np.ones(64),128)
        p[:64] = np.eye(64)*(1.-.00002)+.00002*p[:64]
        with patch.object(self.g,"moments",wraps=self.g.moments) as spy:
            history, cheap, bound = c.guarded(self.g,self.one,p)
            self.assertEqual(spy.call_count,1)
            np.testing.assert_array_equal(spy.call_args.args[1],p[64:])
        self.assertEqual(cheap.sum(),64)
        term = self.g.moments(p.argmax(1),p)
        _, best = c.bellman(self.g.graph,term)
        live, _, _ = c.enumerate_law(lambda bits:history[c.index(bits)],term,term)
        gap = .5*np.log(live/best)
        self.assertTrue((gap[cheap] <= bound[cheap]+1.e-12).all())
        self.assertTrue((np.abs(gap[~cheap])<1.e-12).all())
        with self.assertRaises(ValueError):
            c.guarded(self.g,self.one,p*.5)

    def test_record(self):
        self.assertEqual(self.record["changed_slots"],19)
        self.assertEqual(self.record["quote_bytes"],459*5*64*8)
        for group, seed in (("iid",47492520),("ood",47492521)):
            report = self.record["groups"][group]
            self.assertEqual(report["seed"],seed)
            self.assertEqual(report["n"],2048)
            for arm in report["arms"].values():
                self.assertLess(arm["max_enumeration_error"],1.e-12)
            self.assertLessEqual(report["arms"]["guarded"]["max_model_regret"],c.TOL+1.e-12)


if __name__ == "__main__":
    unittest.main()
