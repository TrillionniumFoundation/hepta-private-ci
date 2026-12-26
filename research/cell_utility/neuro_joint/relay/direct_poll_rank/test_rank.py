from fractions import Fraction as F
from itertools import product
from random import Random
import unittest
from ..direct_tick_fold.codec import pack
from .rank import Audit
from .audit import stress


def literal(inputs,gaps,ready):
    # Independent finite search over labels and unavailable positions.
    n = len(inputs)
    all_levels,actual,cost = [],[],[]
    pending = [j for j,r in enumerate(inputs) if sum(r[2:])]
    for i,(p,m,s,d) in enumerate(inputs):
        weights = (1,)*s+(2,)*d
        a,b = ready[i]
        selected = [*range(a),*range(s,s+b)]
        def level(outcomes):
            report = [(w,y) for w,y in zip(weights,outcomes,strict=True) if y!=-1]
            return (F(p+sum(w*y for w,y in report),m+sum(w for w,y in report)),-i)
        all_levels.append(set(level(outcomes) for outcomes in product((-1,0,1),repeat=s+d)))
        options = []
        for bits in product((0,1),repeat=len(selected)):
            value = dict(zip(selected,bits,strict=True))
            options.append(level([value.get(k,-1) for k in range(s+d)]))
        actual.append(options)
        cost.append(1+int(gaps[i]>=70)+len(pack(s+d,[(k,1) for k in selected],True)))
    worlds = list(product(*actual))
    def fee(w,queried):
        candidates = {-max(row)[1] for row in product(*(
            [w[i]] if i in queried else all_levels[i] for i in range(n)))}
        if len(candidates)!=1:
            return None
        winner = candidates.pop()
        return len(queried),sum(cost[i] for i in queried)+1+int(winner not in queried and gaps[winner]>=70)
    choices = [[j for j,v in zip(pending,flags,strict=True) if v]
               for flags in product((0,1),repeat=len(pending))]
    minimum = {w:tuple(map(min,zip(*(v for m in choices if (v:=fee(w,m)) is not None),strict=True)))
               for w in worlds}
    def tree(asked,ws,obj):
        e = fee(ws[0],asked)
        if e is not None:
            return max(e[obj]-minimum[w][obj] for w in ws)
        return min(max(tree(asked+[i],[w for w in ws if w[i]==v],obj)
                       for v in {w[i] for w in ws}) for i in pending if i not in asked)
    return tuple(tree([],worlds,k) for k in (0,1))


class Cases(unittest.TestCase):
    def test_toy(self):
        state = [(F(4,5),2,1,1),(F(13,20),1,1,0),(F(1,10),1,0,0)]
        ready = [(0,1),(1,0),(0,0)]
        case = Audit(state,[1]*3,ready)
        self.assertEqual(case.solve()[0][0],(1,3))
        self.assertEqual(literal(state,[1]*3,ready),(1,3))
        r = stress(state,[1]*3,ready,[(F(1,5),0),(F(13,40),-1),(F(1,10),-2)])
        self.assertEqual(r[0],((0,0),(1,3)))

    def test_literal(self):
        for rates in ((F(1,2),)*3,(F(1,3),F(3,5),F(1,4))):
            for weights in product((0,1,2),repeat=3):
                inputs = [(p,1,int(w==1),int(w==2)) for p,w in zip(rates,weights,strict=True)]
                for lagged in (None,1):
                    ready = [(0,0) if i==lagged else row[2:] for i,row in enumerate(inputs)]
                    gaps = [69,70,71]
                    game = Audit(inputs,gaps,ready)
                    self.assertEqual(game.solve()[0][0],literal(inputs,gaps,ready))
                    if lagged is None:
                        self.assertEqual(game.exact,literal(inputs,gaps,ready))

    def test_variable_prices(self):
        # t has an expensive reply and saves its own ordinal escape.
        inputs = [(F(1,2),1,16,0),(F(0),100,8,0),(F(0),100,0,0)]
        case = Audit(inputs,[70,1,1],[v[2:] for v in inputs])
        self.assertEqual(case.exact,(1,3))
        self.assertEqual(case.solve()[0][2][1],4)
        self.assertEqual(case.solve()[0][0],(1,3))

    def test_four(self):
        rng = Random(20261225)
        for j in range(40):
            data = [(F(rng.randrange(11),10),1,rng.randrange(2),rng.randrange(2)) for i in range(4)]
            game = Audit(data,[rng.choice((1,70)) for i in data],[v[2:] for v in data])
            self.assertEqual(game.exact,game.solve()[0][0])


if __name__=="__main__":
    unittest.main()
