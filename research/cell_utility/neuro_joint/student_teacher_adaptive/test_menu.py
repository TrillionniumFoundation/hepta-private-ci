from unittest import TestCase
from . import menu as a


class Menu(TestCase):
    def test_lower_support(self):
        y=[-1,0,0,2,2,4,6,7,7,6]
        x=[0,1,2,2,3,4,5,6,7,8]
        menu={j:[0,w] for j,w in enumerate(y)}
        rates={j:[z,z] for j,z in enumerate(x)}
        ids=a.hull(menu,rates)
        for j in range(125):
            score=lambda i:100*y[i]-5*j*x[i]
            self.assertEqual(max(map(score,ids)),max(map(score,menu)))

    def test_cutoff(self):
        self.assertTrue(a.legal(15,0))
        self.assertFalse(a.legal(16,0))
        self.assertTrue(a.legal(16,a.NOW))
        self.assertTrue(a.legal(16,a.NO))

    def test_price(self):
        p=a.G
        item=dict(first=[p//2]*2,stay=[[2*p]*2,[p]*2],pilot=[p]*2)
        data=dict(rows={key:[item] for key in (a.H,a.I)},
                  gates={key:{name:[v]*2 for name in (a.H,a.I)}
                         for key,v in ((a.NO,0),(a.NOW,p),(0,p//2))})
        for h,pay in ((a.NO,p),(a.NOW,3*p),(0,2*p)):
            score=a.account(data,[h])
            self.assertEqual(score[a.H]["sent"],[pay]*2)
