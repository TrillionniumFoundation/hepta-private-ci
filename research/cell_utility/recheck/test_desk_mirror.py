import unittest
from .desk_mirror import process,validate,EMPTY,targeted,N


class Mirror(unittest.TestCase):
    def test_residual(self):
        a,b,c = (0,0),(0,6),(2,8)
        rows = [[{a,b},{a},{c}]+[set() for _ in range(5)],[set() for _ in range(N)]]
        for m in range(3):
            states,out = process(rows,m)
            validate(rows,[65,0,256]+[0]*57,40,(states,out))
            self.assertEqual(out[0][0],bytes(c))
            self.assertEqual(out[0][3],bytes(a+b+c))
            self.assertEqual(out[1],EMPTY)
            self.assertEqual(len(states),8 if m==0 else 1)
            out[0] = EMPTY
            with self.assertRaises(ValueError):
                validate(rows,states[0],40,(states,out))

    def test_coinvented(self):
        pair = {(59,9)}
        self.assertEqual(targeted(7,pair,[pair]*8),EMPTY)
        for m in range(3):
            validate([[pair]*8],[0]*59+[512],0,process([[pair]*8],m))

    def test_conflict(self):
        for m in range(3):
            with self.assertRaises(ValueError):
                process([[{(3,2)},{(3,7)}]+[set() for _ in range(6)]],m)
