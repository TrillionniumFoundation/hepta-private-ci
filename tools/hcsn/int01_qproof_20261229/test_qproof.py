"""Check binding, integrity, proof replay and mutation detection."""
import json
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from lift import OUT,Block,parse,sha,sources
from bind import reconstruct
import counters
import proof

REPO=HERE.parents[2]


class Row(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.writer,cls.readers=sources(REPO)

    def test_identity(self):
        expected=json.loads((OUT/'BIND.json').read_text())
        for k,v in [('writer',self.writer),*[(str(n),r) for n,r in self.readers.items()]]:
            data=reconstruct(v,k=='writer')
            self.assertEqual(expected[k],dict(bytes=len(data),source=sha(v.encode()),core=sha(data)))

    def test_solver(self):
        results=proof.run(REPO)
        self.assertEqual(results,json.loads((OUT/'PROOF.json').read_text()))
        self.assertEqual((len(results['groups']),results['claims']),(17,189))
        self.assertTrue(all(v['premise']=='sat' and v['counterexample']=='unsat'
                            for v in results['groups'].values()))

    def test_counters(self):
        found=counters.run(REPO)
        self.assertEqual(len(found),8)
        self.assertEqual(found,json.loads((OUT/'COUNTERS.json').read_text()))

    def test_rejected_edges(self):
        raw=self.readers[12]
        for old,new in [('badlength()','badentry()'),('ok row','first row'),
                        ('s0,s1,s2,s3,total','s1,s0,s2,s3,total'),('ret(success)','ret(want)')]:
            with self.assertRaises(ValueError):
                parse(raw.replace(old,new,1))

    def test_layout(self):
        raw=self.readers[12].replace('buf,i5,top','buf,i4,top')
        with self.assertRaisesRegex(ValueError,'exact result layout'):
            proof.rounding(None,parse(raw),12,[0]*4)

    def test_disjoint_or(self):
        raw=self.readers[12].replace('bit.or(left,d0)','bit.or(left,d2)')
        with self.assertRaisesRegex(ValueError,'OR positions'):
            Block(parse(raw)['result'])

    def test_low_mask(self):
        raw=self.readers[12].replace('16777215','16777214',1)
        with self.assertRaisesRegex(ValueError,'low mask'):
            Block(parse(raw)['sum'])


if __name__=='__main__':
    unittest.main()
