from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from unittest import TestCase, main
from copy import deepcopy
import circuit as c
import train as t
import audit as a
import exact as ex
import numpy as np


class Check(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = t.domain()
        cls.data = c.json.loads((c.HERE/'training.json').read_bytes())

    def test_domain_and_sign(self):
        d = self.d
        self.assertEqual(d['summary']['rows'],165888)
        with self.assertRaises(ValueError):
            c.load(b'[]')
        with self.assertRaises(ValueError):
            c.save([float('nan')]*13)
        bad = [True,.011,0,0,6,-1,0,None,4,1]
        ref = [.12,.01,2,1,2,1,True,True,1,True]
        self.assertTrue(c.decide(c.write(),ref))
        for i,v in enumerate(bad):
            row = ref[:]
            row[i] = v
            with self.assertRaises(ValueError):
                c.decide(c.write(),row)
        proof = ex.proof(self.data['written'],d)
        self.assertEqual(proof['min_abs'],1/128)
        self.assertEqual(proof['errors'],0)

    def test_certificate_replays(self):
        direct = c.write()
        self.assertEqual(a.admit(c.save(direct),self.d),direct)
        perturb = c.save((*direct[:-1],.001))
        self.assertIsNone(a.admit(perturb,self.d))
        for row in self.data['seeds']:
            original = tuple(row['results']['bp']['saved'])
            candidate = tuple(row['results']['bp_bias']['saved'])
            self.assertEqual(original[:-1],candidate[:-1])
            self.assertEqual(candidate,t.shift(original,self.d))
            self.assertIsNone(a.admit(c.save(original),self.d))
            self.assertEqual(a.admit(c.save(candidate),self.d),candidate)

    def test_bp_gradient(self):
        rng = np.random.default_rng(2278653)
        w = np.r_[rng.normal(0,.2,10),1.1,1.2,-.1]
        eps = 1.e-6
        for hard in (False,True):
            grad = t.bp(w,self.d,hard)
            numeric = [(t.loss(w+eps*e,self.d,hard)-t.loss(w-eps*e,self.d,hard))/(2*eps)
                       for e in np.eye(13)]
            self.assertLess(np.max(abs(grad-numeric)),1.e-7)

    def test_replay(self):
        w,accepted = a.freeze()
        a.init(w,accepted)
        tot = 0
        for i,p in enumerate(a.e.worlds.sample(25103762,32,'tests')):
            result = a.paths(a.sch.dense(i,p))
            tot += result[3]['queries']
        self.assertGreater(tot,0)
        self.assertFalse(accepted['bp'])
        self.assertTrue(accepted['written'] and accepted['hard_bp'] and accepted['bp_bias'])

    def test_binding(self):
        import service
        accepted,receipt = service.direct()
        self.assertTrue(receipt['accepted'])
        data = self.data['seeds'][0]['results']
        for blob in (b'[]',b'{}',c.save(data['bp']['saved'])):
            rejected,receipt = service.bind(blob)
            self.assertFalse(receipt['accepted'])
            self.assertIs(rejected,c.online.original.stream)
        p = a.e.worlds.sample(25103762,1,'tests')[0]
        for path,*_ in a.e.tree(p):
            events = a.sch.events(path)
            self.assertEqual(a.sch.consume(accepted(p),events),a.sch.consume(c.online.stream(p),events))

    def test_service_rejection(self):
        p = a.e.worlds.sample(25103762,1,'tests')[0]
        with self.assertRaises(ValueError):
            next(c.stream(dict(p,read_price=[.11]*6),c.write()))
        with self.assertRaises(ValueError):
            next(c.stream(dict(p,read_delay=[1.]*6),c.write()))
        with self.assertRaises(ValueError):
            next(c.stream(p,list(c.write())))
        for p in a.e.worlds.sample(25103763,32,'test'):
            g = c.stream(deepcopy(p),c.write())
            _,due = next(g)
            if due is not None:
                with self.assertRaises(ValueError):
                    g.send(dict(observation_tick=due,observation=True))
                break
        else:
            self.fail('no due example')


if __name__=='__main__':
    main()
