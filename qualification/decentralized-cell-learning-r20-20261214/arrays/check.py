"""Standard-library checks of all reported counters and source pins."""
from pathlib import Path
import json,hashlib
D=Path(__file__).resolve().parent
A=D.parent/'arguments'
if not A.is_dir():A=D.parent/'cand_arguments20'

def combine(xs):
    if not isinstance(xs[0],dict):return sum(xs)
    keys=set(xs[0])
    assert all(set(v)==keys for v in xs)
    return {k:combine([x[k]for x in xs])for k in keys}
def verify():
    j=json.loads((D/'results.json').read_bytes())
    for name,digest in j['pins'].items():
        p=(A if name in ('experiment.py','guard.py','folds.py','spans.py','results.json')else D)/name
        assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
    assert j['guard']==dict(episodes=2624,checks=18231)
    assert len(j['folds'])==20 and len(j['source'])==4
    assert combine(j['folds'])==j['totals']
    for i,s in enumerate(j['source']):assert s==combine(j['folds'][5*i:5*i+5])
    for row in j['folds']+[j['totals']]:
        x=row['all'];route=row['route']
        assert x==combine([row['one'],row['paired']])==combine([row['single'],row['multiple']])
        assert route['wait']<=route['wrong']<=route['proposed']<=route['named']
        assert x['proposed']+route['wrong']==route['proposed']
        for k,r in row.items():
            if k=='route':continue
            assert 0<=r['exact']<=r['pairs']<=r['bags']<=r['members']<=r['length']<=r['proposed']<=r['matched']<=r['count']
            assert max(r['exact'],r['fixed'],r['preserve'],r['mute'])<=r['cover']<=r['matched']
            assert r['flat']<=r['matched'] and r['old']<=r['matched']
            assert r['new_len_hits']<=min(r['new_length'],r['exact'])
            assert r['unseen_hits']<=min(r['unseen'],r['exact'])
    x=j['totals']['all'];diff=j['paired']
    assert j['updated']-3531==diff['gain']-diff['loss']==x['exact']-x['old']
    assert diff['better']+diff['worse']+diff['ties']==87
    z=json.loads((D/'sets.json').read_bytes())
    for n,h in z['pins'].items():assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h
    assert len(z['folds'])==20 and len(z['source'])==4
    assert combine(z['folds'])==z['totals']
    for i,g in enumerate(z['source']):assert combine(z['folds'][5*i:5*i+5])==g
    for group,orig in zip(z['folds']+[z['totals']],j['folds']+[j['totals']],strict=True):
        for section in ('all','multiple','paired'):
            for mode,v in group[section].items():
                assert 0<=v['exact']<=v['pairs']<=v['bags']<=v['members']<=v['length']<=v['proposed']
                assert v['exact']<=orig[section]['cover']
                if mode=='base':assert all(v[k]==orig[section][k]for k in v if k!='new_length')
                if section=='all':
                    route=group['route'][mode]
                    assert route['waiting']<=route['wrong'] and route['wrong']+v['proposed']==route['proposed']
    for k,v in z['comparisons'].items():
        assert v['gain']-v['loss']==z['totals']['all'][k]['exact']-x['exact']
        assert v['better']+v['worse']+v['ties']==87
    print('PASS source pins, folds, route accounting, role, cardinality, order, pairing, prefix and matched totals')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    verify()
