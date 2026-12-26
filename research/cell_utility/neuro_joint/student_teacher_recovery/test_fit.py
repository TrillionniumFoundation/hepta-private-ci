from unittest import TestCase
from . import fit

r=fit.r


def artifact(key,mode,resource,additional,offset):
    return dict(key=key,mode=mode,resource=[resource*r.G]*2,minimum=[additional*r.G]*2,
                laws=dict(one=dict(active=[61*r.G]*2)),m1=3,m2=3,h1=offset,h2=0)


class Goals(TestCase):
    def test_requirements(self):
        group=[artifact("x",r.REJECTED,5,10,0),artifact("y",r.RETIRED,3,15,0),
               artifact("z",r.RETIRED,1,20,0),artifact("w",r.RETIRED,3,15,16)]
        scores,picks=fit.leaderboard(group)
        self.assertEqual(set(picks),{"x","y","z"})
        self.assertIsNone(scores[r.REJECTED]["main"])
        self.assertEqual(scores["combined"]["main"],"y")
        self.assertEqual(scores["combined"]["volume"]["pick"],"z")
        self.assertEqual(scores["combined"]["goals"][8*r.G]["pick"],"x")
        self.assertIsNone(scores["combined"]["goals"][24*r.G]["pick"])

    def test_rule_ties(self):
        x=artifact("a",r.REJECTED,1,12,0)
        y=artifact("b",r.RETIRED,1,12,0)
        scores,picks=fit.leaderboard([y,x])
        self.assertEqual(scores["combined"]["goals"][0]["pick"],"a")
        self.assertEqual(scores["combined"]["goals"][0]["gap_lower"],0)
        self.assertEqual(len(picks),2)
