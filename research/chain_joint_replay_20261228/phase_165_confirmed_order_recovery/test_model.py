"""Independent tiny integer examples. Nothing here signs, issues, or executes a payment."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from model import LocalHistory, Policy, audit, policy, trace


def sample():
    # Explicit example table, with invented identifiers only inside these unit tests.
    def item(side, h, d, increment, yes):
        return dict(active=side, height=h, depth=d, work=f'{increment:0128x}', confirmed=yes,
                    included_block=f'{side+1:064x}', tip=f'{h:064x}', balances=[5000,1000], nonce=2)
    a = item(0,8,6,12,True)
    b = item(1,9,5,10,False)
    b10 = item(1,10,6,12,True)
    a11 = item(0,11,9,18,True)
    return [dict(b_first=bf,cold_first=cf,start=deepcopy(b if bf else a),
                 business=deepcopy([b,b10,a11]),generations=[1,1,3] if bf else [1,2,4])
            for bf,cf in [(False,False),(True,True),(False,True),(True,False)]]


class Examples(unittest.TestCase):
    def setUp(self):
        self.entries = [json.loads((HERE/name).read_bytes()) for name in
                        ('register.json','devnet.json','gate-require-qualified.json')]
        self.p = policy(*self.entries)
        self.rows = sample()

    def test_same_business_different_generations(self):
        result = audit(self.rows,self.p)
        self.assertTrue(result['cross_order_projection_equal'])
        self.assertEqual([v['recorded_generations'] for v in result['traces']],[[1,2,4],[1,1,3]]*2)

    def test_admission_and_selection_are_separate(self):
        local = LocalHistory(self.p)
        local.receive_to(0,8)
        local.choose(0)
        local.receive_to(1,9)
        self.assertEqual(local.tip,(0,8))
        self.assertTrue(local.read().confirmed)
        local.recover()
        self.assertEqual(local.tip,(1,9))
        self.assertFalse(local.read().confirmed)
        before = local.read()
        local.recover()
        self.assertEqual(local.read(),before)

    def test_equal_work_does_not_increment(self):
        local = LocalHistory(self.p)
        for side in (1,0):
            local.receive_to(side,8)
            local.choose(side)
        self.assertEqual((local.tip,local.generation),((1,8),1))

    def test_two_gates_not_depth_heuristic(self):
        self.assertEqual(self.p, Policy(2,6,6))
        self.assertTrue(self.p.passes(6,12))
        self.assertFalse(self.p.passes(6,11))
        self.assertFalse(self.p.passes(5,12))
        self.assertFalse(self.p.passes(5,10))

    def test_fixed_points(self):
        for bf in (False,True):
            t = trace(self.p,bf)
            self.assertEqual(t['hold'], t['confirmed'])
            self.assertEqual(t['restored'], t['reopened'])
            self.assertEqual([v.work for v in list(t.values())[1:]], [10,12,12,18,18])

    def test_every_receiver_needed(self):
        with self.assertRaisesRegex(ValueError,'four projections'):
            audit(self.rows[:-1],self.p)
        self.rows[2] = deepcopy(self.rows[0])
        with self.assertRaisesRegex(ValueError,'schedule'):
            audit(self.rows,self.p)

    def test_wrong_identity(self):
        self.rows[1]['business'][2]['included_block']='3'*64
        with self.assertRaisesRegex(ValueError,'same block'):
            audit(self.rows,self.p)

    def test_consistent_but_wrong_work_fails(self):
        for row in self.rows:
            row['business'][1]['work']=f'{11:0128x}'
        with self.assertRaisesRegex(ValueError,'joint confirmation'):
            audit(self.rows,self.p)

    def test_generation_is_local(self):
        self.rows[1]['generations']=self.rows[0]['generations']
        with self.assertRaisesRegex(ValueError,'generation'):
            audit(self.rows,self.p)

    def test_readback_is_business_data(self):
        self.rows[1]['business'][1]['balances'][0] += 1
        with self.assertRaisesRegex(ValueError,'payment'):
            audit(self.rows,self.p)

    def test_no_extra_authority(self):
        self.rows[0]['business'][0]['execution_authority']=True
        with self.assertRaisesRegex(ValueError,'projection fields'):
            audit(self.rows,self.p)
        self.entries[2]['finalized']=True
        with self.assertRaisesRegex(ValueError,'qualification boundary'):
            policy(*self.entries)

    def test_no_production_promotion(self):
        self.entries[0]['obligations']['native-to-model']['status']='closed'
        with self.assertRaisesRegex(ValueError,'open obligations'):
            policy(*self.entries)


if __name__=='__main__':
    unittest.main()
