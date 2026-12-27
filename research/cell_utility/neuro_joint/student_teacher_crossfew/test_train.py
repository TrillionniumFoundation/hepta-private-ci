from collections import Counter
import unittest

from . import train as fit


class Matched(unittest.TestCase):
    def test_lengths(self):
        for n in (1,254,255,256,400):
            prefix = bytes(n)+bytes((2,1,32))
            history = 44
            key = fit.fit.old.identifiers(fit.SimpleNamespace(history=history,roles=prefix))
            cases = [(key,y%3) for y in range(8)]
            encoded = fit.encode(cases)
            self.assertEqual(fit.decode(encoded),cases)
            with self.assertRaises(ArithmeticError):
                fit.decode(encoded[:-1])

    def test_arms(self):
        self.assertEqual(len(list(fit.orders(True))),4563)
        self.assertEqual(len(list(fit.orders(False))),1638)
        counts = Counter(name for name,ids in fit.orders(True))
        for arm in ("ART","T","AR"):
            self.assertEqual(counts[arm+"/three"],468)
        self.assertEqual(counts["AAR/three"],234)

    def test_keys(self):
        shape = fit.split.shape
        x = shape("[service_issue]break_apn_settings|x[PERSONA:first]")
        y = shape("[mms_issue]x|break_apn_mms_setting[PERSONA:other]")
        self.assertEqual(x[2],y[2])
        self.assertNotEqual(x[1],y[1])

    def test_slots(self):
        lessons = {t:{("a",0):list(range(8)),("b",1):list(range(t+3))} for t in range(3)}
        keys,count = fit.slots(lessons)
        self.assertEqual(count,11)
        self.assertEqual(keys[:6],[("a",0),("b",1)]*3)
