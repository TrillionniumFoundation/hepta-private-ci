"""Use python3 -B test_three.py ../e6_library_capacity -v."""
from base import *
from freeze3 import plan,NAMES
from fresh import evaluate,material,DEN
from migration import audit,readslot,verify_slot,Locks,transversal
import unittest,copy
from math import comb

class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks,cls.kept=data()
        cls.config=read3('frozen.json')
        cls.fresh=read3('fresh.json')

    def test_seal(self):
        self.assertEqual(plan(),self.config)
        self.assertEqual(tag(self.config),self.fresh['freeze'])
        self.assertEqual(read3('chains.json'),read3('escape.json'))
        self.assertEqual(self.config['winner'],'chains')
        self.assertEqual(self.config['prior'],['four_1','four_2','four_3'])
        self.assertNotEqual(SEED,TRAIN)
        prior=read3('catalog3.json')
        self.assertEqual(prior['table'][2]['tested'],comb(len(prior['order']),3))
        self.assertEqual(prior['table'][2]['best'],268)

    def test_actors(self):
        self.assertEqual((len(self.tasks),len(self.kept)),(307,717))
        for key in NAMES:
            item=read3(key+'.json')
            self.assertEqual(item,evidence(self.tasks,vectors(key)))
            self.assertEqual(len(item['parts']),3)
            for row in item['parts']:
                self.assertGreaterEqual(F(row['exact']),F(GAP))
                self.assertGreaterEqual(row['fp'],GAP)
                self.assertLessEqual(F(row['archive']['cost']),F(25,64))

    def test_hitting(self):
        self.assertIsNone(transversal([[0,1],[0,2],[1,2]],1))
        self.assertEqual(len(transversal([[0,1],[0,2],[1,2]],2)),2)
        self.assertIsNone(transversal([[1],[2],[3],[4]],3))
        self.assertEqual(transversal([],0),())

    def test_exclusions(self):
        self.assertEqual(audit(self.tasks,'verify'),read3('migration.json'))
        tab=Locks(self.tasks,'chains')
        records=readslot(0)
        self.assertEqual(len(tab.open),11)
        with self.assertRaises(AssertionError):
            bad=copy.deepcopy(records)
            bad[0][2][1][0][0][1]=0
            verify_slot(tab,0,bad)
        with self.assertRaises(AssertionError):
            verify_slot(tab,0,records[:11])

    def test_independent(self):
        actors=material(self.config)
        worlds=sample(SEED,N_HOLD)
        self.assertEqual(len(worlds),2)
        for label,panel in worlds.items():
            actual=evaluate(label,panel,actors)
            self.assertEqual(actual,self.fresh['panels'][label])
            arm=actual['arms']['new3']
            self.assertEqual(arm['root']+arm['later'],arm['matched'])
            self.assertEqual(arm['matched']+arm['fallback']+actual['unchanged'],N_HOLD)
            self.assertGreaterEqual(arm['smallest'],GAP)
            self.assertGreater(F(arm['J_lower']),0)
            self.assertLessEqual(arm['checks'],3*actual['changed'])

    def test_posthoc(self):
        z=read3('post.json')
        self.assertEqual(z['fresh'],tag(self.fresh))
        self.assertEqual(set(z['scores']),{'learned','independent'})
        for laws in z['scores'].values():
            for label,arms in laws.items():
                for k,a in arms.items():
                    lower=self.fresh['panels'][label]['arms'][k]
                    v=a['benefit']
                    self.assertAlmostEqual(v['J'],v['mean']+.25*v['CVaR95']+.01*v['calls'],places=11)
                    self.assertGreaterEqual(v['J'],float(F(lower['J_lower']))-1.e-10)
                    self.assertGreaterEqual(v['CVaR95'],-1.e-10)
                    self.assertAlmostEqual(a['metrics']['accuracy'],arms['parent']['metrics']['accuracy'])

if __name__=='__main__':unittest.main()
