from pathlib import Path
import json,unittest
from hashlib import sha256
from fractions import Fraction as F
from bounds import dist,utility,fosd,terms
ROOT=Path(__file__).resolve().parent
def pin(f):return sha256((ROOT/f).read_bytes()).hexdigest()
def read(f):return json.loads((ROOT/f).read_bytes())
def pmf(x):return dist(((F(r),n),F(p)) for r,n,p in x)
class TestResults(unittest.TestCase):
    def test_identity(self):
        x=read('frozen.json')
        for k,p in x['hashes'].items():assert pin(k)==p
        s=read('plans.json')
        assert pin('frozen.json')==s['environment'] and not s['active']
        d=read('results.json')
        assert s['statistics']['applied']['tv01']==194
        assert s['statistics']['conflicts']['direct_tv01__bp_tv01']==0
        assert d['plan']==pin('plans.json') and d['witness']==pin('witnesses.json')
        assert read('timing.json')['result']==pin('results.json') and not d['active']
        assert s['plan_digest']=='98a5f96ebae30ab3cc4f95eb4944c862a18cdce4d36f03ab0cf2e5976528e4b4'
    def test_totals(self):
        d=read('results.json')
        assert d['coverage']['tv01']['within']==9
        for kind,rows in d['results'].items():
            assert rows['direct_tv01']==rows['bp_tv01']
            for name,v in rows.items():
                assert sum(v['paired'].values())==2048
                assert abs(v['mean']-.25*v['cvar']-.01*v['calls']-v['J'])<5e-15
                assert abs(v['J']-rows['original']['J']-v['delta'])<1.e-15
                assert len(v['delta_omit'])==16
            if kind=='own':
                for arm,r in d['own_policy_lower'].items():assert rows[arm]['delta']>r>0
            else:
                assert rows['direct_tv01']['paired']['down']==14
                assert min(rows['direct_tv01']['delta_omit'])>0>min(rows['direct_tv05']['delta_omit'])
    def test_actual(self):
        for key,v in read('witnesses.json').items():
            for label in ['own','independent']:
                b,a=map(pmf,v[label+'_pmf'])
                g=utility(a)-utility(b)
                assert g==F(v[label+'_gain'])
                if label=='own':
                    assert g>=F(v['own_lower'])>0
                    # A threshold-wise root bound also follows by linearity.
                    assert terms(b,a,(F(0),))[F(0)][0]>=F(v['own_lower'])
                    if key.startswith('fosd_'):assert fosd(b,a)
                elif key.endswith('_loss'):
                    assert F(v['max_tv'])>F(v['rad']) and g<0
if __name__=='__main__':unittest.main()
