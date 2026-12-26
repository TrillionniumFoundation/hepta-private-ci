from unittest import TestCase

from prefix import DOMAINS
from ..direct_cut.ceiling import construct
from ..direct_cut.flow import flow
from .assess import evaluate,predict
from .train import TEACHERS,fit,group_key,records


def dataset():
    return {(d,t):[[(bytes([i%2,0,j%2]),int((i+j)%3==k)) for i in range(4)]
                   for j in range(16)] for d in DOMAINS for k,t in enumerate(TEACHERS)}


class Tests(TestCase):
    def test_held_ignorance(self):
        data = dataset()
        a = fit(data,"4","teacher")[0]
        for pairs in data.values():
            pairs[4:] = [[(None,0)]*4]*12
        self.assertEqual(a,fit(data,"4","teacher")[0])
        self.assertEqual(a["cost"]["logical_labels"],4*4*6*2)

    def test_unobserved(self):
        first = [dict(bits=v) for v in (b"abc",b"def",None)]
        key = group_key("panel","airline","gpt",b"abc")
        table = dict(panel=({key},{key}))
        self.assertEqual(predict(first,table,"panel","airline","gpt"),(1,[1,0,0]))
        self.assertEqual(predict(first,table,"panel","airline","claude"),(0,[0,0,0]))
        self.assertEqual(predict(first,table,"foreign","retail","gpt"),(1,[1,0,0]))

    def test_only_alternate_count(self):
        rows,_ = records(dataset(),"4","teacher")
        modified = []
        for w,b in rows:
            shifted = [(k,y,b[i-1][2],e) for i,(k,y,_,e) in enumerate(b)]
            modified.append((w,shifted))
        self.assertEqual(construct(rows)[:3],construct(modified)[:3])

    def test_source_reachable_minimum(self):
        # Tie between empty and a one-class assignment. Reachability retains.
        amount,side = flow(3,{(0,2):5,(2,1):5})
        self.assertEqual(amount[0,2],5)
        self.assertEqual(side,{0})

    def test_charged_matching(self):
        data = [([0,0,1,2],[0,1,1,2],[0,0,1,0],[1,0,1,0])]
        zero = evaluate(data,0,[0,0,0,0])
        self.assertEqual((zero["low"],zero["high"]),(0,0))
        active = evaluate(data,4,[1,1,0,0])
        self.assertEqual((active["low"],active["high"]),(-2,18))
        self.assertEqual(active["maximum"],1)
        self.assertEqual(active["maximum_bounds"],[8,18])
