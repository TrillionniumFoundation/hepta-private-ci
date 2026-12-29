"""Independent invariants on tiny triples, a real 0.1B head and the public receipts."""
import json,unittest
from pathlib import Path
import os
from ..multihop_20261229.facts import CAPACITY
from .source import first_unanswered,choose,bind,deduplicate
from .lineage import gate,ROOT,existing_at
from .write import append,restore,existing
from .judge import oracle,counts,grade


class Contract(unittest.TestCase):
    def test_later_steps(self):
        q=[(1,(10,20,30)),(2,(20,)),(3,(30,40)),(1,(10,20,30))]
        self.assertEqual(first_unanswered(q,[(4,),(),(5,6),(4,7)]),[(4,20),(2,20),(7,30)])
        self.assertRaises(ValueError,first_unanswered,q,[])
        self.assertRaises(ValueError,first_unanswered,q[:1],[(1,2,3,4)])

    def test_conflict(self):
        def path(a,b,c):return [('Q'+str(a),'P'+str(b),'Q'+str(c))]
        u,a,r=deduplicate([path(1,2,3),path(1,2,4),path(1,2,4)+path(4,1,2),path(4,1,8)],
                            {(1,(2,))})
        self.assertEqual(u,{(1,2):4})
        self.assertEqual(a,{(4,1)})
        self.assertEqual(r['excluded_records'],2)

    def test_proposal(self):
        k,l,r,z,w=[(i,1) for i in range(1,6)]
        y,b=choose([r,k,k,z,l,w],{l:9},{k:2,l:4,z:1},{r})
        self.assertEqual(list(y.items()),[(k,2),(z,1)])
        self.assertEqual([b[t] for t in ('misses','distinct','eligible','ambiguous','already_active','unknown')],
                         [6,5,2,1,1,1])

    def test_truncate(self):
        db={(i+1,1):1 for i in range(CAPACITY-1)}
        k,l=(2,2),(1,2)
        y,r=choose([k,l],db,{k:1,l:2},set())
        self.assertEqual((y,r['capacity_drop']),({l:2},1))
        self.assertRaises(ValueError,choose,[k],db,{k:1},{k})

    def test_gate(self):
        q=[(1,(3,4)),(1,(3,4,5))]
        a=[(2,3),(2,)]
        b=[(2,3),(2,3,4)]
        self.assertTrue(gate(q,a,b,3,True)['passed'])
        self.assertFalse(gate(q,a,b,2,True)['passed'])
        self.assertFalse(gate(q,a,b,3,False)['passed'])
        self.assertFalse(gate(q,a,[(4,3),(2,)],3,True)['passed'])

    def test_frozen_priority(self):
        x=[(1,(1,2)),(1,(1,2,3))]
        self.assertEqual(oracle({(1,1):5},{(1,1):3,(5,2):7},x),[(5,7),(5,7)])

    def test_grade(self):
        q=(1,(1,2))
        y=grade([None,q,q],{q:(5,2)},[2,2,4])
        self.assertEqual(y,[0,1,-1])
        c=counts(y,[0,0,0],[1,1,1])
        self.assertEqual((c['net_delta'],c['subjects_up'],c['subjects_down']),(0,0,0))

    def test_chain(self):
        r=json.loads((ROOT/'hcsn_fact_feedback_20261229/LINEAGE.json').read_bytes())
        last=r['start']
        for row in r['rounds']:
            self.assertEqual(row['prior'],last)
            self.assertTrue(row['gate']['passed'] and row['inverse_verified'] and row['gate']['old_bytes_equal'])
            self.assertEqual(row['write']['key_changes']+row['write']['changed'],324*row['inserted'])
            last=row['checkpoint']
        self.assertEqual(r['final'],last)
        self.assertEqual(r['seal'],bind([(s['checkpoint'],s['insert_sha256']) for s in r['rounds']]))

    @unittest.skipUnless('FROZEN_STEM' in os.environ,'physical archive required')
    def test_cross_page(self):
        from ..multihop_20261229.physical import Resident
        m=Resident(Path(os.environ['FROZEN_STEM']))
        keys=[(n+1,1) for n in range(1023)]
        m.configure(keys)
        m.overwrite(range(len(keys)),[3]*len(keys))
        before=m.digest()
        occupied=existing(m)
        edits={(1,2):2,(2,2):3,(3,2):4}
        log,c=append(m,edits,None)
        self.assertEqual(c['changed']+c['key_changes'],324*3)
        self.assertEqual(occupied,existing_at(m,1023))
        self.assertEqual(m.evaluate([(1,(2,2,2,1)),(2,(1,)),(2,(9,))])[0],[(2,3,4,3),(3,),()])
        a,idx,_,_=log[1][-1]
        a[idx]+=1
        altered=m.digest()
        self.assertRaises(ValueError,restore,m,log)
        self.assertEqual(altered,m.digest())
        a[idx]-=1
        restore(m,log)
        self.assertEqual(m.digest(),before)
        self.assertRaises(ValueError,restore,m,log)
