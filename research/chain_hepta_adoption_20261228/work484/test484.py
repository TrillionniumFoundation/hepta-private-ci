import math
from pathlib import Path
import runpy
import unittest

m=runpy.run_path(str(Path(__file__).with_name('verify484.py')))

class Checks(unittest.TestCase):
    def test_earliest_valid(self):
        curve=list(zip(range(0,101,25),[5,3,2,3,2]))
        self.assertEqual(m['selected'](curve),50)
        self.assertEqual(m['selected']([[i,3] for i in range(0,101,25)]),0)

    def test_orders_and_shapes(self):
        self.assertEqual([m['groups'](s)[2].split('.')[1] for s in m['SEEDS']],list('ABC'))
        for s in m['SEEDS']:
            self.assertEqual(sorted(m['groups'](s)),sorted(m['GROUPS']))
        self.assertEqual(m['parameters']('gru29'),25544)
        self.assertEqual(m['parameters']('gru32'),29312)

    def test_chapter_tails(self):
        lengths=[256*v+r for v,r in zip([55]*11+[65],[140]*11+[218])]
        self.assertEqual(sum(lengths),173278)
        cuts=[4332]
        for x in lengths:
            cuts.append(cuts[-1]+x+1)
        geometry=m['book_geometry'](cuts)
        self.assertEqual(geometry['tail_targets'],1758)
        self.assertEqual(geometry['full_targets'],171520)

    def test_tail_bound(self):
        # For a synthetic distribution the Jensen bound holds tightly
        # when exp(2*L) is proportional to short-block lengths.
        ts=[5,16,32]
        for factor in (1,10,10000,10**8):
            losses=[math.log(k*factor)/2 for k in ts]
            risk=math.log((sum(ts)*factor+679)/682)/2
            gap=m['tail_budget'](ts,risk)-sum(t*v for t,v in zip(ts,losses))
            self.assertGreaterEqual(gap,0)
            self.assertAlmostEqual(gap,sum(ts)*math.log1p(679/(sum(ts)*factor))/2,places=9)

    def test_price_intervals(self):
        q=m['weight_interval']
        def row(t,d):return dict(cpu=t,pg12=d)
        a=q([row(2,-3),row(-1,1)],'cpu')
        self.assertEqual(a,dict(nonempty=True,strict_lower=1,strict_upper=1.5,zero_allowed=False))
        self.assertFalse(q([row(-1,1),row(2,-2)],'cpu')['nonempty'])
        self.assertTrue(q([row(-1,-1),row(0,-1)],'cpu')['zero_allowed'])

    def test_observed(self):
        source,wit,idx=m['read_input']()
        r,h=m['unpack'](2963)
        obs,g=m['verify_receipt'](2963,r,source,wit,idx)
        self.assertEqual(len(obs['rows']),8)
        self.assertEqual(obs['rows']['default.C']['selected_update'],400)
        self.assertEqual(g['full_targets']+g['tail_targets'],173278)
        self.assertNotEqual(obs['initial_validation_fast_minus_default'],0)

if __name__=='__main__':
    unittest.main()
