import unittest
from itertools import product

from policy import CELLS, MOTHER, MODES, Policy, ThetaMemory, Trace, text_program


class TestPolicy(unittest.TestCase):
    def test_memory(self):
        k = ThetaMemory(backend='hia')
        for m in MODES:
            for pos in range(16):
                t = Trace(m,k)
                for i in range(16):
                    t.tick(int(pos==i))
                    self.assertEqual(t.seen(1),i>=pos and m!='reset',(m,pos,i))
                    self.assertFalse(t.seen(4))

    def test_role(self):
        self.assertTrue(all(v.w != MOTHER.w for v in CELLS.values()))
        self.assertEqual(text_program("Do something else.", [],[])[0],None)
        self.assertEqual(text_program('Select nothing and click Submit.',[],[])[1],[])
        self.assertEqual(text_program('Click button ONE, then click button TWO.',[],[])[1],['ONE','TWO'])
        parent=CELLS['point']
        child=parent.split('less',{'button':-1})
        self.assertEqual(parent.w[0]-child.w[0],1)
        self.assertEqual(parent.w[1:],child.w[1:])

    def test_incomplete(self):
        k=ThetaMemory(backend='hia')
        p=Policy('full',k)
        n = {'kind':'button','xy':[40,70],'text':'Submit'}
        obs={'q':'Select absent and click Submit.','nodes':[n],'p':[]}
        self.assertIsNone(p.propose(obs))
        obs['q']='Type "abc" in all upper case letters in the text input and press Submit.'
        self.assertIsNone(p.propose(obs))
        obs['q']='Click on the "Finish" button.'
        self.assertIsNone(p.propose(obs))


if __name__=='__main__':
    unittest.main()
