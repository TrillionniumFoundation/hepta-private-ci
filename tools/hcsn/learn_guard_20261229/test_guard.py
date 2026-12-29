"""Independent limits, round-trip and data-boundary checks."""
import json
from pathlib import Path
import sys
import unittest
from replay import OUT,ARMS,read,controls
from bounded import INDEX,Q,q24,bound,build,choose,trace
import numpy as np

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))


class GuardTests(unittest.TestCase):
    def test_truncation_bound(self):
        for den in range(1,15):
            for a in range(-48,49):
                for b in range(-48,49):
                    self.assertLessEqual(abs(int(a/den)-int(b/den)),(abs(a-b)+den-1)//den)

    def test_box_and_rejection(self):
        sample=np.zeros((8,1024),dtype='<i8')
        diff=np.arange(-16,17,dtype='<i8')
        sample[:,INDEX[1:]]=np.sign(diff[1:])*8*Q
        worst,local=bound(sample,diff)
        self.assertTrue(np.all(local==worst))
        sample[0,0]=8*Q+1
        with self.assertRaises(ValueError):
            bound(sample,diff)
        with self.assertRaises(ValueError):
            q24(np.array([float('nan')]))

    def test_zero_margin_and_shadow(self):
        h=np.zeros((8,1024),dtype='<i8')
        base=np.zeros(1025,dtype='<f4')
        delta=[Q//4]+[0]*32
        row,e,u,b=choose(base,delta,h,np.zeros(8,dtype='<i8'),True)
        self.assertTrue(np.array_equal(row,base))
        self.assertIsNone(e)
        self.assertEqual(u,0)
        row,e,u,b=choose(base,delta,h,np.full(8,Q//2,dtype='<i8'),True)
        self.assertEqual(e,1)
        self.assertEqual(u,Q//8)
        self.assertAlmostEqual(float(row[-1]),.125)

    def test_synthetic_prefix(self):
        base=np.zeros(1025,dtype='<f4')
        base[-1]=.5
        h=np.random.default_rng(4100).integers(-8*Q,8*Q+1,size=(8,1024),dtype='<i8')
        y=[1,0,0,1,0,1,0,1]
        scores=np.array([[Q*(j+1)//9]*28 for j in range(8)])
        s=trace(list(range(1,9)),scores)
        rows,raw,cert=build(base,h,scores,s,y)
        self.assertTrue(np.array_equal(rows[1],base))
        for k in range(6):
            g=cert[k][1]
            self.assertLessEqual(g,Q//8)
            actual=abs(q24(rows[k])-q24(base))
            self.assertEqual(int(8*sum(actual[:1024])+actual[1024]),g)
            self.assertFalse(np.any(np.delete(actual,np.sort(INDEX))))
        self.assertEqual(raw[0][1],raw[2][1])
        self.assertEqual(raw[0][2],raw[2][2][::-1])
        self.assertEqual(raw[3][2],raw[0][2][3:]+raw[0][2][:3])

    def test_input_blocks(self):
        _,t,y=read(ROOT)
        self.assertEqual(y.shape,(92,16))
        self.assertEqual(len(t),92)
        parent=np.full((92,7),.5)
        a=controls(y,parent)
        changed=y.copy()
        changed[:,-1]=1-y[:,-1]
        b=controls(changed,parent)
        for k in a:
            self.assertTrue(np.array_equal(a[k],b[k]))

    def test_verified_artifacts(self):
        facts=json.loads((OUT/'RESULT.json').read_bytes())
        shadow=json.loads((OUT/'CROSS.json').read_bytes())
        for k,v in shadow['digests'].items():
            self.assertEqual(facts['physical'][k],v)
        self.assertFalse(facts['primary_pass'])
        self.assertFalse(facts['additional_value_pass'])
        self.assertEqual(facts['writes']['paired']['updates'],92)
        self.assertEqual(facts['raw_counts']['paired']['endpoints_after_clip'],0)
        for k in ARMS[:6]:
            self.assertLessEqual(facts['writes'][k]['maximum_universal_q24'],Q//8)


if __name__=='__main__':
    unittest.main()
