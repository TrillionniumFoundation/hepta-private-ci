"""Read-only panel audit. Full data replay is separate."""
from pathlib import Path
import json,hashlib
from statistics import mean,median
P=Path(__file__).resolve().parent
def rd(k):return json.loads((P/(k+'.json')).read_bytes())
def sha(k):return hashlib.sha256((P/(k+'.json')).read_bytes()).hexdigest()
def check():
    p,s,g,v=map(rd,['selection','measured','generalization','spectrum'])
    assert p['plan']==sha('plan') and g['plan']==sha('generalization_plan') and len(g['data'])==15
    dev={}
    for k,d in p['stats'].items():
        assert len(d['candidates'])==20
        r=max(d['candidates'],key=lambda e:e['metric']['balanced'])
        dev[k]=r['metric']['balanced']
        assert p['choices'][k]=={n:r[n]for n in ('extra','lam')}
        assert s[k]['d']==192+r['extra']
    assert max(dev,key=dev.get)==p['best']=='gain' and p['choices']['gain']=={'extra':192,'lam':10.}
    for k,z in s.items():
        assert len(z['times'])==5 and min(z['times'])>0 and z['test']['mini']['episodes']==96
        if k in ('linear','residual'):
            assert rd('../acceleration/compete')[k]['test']==z['test']
        else:
            assert z['inverse_bytes']==8*z['d']**2 and [w['i'] for w in z['track']]==[1,4,16,64,128,256,300]
            assert all(w['mismatches']==0 and w['max_abs']<1e-9 for w in z['track'])
        print(k,round(median(z['times']),4),round(z['test']['mini']['balanced'],6))
    assert s['full']['test']==s['original']['test']
    rows=g['data']
    panels={r['task']+'-'+r['target']for r in rows}
    assert len(panels)==15 and set(v)==panels|{'telecom-m'}
    for r in rows:
        assert r['target'] not in r['prior'] and (r['task']!='telecom' or r['target'][0]not in r['prior'])
        assert len({m['new']['actions']for m in r['models'].values()})==1
    def rate(r,k):return r['models'][k]['new']['balanced']
    wins={k:sum(rate(r,'gain')>rate(r,k) for r in rows)for k in rows[0]['models']}
    print({k:round(mean(rate(r,k) for r in rows),6)for k in wins},wins)
    assert [wins[k] for k in ('base','full','random','linear','residual')]==[14,4,8,7,7]
    for z in v.values():
        assert len(z)==4
        for a in z.values():
            assert a['single_max']<1e-7 and a['full_gap']<1e-7 and a['low']>0
            assert a['proxy']/a['high']-1e-9<=a['old_gain']<=a['proxy']/a['low']+1e-9
            assert abs(a['old_gain']/a['proxy']-a['ratio'])<1e-10
        assert .32<z['gain']['ratio']<.65
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    check()
