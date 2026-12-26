from unittest import TestCase

from . import assess as a,test_device


class Check(TestCase):
    def test_hand(self):
        model=test_device.synthetic(None)
        modes=a.reference([0,0,1]+[2]*61+[2]*64,model.packet,1)
        self.assertEqual(modes.tolist(),[1,1,1]+[2]*61+[1]+[0]*63)
        report=a.schedule(modes)
        self.assertEqual(report["wire"],145*65)
        self.assertEqual(report["active"],61)
        self.assertEqual(report["probe"],4)
        self.assertEqual(report["declared"],1)

    def test_impossible(self):
        with self.assertRaises(ArithmeticError):
            a.schedule(a.np.array([1,0,1]+[0]*61))
        with self.assertRaises(ArithmeticError):
            a.schedule(a.np.array([1]*17+[0]*47))
