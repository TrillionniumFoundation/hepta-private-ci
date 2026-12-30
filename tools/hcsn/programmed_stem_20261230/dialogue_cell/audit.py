"""Independent standard-library checker of the counters. No downloads."""
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PINS={
'LOCK':'deec91d82d6a23f7f7671d5223e7dabfbfd8b2b73be6f72c5a39a99a31f8f9ab',
'TEST':'0e8e6017548bbb4f27a430c1bf4f48ca83af04629cfc070149daabb63c17e007',
'DECISIONS':'1a594a028db57ed19626de777e72a8d779cf6b430643c386fe3fd1fd83326192',
'RESULTS':'be7bb4e3af79c29fbaa8b76d5ca2059c751389d5b9077cbaded66e796eca7df7'
}


def require(cond):
    if not cond:
        raise ValueError('inconsistent dialogue receipt')


def read(name):
    raw=(ROOT/(name+'.json')).read_bytes()
    require(sha256(raw).hexdigest()==PINS[name])
    d=json.loads(raw)
    require(d['authority']=='DENY_ALL')
    if name!='LOCK':
        require(d['executed'] is False)
    return d


def check_row(panel,d):
    n=panel['n']
    require(n==d['n'])
    if not n:
        return
    require(0<d['checked']<=n)
    x=panel['counts']
    a=x.get('supported',0)
    b=x.get('outside',0)
    require(a+b==n and sum(r['n'] for r in panel['groups'].values())==n)
    require(sum(sum(t.values()) for t in panel['phases'].values())==n)
    prev=panel['by']['single']
    cand=panel['by']['full']
    for name,v in panel['by'].items():
        oracle=name.startswith('oracle')
        require(v['correct']+v['missed']+v['wrong']==a)
        require(v['correct']==prev['correct']+v['gain']-v['loss'])
        require(0<=v['time_exact']<=x['time'])
        require(0<=v['exact_explicit']<=x['explicit'])
        require(0<=v['exact_empty']<=a-x['explicit'])
        require(v['exact_empty']+v['exact_explicit']<=v['correct'])
        require(sum(m for k,m in v.items() if k.startswith('phase_'))==(a if oracle else n))
        if oracle:
            require(v['correct']==a)
        else:
            require(0<=v['false']==prev['false']+v['new_false']-v['fixed_false']<=b)
    for arm in ('single','full'):
        v=panel['by'][arm]
        require(sum(z.get(arm+'_correct',0) for z in panel['groups'].values())==v['correct'])
        require(sum(z.get(arm+'_false',0) for z in panel['groups'].values())==v['false'])
    for phase,v in panel['phases'].items():
        require(sum(v.values())==cand['phase_'+phase])
    for k in ('correct','missed','wrong','false'):
        require(cand[k]==panel['by']['full_old_spans'][k])
    delta=panel['changes']
    require(cand['exact_explicit']==prev['exact_explicit']+delta.get('joint_gain',0)-delta.get('joint_loss',0))
    old=panel['by']['full_old_spans']
    require(cand['exact_explicit']+cand['exact_empty']==old['exact_explicit']+old['exact_empty']+
            delta.get('span_gain',0)-delta.get('span_loss',0))
    union={kind for table in panel['slots'].values() for kind in table}
    for kind in union:
        gold=set()
        for table in panel['slots'].values():
            stats=table.get(kind,{})
            gold.add(stats.get('gold',0))
            require(0<=stats.get('exact',0)<=min(stats.get('gold',0),stats.get('predicted',0)))
        require(len(gold)==1)


def run():
    lock=read('LOCK')
    for fn,h in lock['sha256'].items():
        if fn.startswith('dialogue_cell/'):
            require(sha256((ROOT.parent/fn).read_bytes()).hexdigest()==h)
    manual=read('TEST')
    require(manual['invalid']==4 and manual['phases'][-1]=='cancel')
    d=read('DECISIONS')
    r=read('RESULTS')
    require(d['lock']==r['lock']==PINS['LOCK'] and r['decisions']==PINS['DECISIONS'])
    decisions=d['panels']
    require(set(decisions)==set(r['panels']))
    require(decisions['response_train']['checked']==451)
    for name,row in sorted(r['panels'].items()):
        check_row(row,decisions[name])
        if row['n']:
            q=row['by']['full']
            print(name,row['n'],q['correct'],q['false'],q['exact_explicit'])


if __name__=='__main__':
    run()
