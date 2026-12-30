"""Standalone protocol tests. No dialogue data or service imports."""
from fractions import Fraction as F
from pathlib import Path
import itertools
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seqtest import (STRATA,TILTS,STATS,Act,Dialogue,Campaign,Frozen,Bet,collapse,digest,zero_count)
from seqtest_sim import calibration,exact_null_family,failure_modes,simulate


OK=Act(True,True,False)
OFF=Act(False)
MAYBE=Act(True,None,None)


def frozen(revision=1,cap=3):
    return Frozen(revision,digest(["c",revision]),digest("old"),digest("fixed judge"),
                  (digest("new"),),cap)


def block(f, identity=1, change=None):
    rows={}
    for i,stratum in enumerate(STRATA):
        act=change if i==0 and change is not None else OK
        rows[stratum]=Dialogue(digest([identity,stratum]),(False,True),(OFF,OFF),
                                ((f.candidates[0],(OFF,act)),))
    return rows


class Tests(unittest.TestCase):
    def test_repetition_is_one_group(self):
        self.assertEqual(collapse((True,)*23,(OK,)*23),collapse((True,),(OK,)))
        self.assertEqual(collapse((False,)*23,(OFF,)*23).covered,0)
        self.assertEqual(collapse((True,True),(OK,OFF)).covered,0)
        self.assertEqual(collapse((False,True),(OK,OK)).possible_severe,1)

    def test_missing_brackets_all_completions(self):
        for required in itertools.product((False,True),repeat=2):
            possibilities=(None,OK,OFF,MAYBE)
            for record in itertools.product(possibilities,repeat=2):
                b=collapse(required,record)
                for done in itertools.product(*[
                    (OFF,OK,Act(True,False,True)) if t is None else
                    (OK,Act(True,False,True)) if t==MAYBE else (t,) for t in record]):
                    r=collapse(required,done)
                    self.assertLessEqual(b.lo,r.lo)
                    self.assertLessEqual(r.hi,b.hi)
                    self.assertGreaterEqual(b.possible_severe,r.possible_severe)
                    self.assertLessEqual(b.covered,r.covered)
                    self.assertLessEqual(b.exposed,r.exposed)

    def test_zero_sample_size(self):
        for a in (F(1,20),F(1,1040)):
            for p in (F(1,100),F(1,20)):
                m=zero_count(a,p)
                self.assertLessEqual((1-p)**m,a)
                self.assertGreater((1-p)**(m-1),a)
        self.assertEqual(zero_count(F(1,20),F(1,100)),299)

    def test_e_exact_null_stopped(self):
        n=8
        avg=F(0)
        for stream in itertools.product((-1,1),repeat=n):
            b=Bet(F(0),F(-1),F(1,5))
            for i,x in enumerate(stream,1):
                b.observe(F(x),i)
            avg+=sum(b.wealth)/len(TILTS)/2**n
        self.assertEqual(avg,1)

    def test_duplicate_and_incomplete(self):
        f=frozen()
        c=Campaign()
        c.begin(f)
        a=block(f)
        with self.assertRaises(ValueError):
            c.feed({STRATA[0]:a[STRATA[0]]})
        self.assertEqual(c.blocks,0)
        c.feed(a)
        with self.assertRaises(ValueError):
            c.feed(a)
        self.assertEqual(c.blocks,1)
        c.abandon()
        c.begin(frozen(2))
        with self.assertRaises(ValueError):
            c.feed(a)

    def test_generation_and_seal(self):
        c=Campaign()
        with self.assertRaises(ValueError):
            c.begin(frozen(2))
        f=frozen()
        seal=c.begin(f)
        with self.assertRaises(ValueError):
            c.begin(frozen(2))
        self.assertEqual(seal,f.seal(F(1,20)))
        self.assertNotEqual(seal,frozen(cap=2).seal(F(1,20)))
        self.assertEqual(c.per_test,F(1,20)/(2*STATS))

    def test_late_failure_is_a_veto(self):
        # Baseline and candidate both meet the task on every request.
        # Pooled gain never crosses. Zero-failure exposure can cross first.
        f=Frozen(1,digest("p"),digest("b"),digest("j"),(digest("n"),),100,high_risk=F(1,2))
        c=Campaign()
        c.begin(f)
        for i in range(1,16):
            rows=block(f,i)
            same={s:Dialogue(d.group,d.required,(OFF,OK),d.candidates) for s,d in rows.items()}
            c.feed(same)
        cell=c.trackers[f.candidates[0]].strata[STRATA[0]]
        self.assertIsNotNone(cell.safety_crossing)
        c.feed(block(f,16,MAYBE))
        self.assertIsNone(cell.safety_crossing)
        self.assertEqual(cell.severe,1)

    def test_coverage_does_not_pass_on_silence(self):
        f=frozen(cap=1)
        c=Campaign()
        c.begin(f)
        rows=block(f)
        rows={s:Dialogue(d.group,d.required,d.baseline,((f.candidates[0],(OFF,OFF)),))
              for s,d in rows.items()}
        self.assertIsNone(c.feed(rows))
        self.assertTrue(c.report()["final"])
        self.assertFalse(c.live)
        with self.assertRaises(ValueError):
            c.feed(rows)

    def test_exact_type_one(self):
        values={v["rule"]:v["probability"] for v in calibration() if v["p_win"]=="1/2"}
        self.assertLessEqual(values["e_each"],0.05)
        self.assertLessEqual(values["fixed"],0.05)
        self.assertGreater(values["naive_each"],0.05)
        missing={v["rule"]:v["probability"] for v in exact_null_family()}
        self.assertGreater(missing["deleted"],0.05)
        self.assertLessEqual(missing["worst_case"],0.05)
        self.assertGreater(failure_modes()["duplicated_drafts"]["zero_if_true_risk_2pct"],0.7)

    def test_two_batches(self):
        first,second=simulate()
        self.assertIsNone(first["would_select"])
        self.assertIsNotNone(second["would_select"])
        self.assertEqual(second["authority"],"DENY_ALL")
        for row in second["candidates"][second["would_select"]]["strata"].values():
            self.assertEqual(row["severe"],0)
            self.assertGreaterEqual(row["exposed"],row["minimum"])


if __name__=="__main__":
    unittest.main()
