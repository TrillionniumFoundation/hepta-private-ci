import os
from pathlib import Path
import unittest

from . import vote as v

l=v.l


class TestBound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ["TAU_REPO"])
        cls.env=l.u.environment(cls.repo)
        cls.rows=l.universe(cls.env[3])

    def test_dry(self):
        self.assertEqual(sum(l.match_dry(self.env,self.rows).values()),16)
        self.assertEqual(v.audit_dry(self.repo),96)

    def test_info(self):
        for mode in ("canonical","literal","class"):
            groups=l.prefixes(self.rows,mode)
            for n in l.a.BUDGET:
                for fee in (0,1):
                    levels,stats=l.optimize(groups,mode,n,fee)
                    self.assertEqual(sum(l.replay(self.rows,mode,levels,stats).values()),stats["hits"])
                    if mode in ("class","canonical") and fee==0:
                        self.assertEqual(l.Q(stats["rate"]),l.Q(stats["ceiling"]))

    def test_constant_heads(self):
        parts=l.prefixes(self.rows,"canonical")
        heads={k:(0,)*85 for k in (*v.SINGLES,*v.score.MAINS)}
        score=v.one_budget(parts,heads,"canonical",3,self.rows)
        self.assertEqual(sum(score["agreement"][k] for k in (0,7)),l.TOTAL)
        self.assertTrue(all(d=="0" for d in score["shift"].values()))
        self.assertEqual(len({score["methods"][k]["hits"] for k in v.ALTS}),1)
