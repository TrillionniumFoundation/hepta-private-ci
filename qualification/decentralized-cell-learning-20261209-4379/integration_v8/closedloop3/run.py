"""Fit on training simulator rows and grade frozen closed-loop predictions."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from math import comb
from random import Random
from statistics import stdev,mean
from pathlib import Path
import csv,io,json,sys
from learners import ARMS,train,pick,seedof,export
from world import D,BUDGET,FILTERS,Action,Environment,View,load,canonical,require
from reference import Relational

@dataclass
class Replay:
    status:str
    calls:list
    submitted:dict|None
    transitions:list
    scored:int
    packets:int
    scans:int
    @property
    def ok(self):return self.status=='ok'

def rollout(env,segment,m,arm,rng,degree):
    v=View(segment)
    calls,edges=[],[]
    ans=None
    scored=packets=scans=0
    while True:
        a,n,b=pick(m,v,arm,rng)
        scored+=n
        packets+=b
        if a is None:
            state='disconnected'
            break
        require(a in v.candidates(),'unbound action')
        edges.append(v.last+a.kind)
        if a.kind=='F':
            ans=v.answer()
            state='submitted'
            break
        if v.seen(a):
            state='repeat'
            break
        if len(calls)>=BUDGET:
            state='budget'
            break
        if a.kind=='D':scans+=300
        if a.kind=='C':scans+=300*(1+degree[v.records[a.i].origin])
        value=env.read(v,a)
        v.accept(a,value)
        calls.append(a)
    return Replay(state,calls,ans,edges,scored,packets,scans)

def evaluate(part,people,data,methods,model,arms=ARMS):
    # The relational answer is constructed only AFTER every arm has returned for that task.
    ref=Relational(data)
    degree=Counter(f['origin'] for f in data['flights'].values())
    require(sum(degree.values())==300,'flight table shape')
    base=Counter(owners=len(people))
    outputs={a:Counter() for a in arms}
    paths={a:Counter() for a in arms}
    logs={a:[] for a in arms}
    signatures={a:sha256() for a in arms}
    for j,uid in enumerate(people):
        env=Environment(data,methods,uid)
        for segment in FILTERS:
            runs={}
            for arm in arms:
                runs[arm]=rollout(env,segment,model,arm,Random(seedof(segment,j)),degree)
            if 'packed' in runs and 'cells' in runs:
                a,b=runs['packed'],runs['cells']
                require((a.calls,a.submitted,a.status)==(b.calls,b.submitted,b.status),'central equivalence')
            truth=ref.solve(uid,segment)
            base.update(tasks=1,bookings=truth.n,requests=len(truth.offers),
                        positives=truth.positives,negatives=len(truth.offers)-truth.positives,
                        empty=int(not truth.offers),floor=truth.floor,
                        over_budget_floor=int(truth.floor>BUDGET))
            for arm,r in runs.items():
                if r.status=='submitted':r.status=truth.grade(r.submitted,r.calls)
                paths[arm].update(r.transitions)
                n=len(r.calls)
                counter=outputs[arm]
                counter.update(tasks=1,success=int(r.ok),decisions=len(r.transitions),reads=n,
                               complete_reads=n if r.ok else 0,complete_floor=truth.floor if r.ok else 0,
                               paid=n if r.ok else BUDGET+1,scans=r.scans,scored=r.scored,bids=r.packets,
                               nonempty_success=int(r.ok and bool(truth.offers)),
                               normalized=(n if r.ok else BUDGET+1)/truth.floor)
                counter.update(['end_'+r.status])
                counter.update('read_'+x.kind for x in r.calls)
                if r.ok:require(n>=truth.floor,'lower bound')
                # Slot actions, lengths and status only. No original identifier or price in the digest.
                signatures[arm].update(canonical([j,segment,r.status,r.calls]))
                logs[arm].append((int(r.ok),n,n if r.ok else BUDGET+1,r.scans))
    report={}
    for arm,c in outputs.items():
        report[arm]=dict(**c,reads_per_success=c['reads']/c['success'] if c['success'] else None,
             complete_ratio=c['complete_reads']/c['complete_floor'] if c['complete_floor'] else None,
             paid_ratio=c['paid']/base['floor'],mean_paid_ratio=c['normalized']/base['tasks'],
             path_digest=signatures[arm].hexdigest(),edges=dict(paths[arm]))
    return dict(base=dict(base),policies=report,paired=paired(logs) if 'cells' in logs else {})

def signed(d):
    n=len(d)
    pos=sum(x>0 for x in d)
    neg=sum(x<0 for x in d)
    nonzero=pos+neg
    nz=min(pos,neg)
    p=min(1.,2*sum(comb(nonzero,j) for j in range(nz+1))/(2**nonzero))
    mu=mean(d)
    half=1.96*stdev(d)/n**.5
    return dict(total=sum(d),owners=n,more=pos,less=neg,ties=n-nonzero,sign_p=p,
                mean=mu,descriptive_normal_95=[mu-half,mu+half])

def paired(logs):
    # One independent index per owner, summing three repeated filters first.
    out={}
    for arm,values in logs.items():
        if arm=='cells':continue
        out[arm]={}
        for j,k in enumerate(('success','reads','paid','scan_rows')):
            v=[a[j]-b[j] for a,b in zip(logs['cells'],values)]
            out[arm][k]=signed([sum(v[i:i+len(FILTERS)]) for i in range(0,len(v),len(FILTERS))])
    return out

def save(name,obj):
    (D/name).write_bytes((json.dumps(obj,sort_keys=True,allow_nan=False,indent=1)+'\n').encode())

def table(report):
    fields='tasks success nonempty_success reads read_U read_B read_D read_C paid paid_ratio mean_paid_ratio complete_ratio scored bids scans'.split()
    buf=io.StringIO()
    w=csv.writer(buf,lineterminator='\n')
    w.writerow(['part','arm','floor']+fields)
    for part,x in report.items():
        for arm,row in x['policies'].items():
            w.writerow([part,arm,x['base']['floor']]+[row.get(k,0) for k in fields])
    return buf.getvalue()

def freeze():
    data,s,methods=load()
    m,c=train(data,methods,s['train'])
    model=dict(training=c,values=export(m))
    save('MODEL.json',model)
    z=evaluate('train',s['train'],data,methods,m)
    save('TRAIN.json',z)
    print(table({'train':z}),flush=True)

def frozen():
    lock=json.loads((D/'LOCK.json').read_text())
    for path,pin in lock.items():
        require(sha256((D/path).read_bytes()).hexdigest()==pin,'protocol or model changed')

def reproduce():
    frozen()
    data,s,methods=load()
    m,c=train(data,methods,s['train'])
    expect=json.loads((D/'MODEL.json').read_text())
    require(json.loads(canonical(dict(training=c,values=export(m))))==expect,'fit drift')
    out={}
    for part in ('train','dev','test','extra'):
        z=evaluate(part,s[part],data,methods,m)
        out[part]=z
        print(part,z['base'],[(k,v['success'],v['reads']) for k,v in z['policies'].items()],flush=True)
        if part=='train':require(z==json.loads((D/'TRAIN.json').read_text()),'train replay')
    return out

if __name__=='__main__':
    if sys.argv[1:]==['--fit']:freeze()
    elif sys.argv[1:]==[]:
        out=reproduce()
        save('RESULT.json',out)
        (D/'SUMMARY.csv').write_text(table(out))
    else:raise SystemExit('use --fit or no arguments')
