"""Read-only verification of aggregate evidence, standard library only."""
from pathlib import Path
import hashlib,json
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'sequence').exists() else D.parent/'r20'

def combine(xs):
    if not isinstance(xs[0],dict):return sum(xs)
    keys=set().union(*(x.keys() for x in xs))
    return {k:combine([x.get(k,0) for x in xs])for k in keys}

def audit():
    j=json.loads((D/'results.json').read_bytes())
    for name,h in j['pins'].items():
        p=next(folder/name for folder in (D,R/'sequence',R/'views') if (folder/name).exists())
        assert hashlib.sha256(p.read_bytes()).hexdigest()==h
    assert len(j['folds'])==20 and len(j['teacher_groups'])==4
    assert combine(j['folds'])==j['totals']
    for i,row in enumerate(j['teacher_groups']):
        assert combine(j['folds'][i*5:i*5+5])==row
    total=j['totals'];v=total['bands']['all']
    assert total['wait']==dict(n=7000,false=960,correct=6040)
    assert v['n']==8607 and v['matched_name']==5258
    assert sum(total['bands'][k]['n'] for k in ('single','multi','no_fields'))==v['n']
    assert total['bands']['unseen']['modal']==0
    for a in j['folds']+[total]:
        for m in a['bands'].values():
            if not m:continue
            assert 0<=m['ceiling']<=m['matched_name']<=m['n']
            for k in ('modal','slots','now','users','full','cut'):assert m[k]<=m['ceiling']
            assert m['users']==m['cut']
            if 'now_cover' in m:
                assert m['now_cover']<=m['users_cover']<=m['full_cover']<=m['n']
                assert m['now_cover_matched']<=m['users_cover_matched']<=m['full_cover_matched']<=m['matched_name']
        l=a['leaves']
        assert l['new_cover']<=min(l['new'],l['cover'])<=l['n']
    for k,e in j['contrast'].items():
        assert e['gain']-e['loss']==v['full']-v[k]
        assert e['better']+e['worse']+e['ties']==87
    assert json.loads((D/'guard.json').read_bytes())==dict(episodes=2624,user_events=18231,scored=15607,tool_results=19699)
    direct=json.loads((D/'literal.json').read_bytes())
    for name,h in direct['pins'].items():assert hashlib.sha256((D/name).read_bytes()).hexdigest()==h
    assert len(direct['folds'])==20 and combine(direct['folds'])==direct['totals']
    for stage,counts in direct['totals'].items():
        assert counts['coverage']<=v[stage+'_cover']
        assert counts['matched_coverage']<=v[stage+'_cover_matched']
        previous=7561
        for key in ('open','two_thirds','nine_tenths'):
            row=counts[key]
            assert row['emitted']+row['missing']==7561
            assert row['correct']+row['wrong_args']+row['wrong_name']==row['emitted']<=previous
            assert row['correct']<=counts['matched_coverage']
            previous=row['emitted']
    print('PASS training code pins, 20 folds, four sources, full typed first-call joint metrics and paired account totals')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    audit()
