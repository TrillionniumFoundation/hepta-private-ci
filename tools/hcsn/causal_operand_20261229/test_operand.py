"""Check invariance, prior budgets, the unchanged full_online and native-free direct replay."""
import unittest
from trial_operand import *
from operand import events,features,register,train_data
from codepool import Engine, IDX as PREVIOUS


def decode(raw):
    rows=events(raw)
    return rows,features(raw,rows)


TEXT="""fn sample(a:u64)
zero:u64 = const() {"value":48}
r:bool = compare.ge(a,zero)
nine:u64 = const() {"value":57}
s:bool = compare.le(a,nine)
block head(a:u64)
b:u64 = const() {"value":1}
t:bool = compare.eq(a,b)
"""


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine=Transfer(None)

    def test_labels_and_identifiers(self):
        y,x=decode(TEXT)
        changed=TEXT.replace('compare.ge','compare.ne').replace('compare.le','compare.gt')
        changed=changed.replace('zero','value').replace('nine','tmp').replace('r:bool','variable:bool')
        v,z=decode(changed)
        self.assertEqual(x,z)
        self.assertNotEqual(y,v)
        self.assertEqual([r[8] for r in x],[-1,0,-1])
        self.assertEqual([r[1] for r in y],[r[1] for r in v])

    def test_suffix(self):
        y,x=decode(TEXT)
        t,u=decode('\n'.join(TEXT.splitlines()[:3]))
        self.assertEqual(y[:1],t)
        self.assertEqual(x[:1],u)
        _,v=decode(TEXT.replace('57','99').replace('compare.eq','compare.lt'))
        self.assertEqual(v[0],x[0])

    def test_frozen_baseline(self):
        _,records=train_data()
        rows,side=records[73]
        initial=Engine(None)
        initial.reset()
        self.engine.reset()
        for (_,j,y),x in list(zip(rows,side))[:64]:
            p,_,_,_=self.engine.predict(j,x)
            old,_=initial.predict(j)
            np.testing.assert_array_equal(p[0],old[PREVIOUS['full_online']])
            initial.reveal(y)
            self.engine.reveal(y)

    def test_observation_and_physical(self):
        rows,x=decode(TEXT)
        self.engine.reset()
        _,j,y=rows[0]
        p,_,_,_=self.engine.predict(j,x[0])
        with self.assertRaises(ValueError):
            self.engine.predict(j,x[0])
        self.engine.reveal(y)
        with self.assertRaises(ValueError):
            self.engine.reveal(y)
        np.testing.assert_allclose(p[IDX['smoothed']],p[IDX['dual']],atol=2e-6)
        result,_=replay(self.engine,rows,x)
        self.assertLess(result['physical']['max_log_error'],2e-5)
        self.assertLess(result['physical']['silent'],2e-6)

    def test_filename_free(self):
        rows,x=decode(TEXT)
        a,_=replay(self.engine,rows,x)
        b,_=replay(self.engine,[[i+500,j,y] for i,j,y in rows],x)
        self.assertEqual(a,b)

    def test_selection(self):
        group=register()
        self.assertEqual(group,load(ROOT/'sources.json'))
        first={r[1] for r in load(POOL/'sources.json')['files']}
        second={r[1] for r in group['files']}
        self.assertEqual(len(second),64)
        self.assertFalse(first.intersection(second))


if __name__=='__main__':
    unittest.main()
