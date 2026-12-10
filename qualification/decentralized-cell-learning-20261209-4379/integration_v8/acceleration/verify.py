"""Read-only checks on benchmark metrics. Use a writable copy for fresh timings."""
from pathlib import Path
import json,hashlib
from statistics import median
P=Path(__file__).resolve().parent
def read(k):return json.loads((P/(k+'.json')).read_bytes())
def h(k):return hashlib.sha256((P/k).read_bytes()).hexdigest()
def run():
    r=read('results');c=read('compete');f=read('compete_selection');s=read('schedule')
    assert r['plan']==h('plan.json')and f['plan']==h('compete_plan.json')and s['plan']==h('timing_plan.json')
    assert set(r['measurements'])=={'1','8','32'}
    base=read('../telecom/online')['snapshots']['300']['models']['anchor30']['mini']
    for q,d in r['measurements'].items():
        assert set(d)=={'wood','cold','full','pcg','sgd','nlms'}
        for name,ss in d.items():
            assert len(ss)==3
            for a in ss:
                assert a['nupdates']==(299+int(q))//int(q)and a['total']>0
                assert a['score']==ss[0]['score']
                if name in ('cold','wood','pcg'):
                    assert sum(a['differences'])==0
                    assert abs(a['score']['mini']['balanced']-base['balanced'])<1.e-10
                if name=='wood':assert a['max_parameter_diff']<1.e-9
    assert len(s['cases'])==6
    for label,z in s['cases'].items():
        assert sum(z['sizes'])==300 and len(z['sizes'])==len(z['rows'])
        for key,ss in z['methods'].items():
            assert len(ss)==3
            for a in ss:
                assert a['different']==0 and a['max_abs']<1.e-9 and a['decisions']==10690
                assert a['total']>0 and a['switch']==ss[0]['switch']
                if key!='switch':assert not a['switch']
        print(label,{k:round(median(u['total']for u in v),4)for k,v in z['methods'].items()})
    for k,seq in f['scores'].items():
        assert max(seq,key=lambda x:x['dev']['balanced'])['params']==f['pick'][k]
        assert len(c[k]['timing'])==3 and min(c[k]['timing'])>0
        assert c[k]['test']['mini']['episodes']==96
    assert len(f['scores'])==6 and sum(a['directions']for a in f['gradient'].values())==48
    assert abs(c['full']['test']['mini']['balanced']-base['balanced'])<1.e-11
    print('Verified three batch sizes, six schedules and all selected optimizers.')
if __name__=='__main__':run()
