from unittest import TestCase

from . import measure as m


class Streams(TestCase):
    def test_measure(self):
        with m.n.rust() as (kernel,_):
            for model in m.c.models():
                data = bytes(512)+bytes([6])*512+bytes(124)+bytes([6])*388
                decisions,states,finals,meter = m.raw_rust(model,kernel,data)
                flags = bytearray()
                totals = bytearray()
                for off in range(0,len(data),512):
                    raw = data[off:off+512]
                    ref = m.e.reference(model.layer,raw,0,0)
                    flags.extend(ref[:512])
                    score = 0
                    for symbol in raw:
                        score += model.layer.bias[symbol]
                        totals.extend(m.e.TAIL.pack(score))
                self.assertEqual(decisions,bytes(flags))
                observed,_ = m.compare(model,kernel,data,decisions,bytes(totals),states,[75,0,75],finals)
                self.assertEqual(observed["first_crossed"],2)
                self.assertRaises(ArithmeticError,m.compare,model,kernel,data,decisions,
                                  bytes(totals),states,[75,0,74],finals)
                self.assertRaises(ArithmeticError,m.compare,model,kernel,data,decisions,
                                  bytes(totals),bytes(len(states)),[75,0,75],finals)
