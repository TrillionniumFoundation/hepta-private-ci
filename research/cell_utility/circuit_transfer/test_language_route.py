import unittest
import numpy as np
import language_route as r


def row(modes):
    return dict(fresh_size=60,scores={str(i):[0]*4+modes.get(i,[0]*6) for i in range(8)})


class Design(unittest.TestCase):
    def setUp(self):
        self.ids = {i:{k for k in (1,2,4) if k&i} for i in range(8)}

    def test_ties_and_free(self):
        rows = [row({1:[3]*6,2:[3]*6,3:[3]*6})]*3
        route = r.design(rows,self.ids)
        for k in ("one_teacher","free","two","single"):
            self.assertEqual(route[k],(1,)*6)
        self.assertEqual(r.design([row({})]*3,self.ids)["free"],(0,)*6)

    def test_storage(self):
        a = r.footprint((1,3)*3,self.ids)
        self.assertEqual(a["arrays"],64*60*8+(472*2+3)*124*8)
        self.assertEqual(a["arrays"]-a["shared_centers"],473*64*8)
        self.assertEqual(r.footprint((0,)*6,self.ids)["arrays"],64*60*8)

    def test_budget(self):
        a = {k:[int(j%3==i) for j in range(6)] for i,k in enumerate((1,2,4))}
        model = r.design([row(a)]*3,self.ids)
        self.assertEqual(model["free"],(1,2,4,1,2,4))
        self.assertEqual(model["two"],(1,2,0,1,2,0))

    def test_paired(self):
        x = np.eye(6,dtype=bool)
        a = r.evaluate({1:x,7:~x},[1]*6,self.ids)
        self.assertEqual((a["rescued"],a["lost"]),(6,30))
        self.assertEqual(a["paired"]["loss"],6)
