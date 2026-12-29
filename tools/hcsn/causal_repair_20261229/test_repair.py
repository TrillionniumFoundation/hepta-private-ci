"""Regression cases for masking, interpretation, probe planning and abstention."""
from fractions import Fraction
from itertools import product
from unittest import TestCase, main
from unittest.mock import patch
import json

from adaptive import choose,ask
import semantics as s
import repair as r
import numpy as np


class SiteChecks(TestCase):
    def test_masked(self):
        sample = """hia-asm.v1 hepta.hia.program.v8 example
block entry(a:u64)
  z:u64 = const() {"value":0}
  p:bool = compare.ne(a,z)
"""
        no,site,op,line = next(s.sites(sample))
        self.assertEqual((no,site.witnesses,op),(4,((0,0),(1,0)),1))
        self.assertNotIn('compare.ne',site.masked)
        candidates = s.suggest(site.masked,[1/6]*6)
        self.assertEqual([k for k,c in candidates],list(range(6)))
        self.assertEqual(candidates[1][1],line)
        other = next(s.sites(sample.replace('.ne(','.ge(')))[1]
        self.assertEqual(site,other)
        self.assertEqual(s.suggest(site.masked,[0,1,0,0,0,0],1),[(1,line)])

    def test_input_limits(self):
        with patch.object(s,'assemble_program') as build:
            for schema,typ,op in [(s.SCHEMAS[0],'u32\nend','eq'),('v7','u64','eq'),
                                  (s.SCHEMAS[1],'u64','eq(x,y)')]:
                with self.assertRaises(ValueError):
                    s.template(schema,typ,op)
            with self.assertRaises(ValueError):
                s.probe(s.SCHEMAS[1],'u32','eq',2**32,1)
            build.assert_not_called()
        for mask,p in [('x:bool = compare.?(a,b)\nend',[1/6]*6),
                       ('x:bool = compare.?(a,b)',[float('nan')]*6),
                       ('x:bool = compare.eq(a,b)',[1/6]*6)]:
            with self.assertRaises(ValueError):
                s.suggest(mask,p)

    def test_cast(self):
        self.assertEqual(s.interval('u64','int.cast',[(0,255)],'{"mode":"wrap"}'),(0,255))
        self.assertEqual(s.interval('u8','int.cast',[(257,257)],'{"mode":"wrap"}'),(1,1))
        self.assertEqual(s.interval('u8','int.cast',[(2,257)],'{"mode":"wrap"}'),(0,255))
        self.assertEqual(s.witnesses((0,255),(0,255),True),((0,0),))

    def test_all_small_intervals(self):
        intervals = [(x,y) for x in range(5) for y in range(x,5)]
        def rel(x,y):
            return (x>y)-(x<y)
        for a,b in product(intervals,repeat=2):
            expected = {rel(x,y) for x in range(a[0],a[1]+1) for y in range(b[0],b[1]+1)}
            points = s.witnesses(a,b,False)
            self.assertEqual(expected,{rel(x,y) for x,y in points})
            self.assertEqual(len(points),len(expected))

    def test_compiler(self):
        for schema in s.SCHEMAS:
            self.assertTrue(s.accepted(schema,'bool','bool','eq'))
            self.assertFalse(s.accepted(schema,'bool','bool','le'))
            self.assertFalse(s.accepted(schema,'u64','usize','eq'))
            for typ in s.TYPES:
                cap = (1<<s.WIDTHS[typ])-1
                sig = {tuple(s.probe(schema,typ,k,a,b) for a,b in
                       [(cap,cap),(0,cap),(cap,0)]) for k in s.OPS}
                self.assertEqual(len(sig),6)


class Decisions(TestCase):
    def test_adaptive_bruteforce(self):
        signatures = tuple(tuple(fn(*w) for w in s.GLOBAL) for fn in s.ORACLE)
        for values in ([1]*6,[1,7,2,19,4,11],[7,29,121,13,108,1],[1,1,1,0,0,0]):
            p = [x/sum(values) for x in values]
            exact = list(map(Fraction,p))
            order = sorted(range(6),key=lambda i:-p[i])
            def score(first,second_false,second_true):
                cells = {}
                for i,v in enumerate(signatures):
                    second = second_true if v[first] else second_false
                    key = (v[first],v[second])
                    cells[key] = max(cells.get(key,0),exact[i])
                return sum(cells.values())
            best = max(score(*choice) for choice in product(range(3),repeat=3))
            val,plan = choose(p,signatures,2)
            self.assertEqual(val,float(best))
            achieved = 0
            for y,v in enumerate(signatures):
                got,cost = ask(signatures,order,lambda j:v[j],plan=plan)
                self.assertLessEqual(cost,2)
                self.assertIn(y,got)
                if got[0]==y:
                    achieved += exact[y]
            self.assertEqual(achieved,best)

    def test_abstention(self):
        order = np.array([[0,1,2,3,4,5]])
        allowed = np.array([[False,False,True,False,False,False]])
        y = np.array([2])
        for budget in r.BUDGETS:
            out = r.first_pass(order,y,allowed,np.ones_like(order),allowed,budget)
            self.assertEqual((out['abstain'],out['exact'],out['attempts']),
                             (int(budget<3),int(budget>=3),min(budget,3)))

    def test_invalid_oracle(self):
        sig = ((True,False),)*6
        with self.assertRaises(ValueError):
            ask(sig,list(range(6)),lambda _:False,fixed=(0,))

    def test_archived_counts(self):
        summary = json.loads((r.HERE/'diagnostic.json').read_bytes())
        for item in summary['stats'].values():
            self.assertEqual(sum(item['rank_histogram']),summary['n'])
            for val in item['checks'].values():
                for budget,result in val.items():
                    self.assertEqual(sum(result[k] for k in ('exact','alternative_local_match',
                                     'wrong_on_local_witness','abstain')),summary['n'])
                    self.assertLessEqual(result['attempts'],summary['n']*int(budget))
        for item in summary['two_query'].values():
            for key in ('first_two_local','adaptive_two_local'):
                self.assertEqual(sum(item[key][k] for k in ('exact_first_survivor',
                    'other_local_match','wrong_on_local_witness')),summary['n'])
                self.assertLessEqual(item[key]['queries'],summary['n']*2)


if __name__ == '__main__':
    main()
