from unittest import TestCase
from . import replay as r


class Scenarios(TestCase):
    def test_thresholds(self):
        self.assertEqual(r.possible(16,0,1,[4,10]),[0,3,4,9,10,16])
        self.assertEqual(r.possible(16,-2,2,[1,3]),[0,8,9,16])
        self.assertEqual(r.possible(64,-2,3,[17,r.d.g.OFF]),[0,28,29,64])

    def test_rare(self):
        self.assertEqual(r.edges({1:(0,1),2:(0,2)},[0,2,10],(7,3)),
                         ((-21,(0,2),(0,2)),(35,(0,1),(0,2))))
        for i,y in enumerate([0,0,75,75,90]):
            self.assertEqual(r.lookup(i,[2,4]),y)
