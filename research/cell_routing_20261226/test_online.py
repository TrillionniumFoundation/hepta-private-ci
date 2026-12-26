import unittest

import numpy as np

from ticket_env import STOP,CREATE,LIST
from ticket_online import (PairMap,coactivity,overlay,apply_batch,add,update,compact,message,descriptor,
                           restore,consider)


class Online(unittest.TestCase):
    def setUp(self):
        self.x = np.zeros((3,64),np.uint8)
        self.x[0,0] = 1
        self.x[1,7] = 1
        self.x[2,[0,7]] = 1
        self.keys = PairMap(coactivity([(self.x[:2],1)]))

    def test_marginals_and_evidence(self):
        self.assertEqual(self.keys.keys,{7})
        self.assertEqual(self.keys.encode(self.x),((),(),(7,)))
        self.assertEqual(coactivity([(self.x,1)]),set())

    def test_bound_and_refusal(self):
        raw = np.array([12,9,-11],"<i8")
        f = self.keys.encode(self.x)
        put = update(self.x,CREATE,raw,f,raw,False)
        self.assertEqual(put,{7:24})
        after = raw+add(put,self.x,f)
        np.testing.assert_array_equal(after,[12,9,13])
        self.assertFalse(update(self.x,CREATE,raw,f,after,False))
        self.assertFalse(update(self.x,LIST,raw,f,raw,False))
        self.assertFalse(update(self.x,CREATE,raw,((),(),(7,8)),raw,False))
        self.assertFalse(update(self.x,STOP,raw,f,raw,False))
        self.assertEqual(len(message(put)),10)

    def test_coordinate_max_is_not_subtraction(self):
        rows = [{7:12},{8:14},{7:4}]
        full = apply_batch({},rows)
        self.assertEqual(full,{7:12,8:14})
        self.assertEqual(apply_batch(full,rows[::-1]*2),full)
        kept = apply_batch({},rows[1:])
        self.assertEqual(kept,{7:4,8:14})
        self.assertNotEqual(kept,apply_batch(full,[{7:-12}],True))

    def test_minimum_norm_repair_and_concurrent_sum(self):
        score = np.array([19,5,7],"<i8")
        x = self.x.copy()
        x[CREATE,1] = 1
        x[CREATE,0] = 0
        v = update(x,CREATE,score,(),score,True)
        self.assertEqual(v,{0:-5,1:5,7:5})
        z = score+add(v,x,None)
        self.assertGreater(z[CREATE],z[STOP])
        self.assertEqual(apply_batch({},[v,v],True),{k:2*a for k,a in v.items()})

    def test_restore_validates_idempotent_canonical_form(self):
        bench = {0:lambda x:np.zeros(len(x),dtype="<i8")}
        good = descriptor(0,False,{7:23})
        np.testing.assert_array_equal(restore(good,bench,self.keys)(self.x),[0,0,23])
        for row in ([0,"linear",[]],[0,"pair",[[8,2]]],[0,"pair",[[7,23],[7,23]]],
                    [0,"linear",[[0,1<<49]]],[0,"pair",[[7,-1]]]):
            with self.assertRaises(ValueError):
                restore(row,bench,self.keys)


if __name__=="__main__":
    unittest.main()
