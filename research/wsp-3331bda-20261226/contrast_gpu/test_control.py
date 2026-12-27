from check import ROOT,audit,source,np,json,projection
import unittest
class Check(unittest.TestCase):
    def test_repeat(self):
        r=audit()
        assert r==json.loads((ROOT/'cpu.json').read_bytes())
        assert r['results']['stable']['expected_brier_improved']==128
        for k in ['null','vanish','reverse']:assert r['results'][k]['expected_brier_improved']==0
    def test_reused(self):
        r=source()
        assert {r['results'][k]['problem'] for k in ('stable','reverse','vanish')}=={'positive'}
        for z in r['fits'].values():
            assert len(set(z['weights'][k]['sha'] for k in ('direct','bp64','bp512')))==1
        for k,z in r['results'].items():
            assert z['rows']['bp64']==z['rows']['bp512']==z['rows']['direct']
    def test_projection(self):
        a=np.array([[1.,1.,1.,1.,1.,1.,1.],[0.,1.,-3.,5.,4.,0.,2.]])
        v=projection(a)
        assert np.min(v)==1/512 and np.max(abs(v[0]-1/7))<1.e-12
        assert np.max(abs(projection(v)-v))<1.e-12
if __name__=='__main__':unittest.main()
