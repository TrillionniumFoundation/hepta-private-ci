"""Audit fixed paired GPU reports against the expanded profiles without needing CUDA."""
import json
from pathlib import Path
import math
P=Path(__file__).resolve().parent
S=P.parent/'causal_stem_20261229'


def load(p):
    return json.loads(p.read_bytes())


def check(x):
    if not x:raise ValueError('invalid data')


def verify(path,size,kind):
    a=load(path)
    m=load(S/'results'/size/'manifest.json')
    r=load(S/'results'/size/'transfer.json')['all']['scores']
    check((a['weights'],a['sha256'],a['tensors'])==(m['weights'],m['sha256'],len(m['tensors'])))
    layers=(len(m['tensors'])-2)//8
    d=m['tensors'][0][1][0]
    check(a['size']==size and a['calls']==3*(layers*4+2)+1 and a['actions_executed']==0)
    if kind=='PAIR':
        check(a['cpu_calls']==a['calls'] and a['cpu_tests']==7)
    orig,fresh,work=a['results']
    check([q['sample'] for q in a['results']]==['old','new','workflow'])
    for q in a['results']:
        workflow=q is work
        check(q['scores']['n']==(448 if workflow else 512)*28)
        check(q['state']['n']==layers*2*d*(64 if workflow else 32))
        for field in ['scores','state']+(['edited'] if workflow else []):
            z=q[field]
            check(0<=z['different']<=z['n'] and math.isfinite(z['max']) and z['max']>=0)
        if not workflow:
            check(q['flips']==0 and q['cpu']['action_match']==q['device']['action_match'])
    panel=work['panel']
    check(panel['groups']==22 and panel['n']==256 and work['edited']['n']==448*28)
    for key,reference in [('parent','parent'),('edited','assigned')]:
        v=panel[key]
        check(v['flips']==0)
        for side in ['cpu','device']:
            check(abs(v[side]['brier']-r[reference]['brier'])<1e-5)
            check(all(v[side][k]==r[reference][k] for k in ('missed','false_alarm')))
    high=max(z['scores']['max'] for z in a['results'])
    high=max(high,work['edited']['max'])
    check(high<=.0002 and a['passed'] is True)
    return dict(size=size,calls=a['calls'],parameters=m['weights'],max_score=high,
        max_state=max(q['state']['max'] for q in a['results']),
        different_states=sum(q['state']['different'] for q in a['results']),
        state_count=sum(q['state']['n'] for q in a['results']),
        new_correct=round(fresh['device']['action_match']*512),
        scores=sum(q['scores']['n'] for q in a['results'])+work['edited']['n'],
        parent=panel['parent']['device'],edited=panel['edited']['device'])


def summary():
    rows=[verify(P/f'PAIR-{s}.json',s,'PAIR') for s in ['0.1B','0.5B','1B']]
    ref=verify(P/'GPU-0.1B.json','0.1B','GPU')
    return dict(paired=rows,total_bytes=sum(x['parameters'] for x in rows)*4,
                gpu_calls=sum(x['calls'] for x in rows),scores=sum(x['scores'] for x in rows),
                extra_numpy=ref,ran_new_gpu_calls=False)


if __name__=='__main__':print(json.dumps(summary(),indent=2))
