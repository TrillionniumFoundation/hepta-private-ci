"""Check sealed aggregate relationships without revealing generated content."""
from driver import Path,sha,json,pack,ARMS
from tasks import CATS
import unittest
D=Path(__file__).resolve().parent
def doc(name):return json.loads((D/(name+'.json')).read_bytes())
def check(report,extra=False):
    prior=doc('first')
    assert report['config']==prior['config']
    assert report['jobs']['tokens']['file']==prior['seal']
    assert report['jobs']['primary']['file']=='bd3419fb3b71a109044c5a8567e932a640b534e2cee55da01496f02d8651660c'
    assert len(report['jobs'])==2+extra
    assert len({r['forward'] for r in report['jobs'].values()})==1
    assert all(r['n']==32 for r in report['jobs'].values())
    assert report['tensors']==prior['weights']
    assert {k:report['next'][k]['results']['0'] for k in ARMS}==prior['next']
    assert len(report['generation'])==4+4*extra
    for k,r in report['generation'].items():
        assert r['n']==40 and r['cpu_s']>0 and r['wall_s']>0
        assert set(r['results'])=={'16','64','128'}
        for limit,s in r['results'].items():
            v=s['all']
            assert all(sum(s[c][a] for c in CATS)==x for a,x in v.items())
            assert 0<=v['correct']<=v['format']<=min(v['exit_think'],v['stop'])<=40
            assert 40<=v['tokens']<=40*int(limit)
    for tag,t in report['comparisons'].items():
        assert sum(t.values())==40 and min(t.values())>=0
        phase,cut,src,_,dst=tag.split('_')
        def correct(key):
            if phase=='next':return prior['next'][key]['all']['correct']
            part=(key+'_'+phase if phase in ['on','off'] else phase+'_'+key)
            return report['generation'][part]['results'][cut]['all']['correct']
        assert (t['gain']+t['both'],t['loss']+t['both'])==(correct(dst),correct(src))

class TestGeneration(unittest.TestCase):
    def test_primary(self):
        r=doc('report')
        self.assertEqual(sha(pack(r)),'71c9db2dbd47171fc501f94ad10a0957025c1c4f3a3446a8d4a1fe62b4bf2b18')
        check(r)
        for k in ('base','both'):
            self.assertEqual(r['generation'][k+'_on']['results']['128']['all'],
               dict(tokens=5120,correct=0,format=0,exit_think=0,stop=0))
            self.assertEqual(r['generation'][k+'_off']['results']['128']['all'],
               dict(tokens=80,correct=21+int(k=='base'),format=40,exit_think=40,stop=40))
        self.assertEqual(r['comparisons']['off_128_base_to_both'],dict(gain=0,loss=1,both=21,neither=18))
    def test_extra(self):
        r=doc('report-extra')
        self.assertEqual(sha(pack(r)),'8ac4c9606ffe2ce6d2d2ceaad1e7a8ef1d479bda4009bf4e05c0f77f8435326f')
        check(r,True)
        for group,d in doc('report').items():
            for k,v in d.items():self.assertEqual(v,r[group][k])
        for k in ('lower','upper'):
            for phase in ('on','off'):
                for t in ('16','64','128'):
                    a=r['generation']
                    self.assertEqual(a[k+'_'+phase]['results'][t]['all'],
                                     a['both_'+phase]['results'][t]['all'])
if __name__=='__main__':unittest.main()
