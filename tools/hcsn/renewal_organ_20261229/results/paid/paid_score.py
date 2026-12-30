"""Charge complete feedback trials first; then compare observed matched runs.
All assessment and withheld outcomes live in this module, never in the optimizer."""
from pathlib import Path
import json,sys
from collections import Counter
from itertools import accumulate
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import paid_cases as env
import paid_gate as g
from av_posterior_gate import PosteriorSelector
need=g.need
ARMS=('prior','restart','transfer','majority','dominance','raw','hard','safe')


def check_plan():
    for name,d in [('paid_cases.py','04902d5cd6289b98d51632dc14a4fe84072e9fee1c02887f3866f879025c32eb'),
                   ('PAID_PLAN_ZH.md','eef7565bdefcd67704341cc98c7fb9ea15fe413fd6c6b14d56375aab05ae8ee8'),
                   ('paid_cases.json','ffcfa651a4115a54dfdf3805953844ec224fd735576926312e9481b848befcc7')]:
        need(sha256((ROOT/name).read_bytes()).hexdigest()==d,name)
    need(json.loads((ROOT/'paid_cases.json').read_bytes())==env.pins(),'fresh sequence')


def observe(d,target,q,flip):
    bit=(target[q[0]]==q[1]) if d=='icons' else (target>=q)
    return int(bit)^int(flip)


def path(d,initial,steps,controller,coin,assembly=False):
    engine=g.g.h.CarryAssembly() if assembly else g.g.IntegerCheck()
    state=g.Paid(d,initial,controller,coin,engine)
    trace=[]
    for quotes,deadline,target,errors,meters in steps:
        action=state.begin(quotes,deadline)
        if action is None:break
        m=0
        observed=[]
        while (question:=state.next_query()) is not None:
            bit=observe(d,target,question,errors[action]==m+1)
            price,delay=meters[action][m]
            need(state.observe(bit,price,delay),'contract failure')
            observed.append([question,bit,price,delay])
            m+=1
        row=state.finish()
        need(state.parent==target and row['queries']==m and row['time']<=deadline,'coverage')
        row['evidence']=env.digest(observed)
        if state.features:row['weights']=env.digest(state.features.rows)
        trace.append(row)
    count=sum(int(r['extra']!=0)*(r['queries']+2) for r in trace)
    need(engine.calls==count,'active HIA count')
    return trace,count


def old(initial,steps):
    engine=g.g.IntegerCheck()
    sel=PosteriorSelector(initial,'bandit',engine=engine)
    out=[]
    for quotes,deadline,target,errors,meters in steps:
        a=sel.begin()
        b=sel.plan['prior']
        forced=int(quotes[a][3]*g.MAX['icons'][a]+4>deadline)
        if forced:
            a=b
            sel.plan['action']=b
            sel._running=g.g.launch(sel.parent,a)
        fee=0
        elapsed=4
        m=0
        while (q:=sel.next_query()) is not None:
            bit=observe('icons',target,q,errors[a]==m+1)
            p,e=meters[a][m]
            fee+=p
            elapsed+=e
            m+=1
            sel.observe(bit)
        r=sel.finish()
        need(r['child']==target and not r['replayed_runs'] and elapsed<=deadline,'period meter')
        out.append(dict(arm=a,baseline=b,queries=m,local=int(r['local']),fee=fee,time=elapsed,extra=4,
           offer=0,changed=int(a!=b),writes=r['writes'],risk_skip=0,time_skip=forced,frozen=0,lower=0))
    return out,engine.calls


def charge(row):return row['fee']+row['time']


def results(trace,count,original,who):
    need(len(trace)==len(original)==env.N,'all rows')
    savings=[charge(a)-charge(b) for a,b in zip(original,trace)]
    prefix=list(accumulate(savings))
    cert=[v['lower'] for v in trace]
    for ref,item in zip(original,trace):
        need(ref['arm']==item['baseline'] and ref['local']==item['local'],'joint evolution')
        if item['arm']==ref['arm']:
            need(charge(item)==charge(ref)+item['extra'],'identical path')
    bad=any(a<x for a,x in zip(prefix,cert))
    if who=='hard':need(not bad and min(prefix)>=-g.BUDGET,'deterministic risk limit')
    if who=='dominance':need(min(prefix)>=0,'strict dominance')
    if who in ('hard','safe'):need(min(cert)>=-g.BUDGET,'accounting')
    row=Counter()
    for k in ('queries','fee','time','extra','offer','changed','writes','risk_skip','time_skip','frozen'):
        row[k]=sum(v[k] for v in trace)
    row.update(dict(covered=len(trace),cost=sum(map(charge,trace)),saved=sum(savings),
                    win=int(sum(savings)>0),draw=int(sum(savings)==0),
                    over_budget=int(min(prefix)<-g.BUDGET),hia_calls=count,
                    cert_failure=int(who in ('hard','safe') and bad),
                    last_floor=cert[-1] if who in ('hard','safe') else 0))
    return dict(row),min(prefix)


def panel(domain,family):
    names=ARMS+(('posterior',) if domain=='icons' else ())
    receipts={k:Counter() for k in names}
    worst={k:0 for k in names}
    all_costs=[]
    tests=0
    digest=[]
    first={}
    for k in range(env.K):
        initial,steps=env.schedules(domain,family,k)
        def coin():return env.stream(domain,family,k,'selector')
        run={name:(old(initial,steps) if name=='posterior' else
                   path(domain,initial,steps,name,coin())) for name in names}
        if k==0:
            for name in ('raw','hard','safe'):
                probe,n=path(domain,initial,steps[:8],name,coin(),True)
                need(probe==run[name][0][:8],'HIA interpreter parity')
                tests+=n
                first[name]=[dict(t=i+1,**row) for i,row in enumerate(run[name][0]) if i in (0,1,7,31,63,127,191)]
        digest.append(env.digest(run))
        scores=[]
        for name,(log,calls) in run.items():
            row,m=results(log,calls,run['prior'][0],name)
            worst[name]=min(worst[name],m)
            receipts[name].update(row)
            scores.append([row['cost'],row['queries'],m,row['last_floor']])
        all_costs.append(scores)
    return dict(names=names,overall=receipts,worst_prefix=worst,
      seed_columns=['cost','queries','min_saving','terminal_lower'],per_seed=all_costs,
      hia_interpreter_calls=tests,first_samples=first,digest=env.digest(digest))


def main():
    check_plan()
    trials={}
    for d in env.DOMAINS:
        for f in env.FAMILIES:
            trials[d+'_'+f]=panel(d,f)
            print(d,f,'complete',file=sys.stderr,flush=True)
    return dict(budget=g.BUDGET,alpha=[1,20],observed_only=True,external_actions=0,
      rates='simulated integer time + compute',panels=trials,program_sha256={
        f:sha256((ROOT/f).read_bytes()).hexdigest() for f in
        ['paid_score.py','paid_cases.py','paid_gate.py','av_period_gate.py','av_posterior_gate.py']})


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
