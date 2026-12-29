import copy
import unittest
from trial import *
from route import route


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev=data('development.json')
        cls.other=split(data('events.json'))

    def test_no_future_feedback(self):
        original,table=gains_before_scoring(self.dev,self.other)
        mask=copy.deepcopy(self.other)
        for r in mask['B']:
            r.pop('label')
            r.pop('markers')
            r.pop('events')
        masked,table2=gains_before_scoring(self.dev,mask)
        self.assertEqual(original,masked)
        self.assertTrue(np.array_equal(table,table2))

    def test_zero_and_budget(self):
        self.assertEqual(choose(np.zeros((6,4))),[1.]*6)
        for q in [[],[1]*7,[True,1,0,0,0,1.25],[float('nan')]*6]:
            with self.assertRaises(ValueError):
                target(q)

    def test_sources(self):
        ids=[set(v['repo'] for v in rows) for rows in (self.dev,self.other['A'],self.other['B'])]
        self.assertEqual(sum(map(len,ids)),len(set.union(*ids)))
        self.assertEqual(list(map(len,ids)),[7,7,7])

    def test_inert(self):
        m,w=load_model('compact')
        keys=primitive_keys(m,None)
        field,_=compile_projection(keys,[0.]*6)
        self.assertEqual(int(np.count_nonzero(field)),0)
        wt,_=compile_projection(keys,[2.]*6)
        self.assertEqual(int(np.count_nonzero(corrections(keys,wt)[31])),0)

    def test_relations(self):
        self.assertEqual(parse(['not','working']),[6,22])
        self.assertEqual(parse(['introduce','new','feature']),[7,23])
        self.assertEqual(parse(['error','during','installation']),[5,26])
        self.assertEqual(parse(['add','new','documentation']),[1,19])
        for q in [[],['one'],['no',123],['','aa']]:
            with self.assertRaises(ValueError):
                parse(q)

    def test_no_authority(self):
        v=route('compact','E2','M1','Please add support for the latest release',None)
        self.assertFalse(v['automatic_adoption'])
        self.assertEqual(v['authority'],'DENY_ALL')
        self.assertEqual(v['actions'],0)

if __name__=='__main__':
    unittest.main()
