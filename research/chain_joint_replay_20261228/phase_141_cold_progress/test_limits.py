"""Check the abstract boundary claims and log counts, without any model or database."""
from pathlib import Path
import runpy
import unittest

ROOT=Path(__file__).resolve().parent
lim=runpy.run_path(str(ROOT/'limits.py'))
stage=lim['stage']
fits=lim['fits_source']
admit=lim['admit']
summaries=runpy.run_path(str(ROOT/'evidence.py'))['summaries']
W=1<<20


class Tests(unittest.TestCase):
    def test_compaction_gate(self):
        def eligible(n,db=8*W,plan=True):
            size=n*16384
            return fits(plan,n,size,256,db,n,1,size+256+32*(n+1))
        self.assertEqual([n for n in range(1,130) if eligible(n)],list(range(9,129)))
        self.assertFalse(eligible(9,db=8*W-1))
        self.assertFalse(eligible(9,plan=False))

    def test_equal_and_first_over_byte(self):
        self.assertEqual(stage([W-1,1,1],32),([0,0,2],[2,1]))
        self.assertEqual(stage([W-1,2,1],32),([0,1,1],[1,2]))
        self.assertEqual(stage([W-1,W+1,1],32),([0,2,2],[1,1,1]))

    def test_matching_count_cuts(self):
        x=[W//32]*128
        small=stage(x,8)[0]
        large=stage(x,32)[0]
        self.assertEqual({a-b for a,b in zip(small,large)},{0,8,16,24})
        self.assertEqual((small[-1],large[-1]),(128,128))
        self.assertEqual(stage(x[:-1],32)[1],[32,32,32,31])

    def test_variable_charges(self):
        for vec,pair in [([126000]*8+[26400]*32,(40,9)),([105600]*8+[26400]*39,(40,47))]:
            self.assertEqual(tuple(stage(vec,cap)[0][-1] for cap in [8,32]),pair)

    def test_logical_quota_split(self):
        self.assertEqual(admit(32,32),[32])
        self.assertEqual(admit(32,31),[8,8,8]+[1]*7)
        self.assertEqual(admit(22,15),[8]+[1]*7)
        self.assertEqual(admit(32,0),[])
        self.assertEqual(admit(8,8),[8])
        self.assertEqual(admit(6,4),[1]*4)

    def test_quota_fallback_waits_for_flush(self):
        # With q=8 the older schedule may have persisted eight words
        # while a larger queue is still empty on disk at step 9.
        self.assertEqual(stage([22000]*9,8)[0][-1],8)
        self.assertEqual(stage([22000]*9,32)[0][-1],0)
        self.assertEqual(admit(9,8),[8])

    def test_ignore_does_not_pass(self):
        sample='test t ... ignored\ntest result: ok. 0 passed; 0 failed; 1 ignored; 0 measured; 994 filtered out;'
        summaries(sample,'t',994,True)
        with self.assertRaises(ValueError):
            summaries(sample,'t',994,False)

    def test_projection(self):
        result=runpy.run_path(str(ROOT/'verify.py'))['check']()
        self.assertEqual(result['finite_first_choices'],262336)
        self.assertEqual(result['matrix_processes'],6)


if __name__=='__main__':
    unittest.main()
