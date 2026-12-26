from fractions import Fraction as Q
from unittest import TestCase

from . import evaluate as e

np = e.np


class Independent(TestCase):
    def test_moment(self):
        a = np.full((4096,48),21_000_000,dtype=np.int64)
        a[::2,:] *= -1
        answer = e.difference(a,np.zeros_like(a),22_000_000)
        self.assertEqual(Q(answer["delta"]),0)
        self.assertEqual(Q(answer["panel_variance"]),Q(4096,4095)*Q(21_000_000,e.UNIT)**2)
        self.assertEqual(answer["panels_up"],2048)
        self.assertEqual(answer["up"],48*2048)

    def test_effect(self):
        stops = np.array([[0,33,512,512]*12],dtype=np.int64)
        gains = np.full((1,48),e.UNIT,dtype=np.int64)
        values,record = e.evaluate(gains,stops)
        self.assertEqual(Q(record["within"]),Q(479,4))
        self.assertEqual(record["terminal"],24)
        self.assertEqual(record["errors"],0)
        self.assertRaises(ArithmeticError,e.evaluate,gains,np.full_like(stops,1))
        _,bad = e.evaluate(-gains,stops)
        self.assertEqual(bad["errors"],36)

    def test_cost(self):
        phases = {k:dict(cpu=i*10**9,wall=2*i*10**9) for i,k in
                  enumerate(("shared","local_choice","peer_posterior","peer_choice"),1)}
        result = e.costs(48,dict(phases=phases),Q(1,2))
        self.assertEqual(Q(result["batch"]["increment_cpu_seconds"]),Q(5,48))
        self.assertEqual(Q(result["repeat_estimate"]["increment_cpu_seconds"]),Q(146,48))
        self.assertEqual(Q(result["batch"]["bytes_only_ratio"]),Q(1,188))
