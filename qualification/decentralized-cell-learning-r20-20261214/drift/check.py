"""Audit the aggregate path, version reversibility, traffic and value with the standard library."""
from pathlib import Path
from collections import Counter
import json,hashlib
import value
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'split').is_dir() else D.parent/'r20'
ORDER=('A','Aa','AaBb','AaBbCc','ABC','AaBbCc','AaCc','Aa','A')
def load(name):
    doc=json.loads((D/name).read_bytes())
    for src,h in doc['pins'].items():
        path=next(p/src for p in (D,R/'views',R/'split') if (p/src).is_file())
        assert hashlib.sha256(path.read_bytes()).hexdigest()==h,src
    return doc

def add(items):
    if type(items[0])!=dict:return sum(items)
    assert all(v.keys()==items[0].keys() for v in items)
    return {k:add([v[k] for v in items])for k in items[0]}

def audit():
    runs=load('results.json')
    price=load('value.json')
    assert price==value.run()
    wire=load('roster.json')
    assert [z['fold']for z in runs['folds']]==[0,6,12,18]
    assert [z['active']for z in runs['totals']]==list(ORDER)
    n=0
    for panel,price_row,packets in zip(runs['folds'],price['by_fold'],wire['folds'],strict=True):
        assert panel['fold']==price_row['fold']==packets['fold']
        prev=''
        count=0
        first={}
        sizes={}
        for i,(ev,packet) in enumerate(zip(panel['events'],packets['visits'],strict=True)):
            active=ev['active']
            n+=1
            assert active==packet['active']==ORDER[i] and ev['iteration']==i
            change=set(prev)^set(active)
            prev=active
            count+=ev['entered']-ev['retired']
            assert count==ev['rows']
            assert ev['sources']==len(set(active.lower()))
            assert (ev['owners'] in (69,70)) if active!=active.upper() else (ev['owners']==24)
            assert ev['common_bytes']==dict(delta_gram=len(change)*(574*575//2+574*27)*8,
                W=ev['sources']*574*27*8,selected_gram=ev['sources']*(574*575//2+574*27)*8)
            assert ev['candidates']==packet['candidates']
            assert packet['packet_bytes']==price_row['support']['all_visits'][i]
            assert packet['false_admissions']>=0
            if ev['sources']==1:assert packet['false_admissions']==packet['largest_overcount']==0
            assert ev['refit']>=ev['gain']-1e-6>=-1e-6
            if active in first:
                j=first[active]
                assert ev['audit_return'] and ev['reproduces']==j and 'search' not in ev
                prior=panel['events'][j]
                for k in ('rows','owners','sources','candidates','gate','locked','gain','refit'):
                    assert ev[k]==prior[k]
                for tag,v in ev['metrics'].items():
                    for key,score in v.items():
                        if key!='changes':assert score==prior['metrics'][tag][key]
            else:
                first[active]=i
                assert not ev['audit_return']
                z=ev['search']
                unit=574*27*ev['sources']*8
                assert z['base']==unit*ev['candidates']
                assert z['quant']==(574*27+8*28)*ev['sources']*ev['candidates']
                assert z['total']==z['quant']+z['exact']*unit
                assert 1<=z['exact']<=ev['candidates']
                assert abs(z['gain']-ev['gain'])<1e-5
            for tag,v in ev['metrics'].items():
                if ev['locked']:assert v['locked']==v['adaptive']
                if not ev['gate_changed']:assert v['changes']['path']==0
                wait=set()
                for name in ('shared','adaptive','confirm','locked'):
                    s=v[name]
                    assert sizes.setdefault(tag,s['n'])==s['n']
                    assert 0<=s['nonempty_hit']<=s['hit']<=s['n']
                    assert s['hit']-s['false_fire']==s['net']
                    wait.add(s['hit']-s['nonempty_hit']+s['false_fire'])
                assert len(wait)==1
                assert all(0<=k<=s['n'] for k in v['changes'].values())
        assert len(first)==6 and sizes['all']>=sizes['clean']>=sizes['past']
    assert n==36
    for i,v in enumerate(runs['totals']):
        batch=[r['events'][i]for r in runs['folds']]
        for a,b in [('metrics','metrics'),('rows','rows'),('common','common_bytes'),
                    ('changed','gate_changed'),('locked','locked')]:
            assert v[a]==add([x[b] for x in batch])
        assert v['role_counts']==Counter(x['gate'] for x in batch)
        if 'upload' in v:
            for k,y in v['upload'].items():assert y==sum(x['search'][k] for x in batch)
    print('PASS 36 fold versions, 12 independent return fits, support bitmaps, scores and upload counts')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    audit()
