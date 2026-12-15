"""Standard-library checks of recorded activation, patch, graph, and replay relationships."""
from pathlib import Path
from itertools import combinations
import hashlib,json
ROOT=Path(__file__).resolve().parent

def load(name):
    return json.loads((ROOT/(name+'.json')).read_text())

def check_patch(z):
    keys={(i,j) for i,j,_,_ in z['words']}
    assert len(keys)==len(z['words'])==z['count']
    assert sorted({i for i,j in keys})==z['rows']
    for i,j,a,b in z['words']:
        assert 0<=i<7 and 0<=j<129 and min(a,b)>=0 and max(a,b)<2**32 and a!=b

def graph(cert):
    edges=set()
    for q in cert['edges']:
        t,r=q['true'],q['higher']
        assert 0<=t<7 and 0<=r<7 and 0<=q['row']<20910 and 0<=q['position']<48
        assert q['higher_score']>q['true_score'] or (q['higher_score']==q['true_score'] and r<t)
        edges.add(tuple(sorted((t,r))))
    for size in range(8):
        valid=[list(c) for c in combinations(range(7),size) if all(a in c or b in c for a,b in edges)]
        if valid:
            assert size==cert['n'] and valid==cert['masks']
            return
    raise RuntimeError('cover missing')

def run():
    path=ROOT/'SHA256SUMS'
    if path.exists():
        for l in path.read_text().splitlines():
            h,f=l.split('  ',1)
            assert Path(f).name==f and hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==h
    state=load('states')
    evidence=load('separation')
    second=load('repeat')
    assert set(second)=={'check','select','protected'}
    for key,row in second.items():
        assert row=={k:v for k,v in evidence[key].items() if k!='cpu_seconds'}
    scores=load('replay')['rows']
    audit=load('account')
    cert=load('certificate')
    assert state['shape']==[20910,48,128] and state['count']==20910
    assert state['reference_logits_sha']==scores['teacher']['pred_sha']
    for name,row in evidence.items():
        graph(row['lower'])
        graph(row['original_output_lower'])
        chosen=next(z for z in row['trials'] if 'patch' in z)
        patch=chosen['patch']
        check_patch(patch)
        assert patch['parent']==state['model'] and patch['model']==audit[name]['model']
        assert chosen['actual']['bad_slots']==0 and chosen['actual']['min_margin']>0.
        c=cert[name]
        assert c['positions']==row['n']*48 and c['inequalities']==c['positions']*6
        assert c['min_checked_margin']>2*c['score_error_limit']
        s=scores[name]
        assert s['whole']['correct']==audit[name]['all_correct']
        assert s['old_changed_supervised']==audit[name]['old_changed']
        assert s['new_fixed']['correct']==audit[name]['new_test_correct']
        assert s['output_rows']==patch['rows'] and len(s['output_rows'])>=row['lower']['n']
    r=scores['protected']
    assert r['whole']['correct']==20900 and r['old_changed_supervised']==0 and r['new']['wrong']==0
    assert r['output_rows']==[0,3]==r['all_output_rows'] and r['exact_relative_original_rows']
    assert scores['free']['whole']['correct']==20910 and scores['free']['old_changed_supervised']==19
    assert audit['refined']['all_correct']==20910
    assert audit['refined']['output_rows_vs_parent']==[0,1,3,6]
    for k in ['refined','wide']:
        candidate=load(k)
        if candidate['status']=='feasible':
            check_patch(candidate['patch'])
            assert candidate['patch']['model']==audit[k]['model']
    assert audit['wide']['pred_sha']==audit['protected']['pred_sha']
    assert audit['refined']['pred_sha']==audit['free']['pred_sha']
    assert audit['wide']['min_target_margin']>.05 and audit['refined']['min_target_margin']>.05
    for q in load('gauge').values():
        assert q['bad_slots']==0 and q['min_margin']>0
    curve=load('interpolation')
    assert curve['common_min']>curve['error_limit']
    for q in curve['verified']:
        assert q['cost']<=q['budget']
        assert q['hits']<=q['upper']==20900+sum(sum(curve['costs'][:k])<=q['budget'] for k in range(1,11))
    print('verified receipts, row lower bounds, endpoint ceilings and cached-vs-replayed scores')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    run()
