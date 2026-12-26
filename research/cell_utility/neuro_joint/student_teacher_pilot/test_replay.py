from unittest import TestCase

from . import replay as r

np,b=r.np,r.b


class History(TestCase):
    def test_prefix(self):
        base=np.zeros(128,dtype=bool)
        base[1:3]=True
        policy=b.fixed(4,2)
        live,probe=r.masks(policy,base)
        self.assertFalse(live[:4].any())
        self.assertTrue(live[4:64].all())
        self.assertFalse(live[64:].any())
        self.assertEqual(int(probe.sum()),8)
        # A possible current decision cannot consult this panel's flag.
        for j in range(len(base)):
            changed=base.copy()
            changed[j:]=~changed[j:]
            after,test=r.masks(policy,changed)
            self.assertTrue(np.array_equal(after[:j+1],live[:j+1]))
            self.assertTrue(np.array_equal(test[:j+1],probe[:j+1]))
        self.assertRaises(ArithmeticError,r.masks,policy,base[1:])
