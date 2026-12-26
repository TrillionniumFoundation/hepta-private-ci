from itertools import product
from unittest import TestCase
from . import tree as z

a,g,t = z.a,z.g,z.t


def row(match,stated=False):
    return g.host.Visible(stated,True,False,int(match),int(match),0)


def record(owner,source,target,second=True,mentions=(False,False)):
    seen = (row(False,mentions[0]),row(second,mentions[1]))
    states = tuple(a.State("cancel",mentions,seen[:j+1]) for j in range(2))
    return t.Record(source,owner,states,target)


class Optimization(TestCase):
    def test_exhaustion(self):
        records = [record(1,0,(0,1)),record(2,1,(0,1)),
                   record(3,0,(0,),False),record(1,1,(0,),False),record(1,1,(0,),False)]
        scale,weights = z.weights(records)
        self.assertEqual((scale,weights),(4,[2,4,4,1,1]))
        catalogue = z.catalog(records,2)
        keys = sorted(catalogue[1])
        self.assertEqual(len(keys),3)
        for mode in z.MODES:
            for penalty in (0,5,100):
                dp = z.solve(catalogue,mode,penalty)
                z.verify(records,2,dp,penalty,scale)
                best = None
                for decisions in product(*(z.choices(k,mode) for k in keys)):
                    edits = {k:v for k,v in zip(keys,decisions,strict=True) if v!=z.default(k)}
                    used,score = set(),0
                    for rec,w in zip(records,weights,strict=True):
                        history = []
                        got = z.execute(edits,"cancel",(False,False),2,
                                        lambda i:rec.steps[i].seen[-1],history)
                        used.update(k for k,v in history if k in edits)
                        score += w*(100*int(got==rec.target)-2*len(history))
                    result = score-scale*penalty*len(used),-len(used)
                    best = result if best is None else max(best,result)
                self.assertEqual(best,(dp.value,-len(dp.edits)))

    def test_no_lookahead(self):
        for target in ((0,),(1,)):
            rec = record(1,0,target,mentions=(True,False))
            def take(i):
                self.assertEqual(i,0)
                return rec.steps[0].seen[-1]
            self.assertEqual(z.execute({},"cancel",(True,False),2,take),(0,))

    def test_default_policy(self):
        for bits in product((False,True),repeat=3):
            for cue in ("","cancel","return","also","cancel also"):
                for budget in a.BUDGETS:
                    obs = tuple(row(i==2,b) for i,b in enumerate(bits))
                    used = []
                    def take(i):
                        used.append(i)
                        return obs[i]
                    replay = z.execute({},cue,bits,budget,take)
                    first = tuple(used)
                    used.clear()
                    result = a.run("mention_first",cue,bits,budget,take,{})
                    self.assertEqual((first,replay),(tuple(used),result))
