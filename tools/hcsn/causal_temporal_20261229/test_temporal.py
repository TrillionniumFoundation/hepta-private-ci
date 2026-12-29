"""Offline synthetic native tests, without the history or analytic fixture."""
import math
from random import Random
import sys
from tempfile import TemporaryDirectory
import unittest

from temporal import (Bank, COARSE, HERE, LIMIT, MASS, Q, SIZE, STEP, UNIT, decoded, wire)
from qualify import Replay, floor_fixed, rn, scalar_state


class TestTemporal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory(dir=HERE)
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.rates = [2.**(-45+i) for i in range(90)] + [
            math.nextafter(2.**(45-i),0.) for i in range(SIZE-90)]
        weights = [1/SIZE]*SIZE
        cls.bank = Bank(cls.tmp.name,cls.rates,weights,frozen=False)
        cls.replay = Replay(cls.bank,cls.rates,weights)

    def test_exact_input_interval(self):
        values = [(-1)**i*(LIMIT-i) for i in range(SIZE)]
        for feedback in (False,True):
            packet,r = self.replay.step(wire(values),0.,LIMIT,feedback)
            self.assertEqual(packet,wire(values))
            self.assertEqual(r,(Q,)*SIZE)
        packet,r = self.replay.step(wire(values),5e-324,-LIMIT)
        self.assertEqual(packet,wire(values))
        self.assertEqual(r,(Q,)*SIZE)
        packet,r = self.replay.step(wire(values),sys.float_info.max,-LIMIT)
        self.assertEqual(packet,wire([-LIMIT]*SIZE))
        self.assertEqual(r,(0,)*SIZE)

    def test_intermediate_overflow_and_interval_boundaries(self):
        rng = Random(2026122909)
        for degree in (-110,-65,-64,-63,-6,-5,-4,0,4,5,6,7,49):
            for t in (2.**degree,math.nextafter(2.**degree,0.)):
                for endpoint in (LIMIT,-LIMIT):
                    self.replay.step(wire([endpoint]*SIZE),t,-endpoint)
                states = [rng.randint(-LIMIT,LIMIT) for _ in range(SIZE)]
                self.replay.step(wire(states),t,rng.randint(-LIMIT,LIMIT),True)

    def test_half_even_applies_to_final_state(self):
        # Mode 45 has lambda=1, dt=2^-63 gives Q-r=1 exactly.
        for s in (-1,1):
            for x in (-LIMIT//2,-1,0,1,LIMIT//2):
                u = x + s*(Q//2)
                packet,r = self.replay.step(wire([x]*SIZE),2.**-63,u)
                self.assertEqual(r[45],Q-1)
                self.assertEqual(decoded(packet)[45],x+s*(x%2))

    def test_output_half_ties_and_double_rounding(self):
        for k in (0,1,2,3,8*COARSE-1):
            for delta in (-1,0,1):
                for sign in (-1,1):
                    raw = sign*(STEP*k+STEP//2+delta)
                    acc,out,coarse = self.bank.readout(wire([raw]*SIZE))
                    self.assertEqual((acc,out,coarse),(raw*MASS,raw,rn(raw,STEP)))
        # +epsilon beyond an exact Q24 half is lost at the Q61 boundary.
        acc,out,coarse = self.bank.readout(wire([STEP//2+1]+[STEP//2]*(SIZE-1)))
        self.assertEqual((out,coarse,rn(acc,MASS*STEP)),(STEP//2,0,1))

    def test_terminal_fixed_points(self):
        rng = Random(9015)
        for a in [0,1,2,3,4,Q//2,Q]+[1<<i for i in range(63)]+[
                rng.randrange(1,Q+1) for _ in range(1000)]:
            for coarse in (False,True):
                h = STEP if coarse else 1
                v = floor_fixed(Q-a,coarse)
                self.assertTrue(0<=v<=UNIT and v%h==0)
                self.assertEqual(scalar_state(v,0,Q-a,coarse),v)
                for j in (1,2):
                    t = v+h*j
                    if t<=UNIT:
                        self.assertLess(scalar_state(t,0,Q-a,coarse),t)

    def test_invalid_packets(self):
        self.assertEqual(self.replay.guards(),23)

    def test_feedback_stall(self):
        # A slow lane under successive one-second updates is fixed in Q24.
        packet = wire([UNIT]*SIZE)
        for _ in range(10):
            packet,_ = self.replay.step(packet,1.,0,True)
        self.assertEqual(decoded(packet)[20],UNIT)
        anchored,_ = self.replay.step(wire([UNIT]*SIZE),10.,0,True)
        self.assertLess(decoded(anchored)[20],UNIT)


if __name__=='__main__':
    unittest.main()
