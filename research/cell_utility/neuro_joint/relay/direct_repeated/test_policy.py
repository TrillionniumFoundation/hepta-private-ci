from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from .study import check,ranking,alternatives,decisions,freeze,bit,chosen,greedy
from .run import wire
from .scoring import per_task,summarize


RATE = (F(1,2),F(3,4),F(2,3))


def synthetic(z):
    return {"a":[[dict(reward_info={"reward":int(i==t or t==3 and z)},agent_cost=i+1,user_cost=t)
                  for t in range(4)] for i in range(3)]}


class TestPolicy(TestCase):
    def test_only_chosen(self):
        for answers in product((0,1),repeat=3):
            for arm in ("primary","greedy"):
                seen = []
                def consume(t,i):
                    self.assertEqual(t,len(seen))
                    seen.append(i)
                    return answers[t]
                order = ranking(RATE)
                path = chosen(RATE,order,consume) if arm=="primary" else greedy(RATE,consume)
                self.assertEqual(list(path[:3]),seen)
                self.assertEqual(len(seen),3)
                if arm=="primary":
                    self.assertEqual(path[3],order[next((i for i,z in enumerate(answers) if z),0)])

    def test_unread(self):
        a,b = synthetic(1),synthetic(0)
        for episodes in b["a"]:
            episodes[3].pop("reward_info")
        pa,pb = decisions(a,RATE),decisions(b,RATE)
        self.assertEqual(pa,pb)
        self.assertEqual(freeze(a,pa,RATE),freeze(b,pb,RATE))

    def test_accounting(self):
        d = synthetic(False)
        runs = decisions(d,RATE)
        summary = summarize(per_task(d,runs,1))
        s = summary["policy"]
        self.assertEqual(s["leader"]["all"]["agent_cost"],8)
        self.assertEqual(s["leader"]["all"]["switches"],0)
        self.assertEqual(s["leader"]["all"]["solved"],1)
        self.assertEqual(s["primary"]["fourth"]["solved"],0)
        self.assertEqual(s["primary"]["all"]["switches"],3)
        self.assertEqual(s["placebo"]["all"]["user_cost"],6)
        self.assertEqual(summary["ceiling"]["turn"],3)
        self.assertEqual(wire()["announce_every"],136)
