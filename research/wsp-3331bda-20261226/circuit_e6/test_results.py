import json,unittest,hashlib
from pathlib import Path
import active
import numpy as np
HERE=Path(__file__).resolve().parent
def read(name):
    return json.loads((HERE/(name+'.json')).read_bytes())

class Validation(unittest.TestCase):
    def test_blind(self):
        d=read('results')
        for k,v in d['digests'].items():
            self.assertEqual(hashlib.sha256((HERE/k).read_bytes()).hexdigest(),v)
        s=d['results']['single']
        self.assertEqual(s['n'],64)
        self.assertEqual(s['unchanged_actions'],29)
        for r in s['methods'].values():
            self.assertEqual((r['root_n'],r['later_n'],r['plans']),(8192,4096,256))
        self.assertEqual(s['methods']['solver_c']['exact'],64)
        self.assertEqual(s['methods']['solver_c']['plans_changed'],0)
        self.assertEqual(s['methods']['tangent']['exact'],32)
        self.assertEqual(s['methods']['tangent']['plans_changed'],1)
        for k in ['double','clean']:
            self.assertEqual(d['results'][k]['methods']['solver_c']['writes'],0)
    def test_replay(self):
        a,b=read('rounding'),read('guarded')
        self.assertEqual(a['seed'],b['seed'])
        for k in b['results']:
            for n,r in b['results'][k].items():
                t=a['results'][k][n]
                self.assertEqual(t['writes'],r['proposed'])
                self.assertEqual(t['wrong'],r['declined'])
                self.assertEqual(r['approved_wrong'],0)
        self.assertEqual(b['results']['double']['float32_8']['declined'],2)
    def test_indistinguishable(self):
        r=read('active')
        d=read('ceiling')
        self.assertEqual(r['seed'],d['seed'])
        for group,g in r['results'].items():
            for precision,methods in g.items():
                for item in methods.values():
                    self.assertLessEqual(item['issued'],8*item['n'])
                    self.assertEqual(item['bad'],0)
                    if group!='single':
                        self.assertEqual(item['approved'],0)
        t=r['results']['single']['float16']
        self.assertEqual(t['active']['approved'],d['total']['active_success'])
        self.assertEqual(t['active']['ambiguous'],d['total']['ambiguous_witness'])
        self.assertEqual(sum(d['total'].values()),64)
        self.assertEqual(d['total']['ambiguous_witness'],33)

    def test_pool(self):
        # For a known linear column the first probe is zero, the second separates all 3 responses.
        model=dict(w1=np.ones((1,1)),b1=np.zeros(1),w2=np.ones((4,1)),b2=np.zeros(4))
        self.assertEqual(active.choose(model,np.array([[0.],[1.]]),[('w2',(1,0),55000,55002)],np.float32),1)
        limits=[('w2',(1,0),55000,75000)]
        self.assertEqual(sum(len(e[2]) for e in active.enumerate_grid(limits)),4096)
if __name__=='__main__':
    unittest.main()
