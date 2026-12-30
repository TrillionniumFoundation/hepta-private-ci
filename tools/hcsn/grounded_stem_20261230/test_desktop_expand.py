"""Input and source controls, no new panel reads."""
import copy
import itertools
import os
from pathlib import Path
import unittest

import desktop_measure as probe
from desktop_measure import tree,physical
import numpy as np


def example(count=4):
    return dict(nodes=[dict(i=i,p=-1,role='push button',name='Choice '+str(i),
                      states=['showing','visible','enabled','sensitive'],box=[10*i,8,9,11])
                 for i in range(count)],xstack=[])


class TestDesktop(unittest.TestCase):
    def test_scaled_pixel_centre(self):
        t=example()
        a=tree.prepare(t,900,100,'Choice 2',2)
        self.assertEqual(a['raw'][0],[4,13])
        self.assertEqual(a['converted'][0],[9,27])
        self.assertEqual(a['all_xy'],a['converted'])
        with self.assertRaises(ValueError):
            tree.prepare(t,900,100,'Choice 2',3)

    def test_capacity_nesting(self):
        t=example(76)
        a=tree.prepare(t,900,100,'Choice 74',1)
        self.assertEqual((a['cut'],len(a['bits']),len(a['all_xy'])),(16,64,76))
        self.assertEqual(a['converted'],a['all_xy'][:16])
        self.assertIn([744,13],a['converted'])
        t['nodes'][3]['states'].remove('visible')
        b=tree.prepare(t,900,100,'Choice 3',1)
        self.assertNotIn([34,13],b['all_xy'])

    def test_popup_ownership_not_general_occlusion(self):
        n=example(1)['nodes'][0]
        n.update(p=1,role='menu item',box=[32,50,98,13])
        frame=dict(i=1,p=2,role='frame',name='window',states=['showing','visible'],box=[0,0,300,200])
        t=dict(nodes=[n,frame,dict(i=2,p=-1,role='application',states=[])],xstack=[[0,[0,0,300,200],None,False,''],[1,[30,40,100,100],None,True,'']])
        a=tree.prepare(t,300,200,'Choice 0',1)
        self.assertEqual((a['cut'],a['popup']),(0,[True]))
        for field,value in [('role','push button'),('box',[32,50,10,13])]:
            v=copy.deepcopy(t)
            v['nodes'][0][field]=value
            self.assertFalse(tree.prepare(v,300,200,'Choice 0',1)['bits'])
        t['xstack'][1][3]=False
        self.assertFalse(tree.prepare(t,300,200,'Choice 0',1)['bits'])

    def test_exact_title_and_status(self):
        t=example()
        query='the "Choice 1" button'
        for bad in (False,True):
            if bad:
                t['nodes'][1]['states'].remove('enabled')
            a=tree.prepare(t,200,200,query,1)
            scores=[sum(x*y for x,y in zip(r,tree.STRICT,strict=True)) for r in a['bits']]
            self.assertEqual(tree.pick(scores,2048),-1 if bad else 1)
        self.assertEqual(tree.pick([2300,2300,0],2048),-1)

    def test_veto_cube(self):
        for row in itertools.product((0,1),repeat=physical.D):
            score=sum(a*b for a,b in zip(row,tree.STRICT,strict=True))
            if not row[0] or row[-1] or row[-2]:
                self.assertLess(score,2048)
        self.assertEqual(probe.check_hia_cube(),1024)

    def test_event_contract(self):
        enc=physical.encode(list(itertools.product((0,1),repeat=physical.D)))
        self.assertTrue(np.allclose(np.sum(enc*enc,axis=1),1.,atol=2e-7))
        for bad in ([[2]*physical.D],[[True]*physical.D],[[1]*(physical.D-1)]):
            with self.assertRaises(ValueError):
                physical.encode(bad)

    def test_summary_missing_or_mutated(self):
        item=tree.prepare(example(),200,200,'Choice 1',1)
        items=[item]
        outputs={k:[None] for k in probe.MODES}
        seal=probe.digest([probe.digest(items),outputs])
        refs=[('negative',None)]
        r=probe.report(items,outputs,refs,seal)
        self.assertEqual(r['all_cases']['models']['Strict64']['stopped'],1)
        with self.assertRaises(ValueError):
            probe.report(items,outputs,[],seal)
        outputs['Strict64']=[[14,13,None]]
        with self.assertRaises(ValueError):
            probe.report(items,outputs,refs,seal)

    @unittest.skipUnless(os.environ.get('HCSN_WEIGHTS'),'set HCSN_WEIGHTS for physical cube')
    def test_physical_all_512_events(self):
        w,c,report=physical.make(Path(os.environ['HCSN_WEIGHTS']))
        self.assertEqual(report['parameters'],100824092)
        measured=physical.verify_cube(w,c)
        self.assertEqual((measured['events'],measured['decoded'],measured['mismatches']),(512,1024,0))
        self.assertLess(measured['maximum_error'],measured['limit'])


if __name__=='__main__':
    unittest.main()
