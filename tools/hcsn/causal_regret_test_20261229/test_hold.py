"""Tests using only earlier panels and arithmetic examples."""
import unittest
from registry import *
from screen_test import refs
from combine_reports import analyze,FULL,accepted
from continue_mixture import Field,Continue,starting,sources
from receiver import Receiver


class Holdout(unittest.TestCase):
    def test_partition(self):
        obj=inventory()
        self.assertEqual(obj,load(HOME/'selection.json'))
        self.assertNotIn(HOLD,obj)
        sealed={r[1] for r in load(CROSS/'trees.json')[HOLD]['files']}
        self.assertFalse(sealed & {r[1] for m in obj.values() for r in m['files']})
        self.assertEqual(list(map(len,refs())),[711,13,16])

    def test_summary(self):
        losses={k:{name:float(name!='global') for name in FULL} for k in range(12)}
        counts={k:{'n':15} for k in losses}
        self.assertTrue(analyze(list(losses),losses,counts)['passing'])
        self.assertFalse(analyze(list(losses)[:-1],losses,counts)['passing'])
        for row in losses.values():
            row['ratio_only']=.0002
        self.assertFalse(analyze(list(losses),losses,counts)['passing'])
        self.assertFalse(accepted('kept',dict(n=8,score=.80,status='near')))
        self.assertTrue(accepted('all',dict(n=1,status='short')))

    def test_legacy(self):
        repo=ARMS[0]
        name,(r,x)=next(sources(CROSS/'data',repo))
        live=Continue(Field('0.1B'),starting())
        got=live.step_file(r,x,True)
        expected=load(DEV/'results/report.json')['repos'][repo]['files'][name]
        self.assertEqual(got['digest'],expected['digest'])
        self.assertEqual(got['wallet'],expected['wallet'])
        old=Receiver(None)
        old.reset_repository()
        self.assertEqual(old.replay(r,x)[0],load(CROSS/'report.json')['repos'][repo]['files'][name])
        live.source=live.bank.edit.z[0].copy()
        live.start={}
        first=live.step_file(r,x)
        baseline=old.replay(r,x)[0]
        self.assertEqual(first['nll']['dual'],baseline['nll']['rolling_dual'])
        self.assertEqual(first['source'],baseline['receipt']['after'])


if __name__=='__main__':
    unittest.main()
