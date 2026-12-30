"""Functional gate and provenance checks, no panel reads."""
import itertools
import os
import unittest
from pathlib import Path
import semantic_trial as t
from semantic_trial import field as f,data,native


def control(name='Open file',role='push button',blocked=False,exact=False):
    return (name,role,[12,20],(int(exact),0,0,0,0,int(not blocked),1,0,int(blocked)))


def values(row):
    return [sum(x*y for x,y in zip(row,w,strict=True)) for w in f.WEIGHTS]


class Functional(unittest.TestCase):
    def test_alias_and_boundaries(self):
        q='Switch to the effects layout'
        n=control('FX','check box')
        self.assertLess(values(f.row(q,n,False))[2],2368)
        self.assertGreaterEqual(values(f.row(q,n,True))[2],2368)
        self.assertNotEqual(f.terms('displaybackwards',True),('play','paus'))

    def test_reject_and_veto(self):
        q='the button that opens a file'
        good=f.row(q,control())
        self.assertGreaterEqual(values(good)[2],2368)
        self.assertEqual(t.gate([values(good)[2]]*2,2368),-1)
        self.assertLess(values(f.row('the checkbox that opens a file',control()))[2],2368)
        self.assertLess(values(f.row('the button that opens the next page',control('Previous page')))[2],2368)
        self.assertLess(values(f.row('the button that opens "file"',control()))[2],2048)
        a=values(f.row(q,control(blocked=True)))
        self.assertLess(a[2],2368)
        self.assertGreaterEqual(a[3],2368)

    def test_dictionary_isolated(self):
        q='the button that opens a file'
        a=t.events([dict(q=q,nodes=[control()])],{})
        b=t.events([dict(q=q,nodes=[control()])],{q:('open file','push button')})
        self.assertNotEqual(a[0][0],b[0][0])
        self.assertEqual(a[0][1:],b[0][1:])
        self.assertEqual(values(b[0][0][0])[0],2048)
        with self.assertRaises(ValueError):
            data.direct(Path('.'),[data.FRESH])
        with self.assertRaises(ValueError):
            t.events([dict(q=q,nodes=[],kind='function')],{})

    def test_veto_bounds(self):
        for z in itertools.product((0,1),repeat=11):
            event=(0,)*8+z
            score=values(event)[2]
            if event[8] or event[-1] or event[-2] or not event[10]:
                self.assertLess(score,2048)
            self.assertGreaterEqual(score,native.physical.core.LOW)
            self.assertLessEqual(score,native.physical.core.HIGH)

    def test_coordinates(self):
        ui=dict(nodes=[dict(i=1,p=-1,role='push button',name='Open file',
                            states=['visible','showing','sensitive','enabled'],box=[2,10,9,15])])
        item=data.aligned(ui,200,100,'the button that opens a file',2)
        self.assertEqual(item['nodes'][0][2],[13,35])
        self.assertEqual(set(item),{'q','nodes'})

    def test_seal(self):
        items=[dict(q='Open file',nodes=[control()])]
        out={k:[None] for k in t.MODELS}
        key=t.digest([t.digest(items),out])
        with self.assertRaises(ValueError):
            t.summarize(items,out,[],key)
        out['Relation'][0]=[12,20,None]
        with self.assertRaises(ValueError):
            t.summarize(items,out,[('negative',None)],key)

    @unittest.skipUnless(os.getenv('HCSN_WEIGHTS'),'provide parent for native checks')
    def test_physical_dispatch(self):
        w,c,info=native.write(Path(os.environ['HCSN_WEIGHTS']))
        self.assertEqual(info['changed_vs_prior'],5099)
        q='the button that opens a file'
        items=[dict(q=q,nodes=[control()]),dict(q=q,nodes=[control(blocked=True)]),
               dict(q=q,nodes=[control(blocked=True,exact=True),control()]),
               dict(q=q,nodes=[control(exact=True)]),dict(q=q,nodes=[])]
        out,m=t.predict(items,t.events(items,{}),w,c)
        self.assertEqual(out['Relation'],[[12,20,None],None,None,[12,20,None],None])
        self.assertEqual(out['NoStateVeto'][1],[12,20,None])
        self.assertEqual(out['NoStateVeto'][2],None)
        self.assertEqual(m['mismatches'],0)
        self.assertEqual(m['logical_event_uses'],15)
        self.assertLessEqual(m['hia_executions'],m['hia_uses'])


if __name__=='__main__':
    unittest.main()
