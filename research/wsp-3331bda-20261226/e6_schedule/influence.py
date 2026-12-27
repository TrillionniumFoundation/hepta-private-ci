"""Find every essential reply coordinate from pairs of incompatible terminal paths."""
from task import (np,F,CTX,Trace,FAIL,NONE,Counter,HERE,digest,json,tag,serial,
                  singleton,baseline,retime,worlds,next_state)
from tape import candidate,enumerate_tapes,SEED,N,SCALE
from itertools import combinations

assert digest(HERE/'tape_frozen.json')=='0ff3a781343b75db9cef76f598305ae177fbf7d2f08685a1aeb4502ddd436f9c'


def influence(p,old):
    rows=[]
    causes={}
    for r in old:
        event={i:e for i,(a,e) in enumerate(r.path,1) if e!=NONE}
        if not p['failure_probability'] and FAIL in event.values():
            continue
        assert r.q in (0,1) and r.fee<2
        rows.append((event,int(r.q)))
    for (a,x),(b,y) in combinations(rows,2):
        if x==y:
            continue
        conflict=[k for k in a.keys()&b.keys() if a[k]!=b[k]]
        assert conflict
        if len(conflict)==1:
            k=conflict[0]
            # A concrete pair of complete tapes, different at exactly one tick.
            u={**dict.fromkeys(range(1,7),0),**b,**a}
            v={**u,k:b[k]}
            assert all(u[j]==value for j,value in a.items())
            assert all(v[j]==value for j,value in b.items())
            causes.setdefault(k,dict(first=list(u.values()),second=list(v.values()),
                                     first_label=x,second_label=y))
    assert bool(causes)==(len({q for d,q in rows})>1)
    return causes,rows


def single(p,rows,k):
    labels={}
    for d,q in rows:
        assert k in d and labels.setdefault(d[k],q)==q
    assert set(labels)==({FAIL,0,1} if p['failure_probability'] else {0,1})
    possible=[]
    for request,d in enumerate(p['read_delay']):
        if request+d!=k:
            continue
        responses=[]
        for outcome in (FAIL,0,1):
            s=CTX.initial(p)
            path=[]
            for j in range(k):
                a=2 if request==j else 1
                e=outcome if j+1==k else NONE
                s=next_state(p,s,a,e)
                path.append((a,e))
            responses.append(Trace(tuple(path),F(labels.get(outcome,0)),F(s['charges'])))
        assert len(set(r.fee for r in responses))==1
        possible.append((responses[0].fee,request,tuple(responses)))
    return min(possible)[2]


def derive(p,old,censored=None):
    causes,rows=influence(p,old)
    if not causes:
        assert len(old)==1 and not old[0].path
        return old,F(0),causes
    if len(causes)>1:
        return old,F(0),causes
    k=next(iter(causes))
    replacement=single(p,rows,k)
    value,ntapes=enumerate_tapes(p,old,replacement)
    if value>=F(1,1<<32):
        return replacement,value,causes
    if value>0 and censored is not None:
        # Equal read prices can differ in the last bit of the cumulative bill.
        censored.append(value)
    return old,F(0),causes


def verify():
    previous=json.loads((HERE/'tape.json').read_bytes())
    assert all(digest(HERE/k)==h for k,h in previous['pins'].items())
    base=worlds.sample(SEED,N,'tape-public')
    report={}
    for key in ('natural','no_failure'):
        totals=Counter()
        example=None
        decisions=[]
        dates=Counter()
        censored=[]
        for i,parent in enumerate(base):
            p=parent if key=='natural' else dict(parent,failure_probability=0.)
            strong=retime(p,baseline(p)[2])
            output,gain,causes=derive(p,strong,censored)
            # Earlier fully enumerated decoder, with the auxiliary gradient routines unused.
            expected,amount,_=candidate(p,strong)
            assert output==expected and gain==amount
            totals['essential_'+str(len(causes))]+=1
            if gain:
                totals['improved']+=1
                totals['lower']+=int(gain*SCALE//1)
                dates[next(iter(causes))]+=1
            if len(causes)>=2 and example is None:
                example=dict(index=i,witness=causes)
            decisions.append(serial(singleton(output)))
        ref=previous['panels'][key]['counts']
        assert ref['changed']==totals['improved'] and ref['lower']==totals['lower']
        assert sum(n for k,n in totals.items() if k.startswith('essential_'))==N
        report[key]=dict(counts=dict(totals),dates=dict(dates),impossible=example,plans=tag(decisions),
                         censored=dict(Counter(map(str,censored))))
    return dict(source={k:digest(HERE/k) for k in ('tape.json','influence.py')},panels=report)


if __name__=='__main__':
    print(json.dumps(verify(),indent=2,sort_keys=True,allow_nan=False))
