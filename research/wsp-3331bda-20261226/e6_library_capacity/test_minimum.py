"""Small proofs on rational envelopes, finite assignment and the development receipts."""
import unittest
from decimal import Decimal,localcontext
from source import *
from exclusion import limits,verify
from intervals import segment,closest,pierce,clauses,MARGIN,TOL
from scope_lower import prune_zero
from union import choose_masks
from smaller import assemble

class Certificate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks,cls.keep=data()

    def test_coverage(self):
        self.assertEqual((len(self.tasks),len(self.keep)),(307,717))
        self.assertEqual(len(set(self.keep)|{t.key for t in self.tasks}),1024)
        for t in self.tasks:
            self.assertIsNotNone(link(t.original,t.tree))
            self.assertNotEqual(t.tree,t.original)

    def test_hyperbolic(self):
        with localcontext() as ctx:
            ctx.prec=100
            for i in (0,1,39,400,731,1559,1600,1951,3000):
                lo,hi=limits(F(i,100))
                exp=(Decimal(i)/100).exp()
                y=(exp-1)/(exp+1)
                self.assertLessEqual(Decimal(lo.numerator)/lo.denominator,y)
                self.assertGreaterEqual(Decimal(hi.numerator)/hi.denominator,y)

    def test_lower(self):
        certificate=read('exclusion.json')
        self.assertEqual(verify(self.tasks,certificate['weights']),certificate['proof'])
        with self.assertRaises(AssertionError):
            verify(self.tasks,[[0,0]])
        proof=read('positive.json')
        tasks,counts,ids=prune_zero(self.tasks)
        self.assertEqual((ids,counts),(proof['keys'],proof['counts']))
        self.assertEqual(verify(tasks,proof['proof']['weights']),proof['proof']['proof'])

    def test_segments(self):
        a=[]
        for j,t in enumerate(self.tasks):
            v,reason=segment(t)
            if v is not None:
                a.append((*v,j))
        self.assertEqual(len(a),112)
        trace=pierce(a)
        self.assertEqual(len(trace),10)
        for (j,d,jobs),(k,e,other) in zip(trace,trace[1:]):
            self.assertLess(segment(self.tasks[j])[0][1],segment(self.tasks[k])[0][0])
        self.assertEqual(sum(len(z[2]) for z in trace),len(a))
        self.assertTrue(all(not x['rejected'] for x in read('intervals.json')['hits']))

    def test_independent_bias(self):
        for t in self.tasks[:25]:
            x=closest(t)
            if x is None:continue
            for r,b in clauses(t):
                self.assertGreaterEqual(sum(a*v for a,v in zip(x,r,strict=True)),b)

    def test_catalog(self):
        self.assertEqual(len(choose_masks([1,2,3,4],3)),3)
        self.assertEqual(len(choose_masks([5,6,4],3)),1)
        book=read('catalog.json')
        chosen=choose_masks(list(map(int,book['masks'])),book['size'])
        self.assertEqual([book['order'][j] for j in chosen],book['solution'])

    def test_loaded(self):
        for p in sorted(HERE.glob('readouts_*.json')):
            sample=read(p.name)
            self.assertEqual(sample,assemble(self.tasks,sample))
            self.assertEqual(sum(q['n'] for q in sample),len(self.tasks))
            for q in sample:
                self.assertLessEqual(F(q['archive']['cost']),F(25,64))
                self.assertGreaterEqual(q['fp'],GAP)
                self.assertGreaterEqual(F(q['exact']),F(GAP))

    def test_extended(self):
        from frontier import frontier
        book=read('frontier.json')
        self.assertEqual(len(book['order']),53)
        for label,target in [('full',[124,206,259,306]),('supported',[115,188,235,272])]:
            d=book[label]
            masks=list(map(int,d['masks']))
            self.assertEqual(frontier(masks,53),d['frontier'])
            self.assertEqual([r['best'] for r in d['frontier']],target)
            self.assertEqual([r['number'] for r in d['frontier']],[1,1,1,1])
            self.assertEqual(choose_masks(masks,53),d['answer'])

    def test_last_task(self):
        from supported import present,project
        from partial import study
        study('verify')
        d=read('partial.json')
        self.assertEqual(d['skipped'],[35])
        t=self.tasks[35]
        self.assertEqual(t.key,'plain110')
        self.assertEqual(F(t.p['failure_probability']),F(1,4))
        useful=bounds(t.p,first(t.p))
        self.assertGreater(sum(useful[h][0] for h in t.cut),F(369,10000))
        self.assertGreater(sum(useful[h][1] for h in t.cut),F(78,100))
        for row in d['bank']:
            a,_=reload_actor(np.frombuffer(bytes.fromhex(row['delta']),dtype='<f8').reshape(4,49))
            tree=present(t.p,a)
            self.assertIsNone(link(t.original,tree))
            self.assertNotEqual(project(t.p,tree),project(t.p,t.tree))

    def test_filtered(self):
        from supported import study
        result=study(4,'verify')
        self.assertEqual(sum(r['n'] for r in result),272)
        self.assertEqual(sum(r['rejected_full'] for r in result),7)

if __name__=='__main__':
    unittest.main()
