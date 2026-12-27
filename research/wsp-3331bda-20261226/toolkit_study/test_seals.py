from repack import PIN,sources,DEN,t,ARMS
from pathlib import Path
import unittest
D=Path(__file__).resolve().parent
def check(name,pin):
    raw=(D/name).read_bytes()
    assert t.sha(raw)==pin
    return t.json.loads(raw)
class Check(unittest.TestCase):
    def test_frozen(self):
        old=check('sealed.json',PIN)
        now=check('tight.json','1f444e238f772b82b3f143c738ec7a905f8e7d5c062231aa16dd2a3c774a2cf2')
        assert now['code']==sources() and now['prior']==PIN
        assert old['inputs']==now['inputs'] and len(old['inputs'])==3
        assert old['config']==now['config'] and len(old['observations'])==4
        for s in [old,now]:
            assert not s['active'] and s['restored']
            assert s['readouts']['aligned']['after']==s['readouts']['gradient']['after']
            assert len({z['after'] for z in s['readouts'].values()})==3
    def test_hard(self):
        old=check('sealed.json',PIN)
        now=t.json.loads((D/'tight.json').read_bytes())
        for arm in ARMS[1:]:
            a,b=old['readouts'][arm],now['readouts'][arm]
            assert b['old']==a['after'] and b['base']==a['base'] and b['vs_prior']>0
            r=b['certificate']
            k,c,s,v,f=[r[x] for x in ('numerator','ceiling','delta_squared','base_squared','following_squared')]
            assert 0<k<c<DEN==r['denominator']
            assert 2500*max(s,0)<=v<2500*min(f,b['old_delta_squared'])
            assert (s/v)**.5==r['relative_norm']<.02
            assert abs((b['old_delta_squared']/v)**.5-.02*a['actual']/old['radius_limit'])<1.e-13
            assert 2500*k*k*r['raw_squared']<=(v*DEN**2)<<32
            assert a['actual']>a['radius'] and a['actual']>old['radius_limit']
    def test_steering(self):
        r=check('sealed.json',PIN)['readouts']
        assert r['gradient']['vs_aligned']==dict(word_diff=0,distance=0.)
        assert r['gradient']['iterations']==128
        assert abs(r['aligned']['target']-r['aligned']['proj_unconstrained'])<1.e-7
        assert 0<r['toolkit']['proj_unconstrained']/r['toolkit']['target']<.3
        assert r['toolkit']['proj_rounded'][0]>r['aligned']['proj_rounded'][0]
if __name__=='__main__':unittest.main()
