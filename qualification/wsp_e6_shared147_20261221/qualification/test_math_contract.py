"""Functional arithmetic/constraint tests only; no checkpoint or solver input."""
import math
import struct
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"source"))
import exact_domain as domain
import f32_box_projection as lattice
import target_rows
import compile_conic


class MathContract(unittest.TestCase):
    def test_directed_rhs_is_not_nearest_rounding(self):
        value=F(1)+F(1,1<<100)
        self.assertEqual(domain.down64(value),1.0)
        self.assertEqual(domain.up64(value),math.nextafter(1.0,math.inf))
        self.assertLessEqual(F.from_float(domain.down64(-value)),-value)
        self.assertGreaterEqual(F.from_float(domain.up64(-value)),-value)

    def test_directed_square_root_inequality(self):
        for value in (F(0),F(1,3),F(2),F(16)-F(1,1<<107)):
            lo,hi=domain.sqrt64_bounds(value)
            self.assertLessEqual(F.from_float(lo)**2,value)
            self.assertGreaterEqual(F.from_float(hi)**2,value)

    def test_guard_covers_normal_and_subnormal_midpoints(self):
        for word in (0,1,0x007fffff,0x00800000,0x3f7fffff,0x3f800000,0xbf800001,0xbf800000):
            key=lattice.key_from_word(word)
            nxt=lattice.word_from_key(key+1)
            lo,hi=lattice.exact_value(word),lattice.exact_value(nxt)
            rho=domain.half_max_spacing(word,nxt)
            for numerator in range(9):
                query=lo+(hi-lo)*F(numerator,8)
                actual=struct.unpack("<I",struct.pack("<f",float(query)))[0]
                self.assertLessEqual(abs(lattice.exact_value(actual)-query),rho)

    def test_arbitrary_non_f32_center_keeps_original_grid(self):
        parent=F.from_float(0.1);eta=F(1,1<<12)+F(1,1<<128)
        lw,uw=lattice.ceil_word(parent-eta),lattice.floor_word(parent+eta)
        self.assertGreaterEqual(lattice.exact_value(lw),parent-eta)
        self.assertLessEqual(lattice.exact_value(uw),parent+eta)
        self.assertLess(lattice.exact_value(lattice.word_from_key(lattice.key_from_word(lw)-1)),parent-eta)
        self.assertGreater(lattice.exact_value(lattice.word_from_key(lattice.key_from_word(uw)+1)),parent+eta)

    def test_full196_radius_uses_parent_and_fixed_f64_b(self):
        parent=[F.from_float(0.1)]*196
        compiled=dict(parent_exact=parent,halfside=F(1,4),theta0=[0.2]*147+[0.3]*49)
        result=domain.make_domain(compiled)
        expected=49*(F.from_float(0.3)-F.from_float(0.1))**2
        self.assertEqual(F(result["fixed_B_parent_distance_squared"]),expected)
        self.assertLessEqual((F.from_float(result["inner_Q_radius"])+F(result["rho_norm_upper"]))**2,F(16)-expected)

    def test_clip_is_unique_but_does_not_certify_other_rows(self):
        bound=dict(lower_word=0x3f800000,upper_word=0x3f800000,
                   inner_lower="1",inner_upper="1",original_lower="1",original_upper="1")
        raw,rows=domain.lower_once([1.25]*147,dict(bounds=[bound]*147))
        self.assertEqual(raw,struct.pack("<147I",*([0x3f800000]*147)))
        self.assertEqual(len(rows),147)
        self.assertTrue(all(row["clipped"] for row in rows))
        self.assertNotIn("original46686_pass",rows[0])

    def test_exact_dyadic_dot_against_independent_fraction_sum(self):
        a=[F.from_float((i-23)/32) for i in range(49)]
        b=[F.from_float((-1.)**i/(i+1)) for i in range(49)]
        self.assertEqual(target_rows.dyadic_dot(a,b),sum((x*y for x,y in zip(a,b)),F(0)))
        with self.assertRaises(AssertionError):target_rows.dyadic_dot([F(1,3)]*49,b)

    def test_action_blocks_and_bias_are_signed_correctly(self):
        h=[F(i-24,32) for i in range(48)]+[F(1)]
        row=compile_conic.row_vector(h,3,1)
        self.assertEqual(row[:49].tolist(),[-float(x) for x in h])
        self.assertEqual(row[49:98].tolist(),[0.]*49)
        self.assertEqual(row[98:].tolist(),[float(x) for x in h])


if __name__=="__main__":unittest.main(verbosity=2)
