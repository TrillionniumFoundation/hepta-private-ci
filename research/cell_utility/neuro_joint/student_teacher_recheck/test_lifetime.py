from unittest import TestCase

from . import lifetime as l


class Options(TestCase):
    def test_timeout(self):
        policy=bytes([0]*l.k.K+[1]+[2]*l.k.K)*16+bytes([0]*(l.k.K+1)+[2]*l.k.K)
        for n in (1,4,15,16):
            modified=l.shorten(policy,n)
            self.assertEqual(policy[:n*l.k.WIDTH],modified[:n*l.k.WIDTH])
            self.assertNotIn(1,modified[n*l.k.WIDTH:(n+1)*l.k.WIDTH])

    def test_reflection(self):
        values=[0]*(4*l.k.K+1)
        values[2*l.k.K-4]=l.S
        packed=l.k.pack(values)
        scenario=dict(rows=[packed,packed],error=0)
        with l.compiled() as (fn,_):
            # The eighth step can land exactly on a boundary. At width 29, the
            # probability correction alone makes the lifetime upper bound exceed 8.
            width,bound,adjacent=l.choose(fn,scenario,0)
            self.assertEqual(width,28)
            self.assertTrue(bound[1]<=l.GOAL<adjacent[1])
            self.assertEqual(l.lifetime(fn,scenario,l.D,5,63)[1],63)
            self.assertTrue(l.lifetime(fn,scenario,0,9,23)[0]<=3)
