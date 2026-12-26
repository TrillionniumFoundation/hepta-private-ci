from fractions import Fraction
from itertools import product
from unittest import TestCase
from ..direct_flight_meter.pool import run as meter
from .learning import forecast,update,eligible


class Learning(TestCase):
    def test_gradient(self):
        for seq in product(range(3),repeat=6):
            mean = normalized = fixed = (0,0)
            value = half = Fraction()
            for n,y in enumerate(seq,1):
                value -= (value-y)/n
                half -= (half-y)/2
                mean = update("mean",mean,y)
                fixed = update("half_step",fixed,y)
                normalized = update("normalized",normalized,y)
                self.assertEqual(normalized,mean)
                self.assertEqual(Fraction(*forecast("mean",mean)),value)
                self.assertEqual(Fraction(*forecast("half_step",fixed)),half)
        for rule in ("mean","normalized","half_step"):
            state = (0,0)
            for _ in range(12):
                state = update(rule,state,(1<<32)-2)
            self.assertLess(state[1],1<<64)

    def test_strict(self):
        self.assertFalse(eligible("mean",100,7,{7:100},{7:(200,2)}))
        self.assertTrue(eligible("mean",100,7,{7:100},{7:(201,2)}))
        self.assertTrue(eligible("half_step",100,7,{7:101},{}))
        self.assertFalse(eligible("normalized",0,7,{},{}))
        self.assertEqual(update("last",(2,150),100),(3,100))

    def test_displacement(self):
        def sent(extra):
            frames = {t:[{} for _ in range(8)] for t in range(1,145) if t%12}
            frames[1] = [{i:10} for i in range(8)] # leaves 112
            frames[2][1] = {11:10}
            frames[2][2] = {12:10} # leaves 48
            if extra:
                frames[3][2] = {13:10}
            frames[4][3] = {14:10}
            return meter(frames,16,"cycle",False)[0]
        self.assertEqual(sent(False)[4][3],{14:10})
        self.assertEqual(sent(True)[4][3],{})
