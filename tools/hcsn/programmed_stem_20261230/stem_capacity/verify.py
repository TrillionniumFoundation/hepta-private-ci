"""Fast replay by default. --all recomputes every experimental counterfactual."""
from bank import *
from bound import certificate,geometry
import axis,editor,invalidation
def verify(full=False):
    for name,h in json.loads((HERE/'MANIFEST.json').read_bytes()).items():
        assert sha((HERE/name).read_bytes())==h
    assert axis.proof()==json.loads((HERE/'AXIS.json').read_bytes())
    r=json.loads((HERE/'RESULTS.json').read_bytes())
    assert r['geometry']==geometry()
    for d,L,_ in CFG['tiers']:
        obj=r['native'][str(d)]
        n=obj['n']
        fs=factors(d,L,n)
        for mode,items in obj['branches'].items():
            A,V=compiler(d,L,n,mode)
            b=certificate(fs,A,V,mode)
            assert b['uniform_score_error']<(.07 if mode=='local' else .01)
            for irregular in (False,True):
                T=signs(n,irregular)
                W=assign(A,T,V)
                y=physical_score(fs,W)
                assert np.max(abs(y-T))<=b['uniform_score_error']
            assert items['all_flips']['missed']==items['all_flips']['collateral']==0
        _,_,W=editor.load_bank(d)
        assert np.all(physical_score(fs,W)*signs(n)>0)
        print(d,n,'core checks passed')
    for k,t in invalidation.run()['tiers'].items():
        assert t['initial_correct']==t['queries']==2304
        assert t['flips']==126 and t['restored']
    if full:
        from experiment import run
        new=run()
        for k,item in new['native'].items():
            for mode,j in item['branches'].items():
                f=j['all_flips']
                assert f['missed']==f['collateral']==0
                assert f['decisions']==item['effective']**2
                assert j['regular']['correct']==j['irregular']['correct']==item['effective']
                if mode=='local':
                    assert f['max_changed']==f['min_changed']==item['n']
                    assert j['walk']['wrong']==0 and j['walk']['reverted']
            assert editor.test(int(k))['restored']
        print('all counterfactuals replayed')
if __name__=='__main__':verify('--all' in sys.argv)
