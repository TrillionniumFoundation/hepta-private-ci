"""Independent, event-time oracle and counterfactual read policies."""
import base64,zlib,sys
from panel import *
def truth(raw):
    live={(blob,source) for blob,source,age in raw if age<=4}
    contents={x for x,_ in live}
    if not contents:return ['abstain','',[]]
    if len(contents)>1:return ['conflict','',[]]
    return ['return',next(iter(contents)),sorted(y for _,y in live)]

def control(raw,kind):
    if kind=='direct':
        votes=defaultdict(set)
        for blob,src,age in raw:
            if age<5:votes[blob].add(src)
        if len(votes)==1:
            b=next(iter(votes))
            return ['return',b,sorted(votes[b])]
        return ['conflict' if votes else 'abstain','',[]]
    if kind in ('first','overwrite'):
        b,s,_=raw[0 if kind=='first' else -1]
        return ['return',b,[s]]
    if kind=='no_time':return truth([(b,s,0) for b,s,t in raw])
    if kind=='rejuvenate':
        count=Counter(s for _,s,_ in raw)
        return truth([(b,s,0 if count[s]>1 else a) for b,s,a in raw])
    raise ValueError(kind)

def assess(stream,guesses):
    buckets=[[] for _ in range(5)]
    totals=Counter()
    for ix,((_,kind,raw),guess) in enumerate(zip(stream,guesses,strict=True)):
        ref=truth(raw)
        status,b,ids=ref
        exact=ref==guess
        value=guess[:2]==ref[:2]
        totals.update(n=1,exact=exact,wrong_return=guess[0]=='return' and not exact,
                      missed=guess[0]!='return' and status=='return',conflict=guess[0]=='conflict')
        def score(j,hit):buckets[j].append((ix,int(hit)))
        if status=='return':
            score(0,value)
            score(4,exact)
            old={s for blob,s,age in raw if age>=5 and blob!=b}
            if old:score(2,value and not set(guess[2]).intersection(old))
        elif status=='conflict':score(1,exact)
        else:score(3,exact)
    return dict(totals=dict(totals),counts=[[sum(y for _,y in a),len(a)] for a in buckets],
        observations=[sha(pack(a)) for a in buckets])

def observe(response):
    x=panel()
    check(len(response['decisions'])==len(response['references'])==len(set(response['references']))==len(x))
    check(response['authority']=='DENY_ALL' and response['window']==sha(wire(x)))
    check(response['chain']==response['references'][-1] and response['calls']==512)
    expected=0
    for (_,k,t),guess in zip(x,response['decisions'],strict=True):
        expected+=sum(v[1] for v in {s:(b,a) for b,s,a in t}.values())*(1+(guess[0]=='return'))
    check(response['hia_steps']==expected)
    result=assess(x,response['decisions'])
    check(all(n>=64 for _,n in result['counts']))
    controls={}
    for kind in ['first','overwrite','no_time','rejuvenate','direct']:
        controls[kind]=assess(x,[control(t,kind) for _,_,t in x])
    report=dict(result,window=response['window'],chain=response['chain'],clock_steps=expected,
         all_observations=sha(pack([x,response['decisions'],response['references']])),
         controls=controls,authority='DENY_ALL',actual_external_actions=0)
    return report

def test(s):
    measured=observe(s)
    check(measured==json.loads((ROOT/'OBSERVATIONS.json').read_bytes()))
    receipt=s['metrics']
    check([(v,n) for _,v,n in receipt['measures']]==[(10**6*h//n,n) for h,n in measured['counts']])
    check((receipt['decision']=='Pass')==all(h==n for h,n in measured['counts']))
    return measured

if __name__=='__main__':
    obj=json.loads(zlib.decompress(base64.b64decode((ROOT/'READS.json.z.base64').read_bytes())))
    print(json.dumps(test(obj)['totals'],sort_keys=True))
