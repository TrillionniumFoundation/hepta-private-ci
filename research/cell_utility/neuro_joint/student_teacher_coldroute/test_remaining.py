from unittest import TestCase

from .bridge import prepare
from .holdout import plans
from .remaining import replay
from .remaining_score import reward,evaluate


class Prefix(TestCase):
    def test_alias(self):
        events=[[(7,0,0,1),(6,0,0,0)],[(7,0,1,0),(8,0,1,1)]]
        keys=[(7,6),(7,8)]
        y=[b"\x01\x00",b"\x01\x00"]
        result=reward([0,1],0,0,y,events,keys,None)
        self.assertEqual(result["prefix"][0]["gross"],0)
        self.assertEqual(result["prefix"][0]["blocked"],4)
        self.assertEqual(result["future"][0]["gross"],4)
        frame=([0,1],0,0,y,[0,0])
        scored=evaluate("mms",[1,-1],events,keys,[frame],None)
        self.assertEqual(scored["future"]["uniform"][2],"2")

    def test_virtual(self):
        groups=[[(i%3,t,g*3+t,int(i%2==0)) for t in range(3) for i in range(m)]
                for g,m in enumerate((30,12,31,26))]
        keys=[tuple(x[0] for x in rows) for rows in groups]
        for case in ("mms","mobile12"):
            for name in ("7","old"):
                heads=plans(case)[name]
                def process(order):
                    return list(replay(case,heads,order,prepare([groups[k] for k in order]),keys))
                fixed=process([0,1,2,3])
                for j in (1,2):
                    swapped=process(list(range(j))+[3]+list(range(j,3)))
                    self.assertEqual(fixed[j][1:3],swapped[j][1:3])
                    self.assertEqual(fixed[j][3][-1],swapped[j][3][0])
                    self.assertEqual(fixed[j][4][-1],swapped[j][4][0])
