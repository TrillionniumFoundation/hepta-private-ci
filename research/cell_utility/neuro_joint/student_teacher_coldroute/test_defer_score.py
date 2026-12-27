from unittest import TestCase
from .defer import SCHEMES,aliases
from .defer_score import bill,partition


class Panels(TestCase):
    def test_fracture(self):
        a=aliases(1,(4,2,3),2,0,0)
        b=aliases(1,(4,1,3),2,1,1)
        c=aliases(1,(4,2,3,7),2,0,2)
        rows=[(0,0,a,4,0,1),(1,0,b,-1,1,1)]
        def totals():
            return {key:partition(rows,i,2)[2]["gross"] for i,key in enumerate(SCHEMES)}
        first=totals()
        self.assertEqual([first[k] for k in SCHEMES[:4]],[0,0,0,4])
        rows.append((1,0,c,-1,1,1))
        last=totals()
        self.assertEqual([last[k] for k in ("Z+past","Z+id","Z+oracle")],[0,0,4])

    def test_price(self):
        u=[[7,0,0,0,0,24]]
        self.assertEqual(bill("mobile12",[4],u,8,[0],[0])["ticks"],4*356-5*(24+8))
        self.assertEqual(bill("service",[4],u,8,[0],[0])["ticks"],4*95-37*7)
