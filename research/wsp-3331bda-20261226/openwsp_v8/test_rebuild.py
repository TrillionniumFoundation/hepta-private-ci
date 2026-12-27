import unittest
from rebuild import *
class Reconstruction(unittest.TestCase):
    def test_different_units(self):
        self.assertEqual(equal([100,100,0],['a','a','b']),50)
        self.assertEqual(mean([3,3,0]),2)
    def test_flip(self):
        self.assertEqual(signflip([1,1,1,1]),.125)
        self.assertEqual(signflip([1,1,1,1],['a','a','b','b']),.5)
        self.assertEqual(signflip([4,-4]),1.)
    def test_zero_not_loss(self):
        q=paired([1,1,0],[1,0,1])
        self.assertEqual((q['wins'],q['ties'],q['losses']),(1,1,1))
    def test_report(self):
        d=json.loads((ROOT/'report.json').read_bytes());M=d['models']
        self.assertEqual(d['source'],sha256((ROOT/'rebuild.py').read_bytes()).hexdigest())
        self.assertEqual(d['coverage'],2352);self.assertEqual(len(M),14)
        self.assertEqual(sum('repeat' in m for m in M.values()),4)
        self.assertEqual(sum(m['paired']['edit']['gain']>0 for m in M.values()),12)
        self.assertEqual(sum(bool(m['leaderboard']['adjusted_residual']) for m in M.values()),1)
        self.assertEqual(sum(bool(m['leaderboard']['first_diff']) for m in M.values()),9)
        for m in M.values():
            self.assertAlmostEqual(m['index'],sum(m['groups'][k]*n for k,n in [('skill',94),('read',43),('edit',31)])/168)
            self.assertEqual(sum(m['paired'][k]['n'] for k in m['paired']),23)
            self.assertEqual(m['skills']['main_n'],77)
        self.assertLess(d['fwsp']['largest_rounding_error'],.05)
        self.assertEqual(d['fwsp']['full']['wins'],5)
        self.assertLess(d['fwsp']['full']['median'],0)
        s=M['gpt-6.1-sol']['paired']['edit']
        self.assertEqual((s['wins'],s['ties'],s['losses']),(11,1,2))
        self.assertLess(s['by_group']['W4m'],0.)
if __name__=='__main__':unittest.main()
