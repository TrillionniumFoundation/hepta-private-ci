"""Read-only aggregate verification, standard library only."""
from pathlib import Path
import json,hashlib
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'arguments').is_dir() else D.parent/'r20'
def read(k):return json.loads((D/k).read_bytes())
def aggregate(rows):
    if not isinstance(rows[0],dict):return sum(rows)
    assert all(r.keys()==rows[0].keys() for r in rows)
    return {k:aggregate([r[k]for r in rows])for k in rows[0]}
def verify():
    for p,h in read('pins.json').items():
        assert hashlib.sha256((R/p).read_bytes()).hexdigest()==h
    sources=read('sources.json');c=sources['channels']
    assert c['calls']==c['results']==c['matched']==c['requested_by_agent']==19699
    assert not c['reused']+c['duplicate']+c['unmatched']
    assert c['error']==742 and c['changed_after_error']==1588
    y=read('fallback.json')
    assert len(y['folds'])==20 and aggregate(y['folds'])==y['totals']
    assert y['totals']['correct']==3531 and y['totals']['proposed']==7561
    for v in y['folds']:
        assert 0<=v['correct_unsupported']<=v['unsupported']<=v['fallback']<=v['proposed']
        assert v['correct_unsupported']<=v['correct_fallback']<=v['correct']
        assert v['unsupported_leaves']<=v['fallback_leaves']
    j=read('gate.json')
    rows=j['folds']
    assert sum(r['test']for r in rows)==15607 and sum(r['eligible']for r in rows)==j['eligible']==3542
    assert len(rows)==20 and j['totals']==aggregate([r['outside']for r in rows])
    for i,g in enumerate(j['groups']):
        assert g==aggregate([r['outside']for r in rows[5*i:5*i+5]])
    for r in rows:
        for stage,level in r['levels'].items():
            assert 0<=level<=21
            for phase in ('inside','outside'):
                u=r[phase][stage]
                assert u['owners']<=u['n']==u['exact']+u['wrong_fields']+u['waiting']+u['other_name']
                assert all(v<=r[phase]['open'][k]for k,v in u.items())
                if stage=='deny' or level==21:assert u['n']==0
                elif phase=='inside' and stage!='open':
                    assert u['owners']>=4 and u['n']>=20 and 20*(u['n']-u['exact'])<=u['n']
    enabled=[r for r in rows if r['levels']['joint']<=20]
    assert len(enabled)==14
    for phase,stage,n,correct in [('outside','open',1315,1218),('inside','joint',704,680),('outside','joint',1231,1145)]:
        score=aggregate([r[phase][stage]for r in enabled])
        assert score['n']==n and score['exact']==correct
    print('PASS dependency pins, fallback traces, channel counts, 20 inner and outer folds, threshold accounting')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    verify()
