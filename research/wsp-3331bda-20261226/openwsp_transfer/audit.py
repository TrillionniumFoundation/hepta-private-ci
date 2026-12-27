"""Recompute pinned transfer scores from published receipts. Standard library only."""
from pathlib import Path
import json,hashlib,statistics,sys
D=Path(__file__).resolve().parent
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p,v):
    assert digest(p)==v,p
    return json.loads(p.read_bytes())
def verify(folder,plan,result):
    assert __debug__
    src=D/folder
    f=read(src/'fit-v1/seal.json',plan)
    q=read(src/'score-v1/report.json',result)
    assert f['model']==q['model'] and q['binds']['fit']==plan and not q['active']
    assert set(f['tasks'])==set(q['tasks']) and f['model']['projection']==q['restored']
    g=read(src/'generation.json',f['inputs']['generation.json'])
    assert g['key']==folder
    for k,h in g['code'].items():assert digest(D/k)==h
    for k,h in g['sources'].items():assert digest(D.parent/'openwsp_q25'/k)==h
    for k in ['smoke.json','alignment.json']:assert digest(src/k)==f['inputs'][k]
    info=json.loads((src/'scoring.json').read_bytes())
    assert info['plan']==plan and q['binds']['score']==info['score.z']
    assert digest(D/'score.py')==info['driver'] and info['evaluate.py']==q['binds']['code']['evaluate.py']
    check=read(src/'public-check.json',info['public-check.json'])
    totals={};same=0
    for k,h in q['tasks'].items():
        a=read(src/'fit-v1'/(k+'.json'),f['tasks'][k])
        b=read(src/'score-v1'/(k+'.json'),h)
        assert a['code']==f['inputs'] and a['name']==b['task']==k
        assert a['meta']==q['model'] and a['rollback']==b['restored']==q['restored']
        assert b['binds']==q['binds'] and b['input']==check[k]['inputs'] and b['sizes']==check[k]['sizes']
        assert b['original']['equal'] and b['methods']['full']['parity']['equal']
        assert len(a['arms'])==7 and set(a['arms'])==set(b['methods'])
        for m,arm in a['arms'].items():
            assert arm['check']['equal'] and [x['gain'] for x in arm['grid']]==[1,1.5,2,3]
            best=max(arm['grid'],key=lambda v:v['value'])
            assert best['gain']==arm['selected'] and best['sha']==arm['sha']==b['methods'][m]['sha']
        for m,y in dict(before=b['before'],decoder=b['decoder'],**b['methods']).items():
            assert sum(y['by_group'])==y['right'] and sum(y['odd_even'])==y['false']
            assert y['n']==sum(b['sizes'][:-1]) and y['neg']==60
            assert y['hit']==y['right']/y['n'] and y['fp']==y['false']/60
            assert y['delta']==y['nll']-q['baseline'][0]
            assert abs(y['quality']-100*y['hit']*(1-y['fp'])*max(0,min(1,1-y['delta']/.25)))<1e-10
            totals.setdefault(m,[]).append(y)
        if a['arms']['full']['sha']==a['arms']['bp4096']['sha']:
            same+=1
            for n,v in b['methods']['full'].items():
                if n not in ('parity','ms'):assert v==b['methods']['bp4096'][n]
    return dict(tasks=len(f['tasks']),same=same,methods={m:dict(right=sum(x['right'] for x in y),
        wrong=sum(x['false'] for x in y),quality=statistics.mean(x['quality'] for x in y),
        delta=statistics.mean(x['delta'] for x in y)) for m,y in totals.items()})
if __name__=='__main__':print(json.dumps(verify(*sys.argv[1:]),sort_keys=True))
