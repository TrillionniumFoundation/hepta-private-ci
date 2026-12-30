"""Local fixture for the full physical-to-VM pipeline. No external inputs."""
from pathlib import Path
import unittest
import os
import semantic_refusal_trial as t


def button(text,x,enabled):
    return [text,'push button',[x,20],[0,0,0,0,0,int(enabled),1,0,int(not enabled)]]


def items():
    # Both items are typed, and the complete phrase wins over a strict subset.
    q='the button that opens a file'
    return [dict(q=q,nodes=[button('Open file',10,False),button('Open',40,True)]),
            dict(q=q,nodes=[button('Open file',10,True),button('Open',40,True)]),
            dict(q=q,nodes=[button('Open file',10,True),button('Open file',40,False)])]


class Pipeline(unittest.TestCase):
    def test_changed_or_truncated(self):
        obs=items()
        out={m:[None]*3 for m in t.MODELS}
        traces=[{} for _ in obs]
        labels=[('function',[5,15,16,25])]*3
        seal=t.digest([t.digest(obs),out,traces])
        with self.assertRaises(ValueError):
            t.summarize(obs,out,traces,labels[:-1],seal,False)
        out['PointerVeto'][1]=[20,20,None]
        with self.assertRaises(ValueError):
            t.summarize(obs,out,traces,labels,seal,False)
        with self.assertRaises(ValueError):
            key=t.digest([t.digest(obs),out,traces])
            t.summarize(obs,out,traces,labels,key,False)

    @unittest.skipUnless(os.getenv('HCSN_WEIGHTS'),'physical fixture needs read-only parent')
    def test_native(self):
        w,c,meta=t.native.write(Path(os.environ['HCSN_WEIGHTS']))
        self.assertEqual(meta['child'],t.CHILD)
        obs=items()
        out,trace,info=t.predict(obs,w,c)
        self.assertEqual(out['Relation'],[[40,20,None],[10,20,None],[10,20,None]])
        self.assertEqual(out['NoStateVeto'],[[10,20,None],[10,20,None],None])
        self.assertEqual(out['PointerVeto'],[None,[10,20,None],None])
        self.assertEqual(info['mismatches'],0)
        labels=[('function',[5,15,16,25])]*3
        seal=t.digest([t.digest(obs),out,trace])
        r=t.summarize(obs,out,trace,labels,seal,True)
        self.assertEqual(r['withdrawals'],{'tie':1,'disabled_pointer':1})
        self.assertEqual(r['withdrawals_by_outcome'],{'correct_action':1,'wrong_action':1})


if __name__=='__main__':
    unittest.main()
