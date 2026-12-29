"""Synthetic structural, support, future invariance, and all-byte comparisons."""
import unittest
import json
import numpy as np
from query import ask
from hia import State,ARMS,TUNED,load,HERE
from grammar import authored


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model,cls.meta=load()

    def test_head(self):
        self.assertEqual(self.meta['head_count'],262400)
        self.assertEqual(self.meta['active_keys'],299)
        self.assertLess(self.meta['max_prob_error'],2e-6)
        self.assertEqual(tuple(json.loads((HERE/'DEVELOPMENT.json').read_bytes())['structural_weights']),TUNED)

    def test_lexical_constraints(self):
        for suffix,word in [(b'  v14:usize = const(',b')'),(b'block b2(',b'v'),
                            (b'  v33:bool = compare.e',b'q'),(b'  v5:u64 = buffer.l',b'eo'),
                            (b'  v16:usize = int.ca',b's')]:
            s=State(bytes(64),self.model)
            for ch in suffix:s.observe(ch)
            p=s.query().distribution()[2]
            self.assertIn(int(p.argmax()),word)

    def test_full_and_target(self):
        rng=np.random.default_rng(135)
        cases=[bytes(64)+b'x',bytes(64)+b'  v2:u64 = const() {"value":429',
               bytes(64)+b'block b1(v1:readbuf,v2:u64,v3',
               bytes(range(64))+bytes(range(64,256)),
               bytes(range(64))+bytes(range(64,256))+bytes(range(32)),
               bytes(64)+b'  v3:u32 = call(v1,v2) {"function":"f1',
               rng.bytes(384),bytes(384)]
        for data in cases:
            state=State(data[:64],self.model)
            for ch in data[64:]:state.observe(ch)
            for initial in (True,False):
                q=state.query(initial=initial)
                p=q.distribution()
                self.assertEqual(p.shape,(len(ARMS),256))
                self.assertTrue((p>0).all())
                np.testing.assert_allclose(p.sum(1),1.,rtol=0,atol=1e-12)
                points=np.asarray([q.probability(y) for y in range(256)]).T
                np.testing.assert_allclose(p,points,rtol=1e-9,atol=1e-13)

    def test_query_snapshot_and_no_join(self):
        state=State(bytes(64),self.model)
        state.observe(111)
        self.assertNotIn(bytes([0,111]),state.memory.rows)
        q=state.query()
        before=q.distribution()
        state.observe(11)
        state.observe(111)
        self.assertTrue(np.array_equal(before,q.distribution()))
        self.assertFalse(np.array_equal(before,state.query().distribution()))

    def test_invalid(self):
        for n in (0,64,385):
            with self.assertRaises(ValueError):ask(bytes(n),self.model)
        for t in (-1,256,True):
            with self.assertRaises(ValueError):ask(bytes(65),self.model,t)
        with self.assertRaises(ValueError):State(bytes(63),self.model)
        with self.assertRaises(ValueError):State(bytes(64),self.model).query()

    def test_api(self):
        v=ask(bytes(64)+b'  v77:u32 = call(',self.model)
        target=v['top']
        point=ask(bytes(64)+b'  v77:u32 = call(',self.model,target)
        self.assertAlmostEqual(point['probabilities']['mix'],v['distribution'][target],places=11)


if __name__=='__main__':
    unittest.main()
