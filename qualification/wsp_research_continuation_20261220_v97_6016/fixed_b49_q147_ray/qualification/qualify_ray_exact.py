"""Eight finite functional fixtures, no private arrays or model execution."""
import struct
import unittest
from fractions import Fraction as F
import ray_exact as r


def w64(bits):
    return bits.to_bytes(8,"little")


class ExactRayCases(unittest.TestCase):
    def test_decode_finite_normal_subnormal_and_signed_zero(self):
        self.assertEqual(r.finite_word(w64(1)),F(1,1<<1074))
        self.assertEqual(r.finite_word(w64(1<<63)),F(0))
        self.assertEqual(r.finite_word(w64(0x0010000000000000)),F(1,1<<1022))
        self.assertEqual(r.finite_word(w64(0x3ff0000000000000)),F(1))
        self.assertEqual(r.finite_word(w64(0x7fefffffffffffff)),F((1<<53)-1)*(1<<971))
        for bits in (0x7ff0000000000000,0xfff0000000000000,0x7ff8000000000001):
            with self.assertRaises(ValueError): r.finite_word(w64(bits))

    def test_exact_RN64_even_normal_subnormal_and_overflow(self):
        self.assertEqual(r.round_binary(F(1)+F(1,1<<53)),w64(0x3ff0000000000000))
        self.assertEqual(r.round_binary(F(1)+F(3,1<<53)),w64(0x3ff0000000000002))
        self.assertEqual(r.round_binary(F(1,1<<1075)),w64(0))
        self.assertEqual(r.round_binary(F(3,1<<1075)),w64(2))
        self.assertEqual(r.round_binary(-F(1,1<<1075)),w64(1<<63))
        with self.assertRaises(ValueError): r.round_binary(F(1<<1024))

    def test_RN32_direct_vs_double_rounding_is_observable(self):
        x=F(1)+F(1,1<<24)+F(1,1<<54)
        direct=r.round_binary(x,23,8)
        via=r.round_binary(r.finite_word(r.round_binary(x)),23,8)
        self.assertEqual(direct,(0x3f800001).to_bytes(4,"little"))
        self.assertEqual(via,(0x3f800000).to_bytes(4,"little"))

    def test_BODY196_scattered_bias_mapping_and_B49_protection(self):
        parent=b"".join(struct.pack("<d",float(i)) for i in range(196))
        q=r.body_to_q147(parent)
        self.assertEqual(r.words64(q,147),tuple(F(i) for row in range(3) for i in (*range(row*48,row*48+48),192+row)))
        target=b"".join(struct.pack("<d",float(-i)) for i in range(147))
        changed=r.replace_q147(parent,target)
        self.assertEqual(r.body_to_q147(changed),target)
        self.assertTrue(all(changed[8*i:8*i+8]==parent[8*i:8*i+8] for i in r.B_INDICES))

    def test_exact_first_legal_ties_and_illegal_large_channel(self):
        lines=[(F(0),F(0)),(F(0),F(1)),(F(-1),F(0)),(F(100),F(0)),(F(1,4),F(0)),(F(-1,4),F(0))]
        mask=[True,True,False,False,True,True]
        a=r.Interval()
        for row in r.constraints(lines,4,mask,"terminal"):
            a.add(row)
        self.assertEqual(a.upper,F(1,4))
        self.assertFalse(a.upper_closed)
        self.assertFalse(a.contains(F(1,4)))
        b=r.Interval()
        for row in r.constraints(lines,1,mask,"continue"):
            b.add(row)
        self.assertEqual(b.lower,F(1,4))
        self.assertTrue(b.lower_closed)
        self.assertTrue(b.contains(F(1,4)))

    def test_action_zero_and_constant_infeasibility(self):
        lines=[(F(0),F(0)),(F(-1),F(0)),(F(-1),F(0)),(F(-1),F(0)),(F(1,8),F(0)),(F(-1,8),F(0))]
        region=r.Interval()
        for row in r.constraints(lines,0,[True]*6,"zero"):
            region.add(row)
        self.assertTrue(region.empty())
        zero=r.Interval()
        zero.add(dict(alpha=F(0),beta=F(0),strict=True,witness="strict zero"))
        self.assertTrue(zero.empty())

    def test_midpoint_empty_open_and_singleton_rules(self):
        x=r.Interval()
        x.add(dict(alpha=F(-1,4),beta=F(1),strict=True,witness="lower"))
        x.add(dict(alpha=F(3,4),beta=F(-1),strict=True,witness="upper"))
        self.assertEqual(x.midpoint(),F(1,2))
        y=r.Interval()
        y.add(dict(alpha=F(-1,2),beta=F(1),strict=False,witness="lower"))
        y.add(dict(alpha=F(1,2),beta=F(-1),strict=False,witness="upper"))
        self.assertEqual(y.midpoint(),F(1,2))
        z=r.Interval()
        z.add(dict(alpha=F(0),beta=F(-1),strict=False,witness="zero only"))
        with self.assertRaises(ValueError): z.midpoint()

    def test_primary_endpoints_signed_zero_and_orthogonal_norm(self):
        parent=b"\0"*(147*8)
        endpoint=w64(1<<63)+parent[8:]
        self.assertEqual(r.primary_and_storage_diagnostics(parent,endpoint,F(0))[0],parent)
        self.assertEqual(r.primary_and_storage_diagnostics(parent,endpoint,F(1))[0],endpoint)
        p=b"\0"*(196*8)
        b=bytearray(p);b[144*8:145*8]=struct.pack("<d",2.0)
        q=bytearray(parent);q[0:8]=struct.pack("<d",3.0)
        joint=r.replace_q147(bytes(b),bytes(q))
        self.assertEqual(r.squared_distance(joint,p),F(13))
        self.assertEqual(r.squared_distance(bytes(b),p)+r.squared_distance(bytes(q),parent),F(13))


if __name__=="__main__":
    unittest.main(verbosity=2)
