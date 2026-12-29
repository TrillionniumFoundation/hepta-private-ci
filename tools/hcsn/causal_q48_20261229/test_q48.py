"""Offline native regression with synthetic banks and no upstream JSON dependency."""
from fractions import Fraction
from tempfile import TemporaryDirectory
from unittest import TestCase,main

from native import HERE, Native, SIZE, MASS, LIMIT, state, pack, unpack
from qualify import Tests, words


class Local(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory(dir=HERE)
        cls.addClassCleanup(cls.temp.cleanup)
        cls.h = Native(cls.temp.name)

    def test_bank_identity(self):
        wire = words([1/SIZE]*SIZE,'d')
        with self.assertRaises(ValueError):
            self.h.compile(wire)
        bank = self.h.compile(wire,frozen=False)
        self.assertEqual(len(bank),1208)
        self.assertEqual(sum(unpack('<151Q',bank)),MASS)
        for x in (0,LIMIT,-LIMIT,LIMIT-1,1-LIMIT):
            self.assertEqual(self.h.aggregate(bank,[x]*SIZE),(x*MASS,x))

    def test_exact_rounding(self):
        for sign in (-1,1):
            for raw in [MASS//2,3*MASS//2,MASS*(LIMIT-1)+MASS//2]:
                n = sign*raw
                self.assertEqual(self.h.rounded(n),(n,round(Fraction(n,MASS))))
        with self.assertRaises(ValueError):
            self.h.rounded(MASS*LIMIT+1)

    def test_packet_encoding(self):
        self.assertEqual(state(-LIMIT),pack('<3Q',1,1,0))
        self.assertEqual(state(LIMIT),pack('<3Q',0,1,0))
        for invalid in (False,True,'2',2.0,LIMIT+1,-LIMIT-1):
            with self.assertRaises(ValueError):
                state(invalid)
        with self.assertRaises(ValueError):
            self.h.aggregate(bytes(1208),[0]*(SIZE-1))

    def test_native_negatives_and_wide_inputs(self):
        start = sum(self.h.calls.values())
        cases = Tests(self.h)
        cases.extra()
        self.assertEqual(sum(cases.cases.values()),2113)
        self.assertEqual(sum(self.h.calls.values())-start,2113)
        self.assertEqual(cases.errors['l1_one_unit_over'],7)
        self.assertEqual(len(cases.errors),37)


if __name__=='__main__':
    main()
