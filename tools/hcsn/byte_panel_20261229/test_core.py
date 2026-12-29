"""Native Q24 boundary, drift, ordering and byte-panel decision checks."""
from .panel import Core,Q,Path,tempfile,need,math,json,fingerprint,DOC
from .judge import judge
import unittest

class Test(unittest.TestCase):
    def test_bounds(self):
        with tempfile.TemporaryDirectory() as d:
            c=Core(d,Path(d)/'weights')
            for a in (0,1,Q//2,Q-1,Q):
                for b in (0,1,Q//2,384*Q):
                    for lag in (0,1,32,256,384):
                        p=2*Q*b+a
                        no=c.apply(p,lag,0)
                        yes=c.apply(p,lag,1)
                        r=no%(2*Q)
                        self.assertEqual(yes//(2*Q)-no//(2*Q),r)
                        self.assertEqual(yes%(2*Q),(r+1)//2)
                        if lag==0:self.assertEqual(no,p)
            for p,t,x in [(Q+1,0,0),(0,-1,1),(0,385,0),(0,2,2)]:
                with self.assertRaises(ValueError):c.apply(p,t,x)
            self.assertEqual(c.weights,json.loads((DOC/'RECORDS.json').read_bytes())['q24_sha'])

    def test_scores(self):
        d=judge(DOC)
        self.assertEqual(d,json.loads((DOC/'JUDGED.json').read_bytes()))
        self.assertFalse(d['passed'])
        self.assertEqual(d['windows'],273)
        self.assertEqual(d['comparison']['256']['single']['positive'],6)

if __name__=='__main__':unittest.main()
