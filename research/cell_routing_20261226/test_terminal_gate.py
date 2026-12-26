import unittest

from terminal_gate import HEAD,ROW,S,cases,invalid,point,random_boxes,threshold,utilities


class Boundaries(unittest.TestCase):
    def test_wire(self):
        row = next(random_boxes())
        raw,out = next(cases([row]))
        a,b,l,h,mask,act = row
        self.assertEqual(raw,HEAD.pack(1)+ROW.pack(a,b,l+3*S,h+3*S,mask))
        self.assertEqual(out,bytes([act]))
        self.assertEqual(len(list(invalid())),279)

    def test_ties(self):
        for x in (-3*S,-S,0,S,3*S):
            up,z,down = utilities(x)
            floor = S*(z-down)//(up-down)
            self.assertEqual(point(floor,x,2),0)
            self.assertEqual(point(floor+1,x,2),5)
            self.assertEqual(point(S-floor,x,1),0)
            self.assertEqual(point(S-floor-1,x,1),4)
            self.assertEqual(point(0,x,0),0)

    def test_exact_grid(self):
        self.assertEqual(sum(1 for _ in threshold()),4*(6*S+1))
