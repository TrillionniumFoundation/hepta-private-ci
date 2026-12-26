from random import Random
from unittest import TestCase

from . import live as l

a = l.a


class Links(TestCase):
    def test_commit(self):
        ids = bytes(a.M)
        valid = a.READY.pack(1,ids,ids)
        choices = l.np.empty((a.P,a.M,a.N),dtype=l.np.uint8)
        l.readiness([valid]*48,1,choices)
        self.assertFalse(choices[:,:,0].any())
        self.assertRaises(ArithmeticError,l.readiness,[valid]*48,2,choices)
        mismatch = a.READY.pack(1,bytes([1])*a.M,ids)
        self.assertRaises(ArithmeticError,l.readiness,[valid]*47+[mismatch],1,choices)

    def test_local(self):
        net = l.Network()
        with net.launch():
            rng = Random(61)
            membership = [i//16 for i in a.ALL]
            order = list(a.ALL)
            rng.shuffle(membership)
            rng.shuffle(order)
            events = bytes(rng.choices(a.ALPHABET,(35,12,10,8,5),k=a.N*a.P))
            result = l.replay(net,0,events,membership,order)
            self.assertEqual(result,l.r.simulate(events,membership,order)["records"])
            wire,counts = net.close(1)
        self.assertEqual(wire["per_direction"]["payload"],48*47*6)
        self.assertEqual(wire["control"]["event"]["requests"],48*512)
        self.assertGreater(counts["worker_cpu_ns"],0)
