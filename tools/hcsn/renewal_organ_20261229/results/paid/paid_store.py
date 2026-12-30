"""Optional committed-boundary state and fail-closed receipts for the paid selectors.
This is a separate host utility. Disk I/O is not charged by the synthetic trial meter.
"""
from pathlib import Path
from hashlib import sha256
from random import Random
import json,sys,os,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from paid_gate import Paid,need,g,Q,S
from paid_wake import Wake


def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def state(s):
    need(s.closed is None and s.trial is None,'no incomplete or failed checkpoints')
    return dict(version=1,domain=s.domain,parent=s.parent,rule=s.rule,prior=s.base,
       t=s.t,ones=s.ones,fixed=s.fixed,rows=s.features.rows if s.features else None,
       ledger=dict(budget=s.ledger.budget,lower=s.ledger.lower,twice=s.ledger.twice,
                   variation=s.ledger.variation),
       wake=[s.age,list(s.single)] if isinstance(s,Wake) else None)


def failed(s):
    need(s.closed is not None,'stopped attempt')
    return dict(reason=s.closed,charged=s.fee+s.time+s.over+getattr(s,'monitor',0),
                committed=False,completed=s.t,active_time=s.time+s.over+getattr(s,'monitor',0))


def save(s,path):
    payload=pack(state(s))
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        p=Path(f.name)
        try:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            p.unlink(missing_ok=True)
            raise
    try:p.replace(path)
    finally:p.unlink(missing_ok=True)
    return sha256(payload).hexdigest()


def load(path,token,engine=None,coin=None):
    raw=path.read_bytes()
    need(sha256(raw).hexdigest()==token,'stale or damaged')
    d=json.loads(raw)
    need(d['version']==1,'version')
    item=d['ledger']
    domain,parent,rule=d['domain'],d['parent'],d['rule']
    if domain=='level':need(type(parent) is int and 0<=parent<128,'level')
    if d['wake'] is not None:
        need(rule in ('hard','raw'),'wake profile')
        s=Wake(domain,parent,rule=='hard',engine,item['budget'])
        age,past=d['wake']
        need(len(past)==2 and all(type(i) is int and 0<=i<=2 for i in [age,*past]),'duration')
        s.age,s.single=age,past
    else:
        if rule=='safe':need(coin is not None,'external randomizer required')
        s=Paid(domain,parent,rule,coin,engine,item['budget'])
    need(all(type(d[x]) is int for x in ('prior','t','ones')) and d['prior'] in (0,1)
         and 0<=d['ones']<=d['t'] and type(d['fixed']) is bool,'counts')
    s.base,s.t,s.ones,s.fixed=d['prior'],d['t'],d['ones'],d['fixed']
    need(all(type(item[k]) is int for k in ('lower','twice','variation')) and item['variation']>=0,'ledger')
    s.ledger.lower,s.ledger.variation,s.ledger.twice=item['lower'],item['variation'],item['twice']
    if rule in ('hard','safe'):need(s.ledger.available>=0,'solvency')
    if s.features:
        rows=tuple(tuple(x) for x in d['rows'])
        need(len(rows)==20 and all(len(r)==5 and r[:4]==(0,0,0,0) and type(r[4]) is int and
             0<=r[4]<=S and r[4]%(S//Q)==0 for r in rows) and not any(r[4] for r in rows[8:]),'Q38')
        s.features.rows=rows
    need(pack(state(s))==raw,'noncanonical')
    return s


def exercise():
    from paid_slack_cases import schedules
    from paid_score import observe
    matched=0
    stale=0
    paths=[]
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'checkpoint'
        for domain in ('icons','level'):
            for rule in ('safe','hard','wake'):
                parent,steps=schedules(domain,'pulse',0)
                rng=[Random(63827),Random(63827)]
                def create(i):
                    engine=g.IntegerCheck()
                    return Wake(domain,parent,True,engine) if rule=='wake' else Paid(domain,parent,rule,rng[i],engine)
                x,y=create(0),create(1)
                token=save(y,p)
                log=[]
                for quotes,deadline,target,errors,meters in steps:
                    y=load(p,token,g.IntegerCheck(),rng[1])
                    a=x.begin(quotes,deadline)
                    need(y.begin(quotes,deadline)==a,'choice')
                    i=0
                    while (q:=x.next_query()) is not None:
                        need(y.next_query()==q,'continuation')
                        bit=observe(domain,target,q,i+1==errors[a])
                        f,t=meters[a][i]
                        need(x.observe(bit,f,t) and y.observe(bit,f,t),'actual outcome')
                        i+=1
                    item=x.finish()
                    need(y.finish()==item and pack(state(x))==pack(state(y)),'trace and prices')
                    matched+=1
                    log.append(item)
                    prev=token
                    token=save(y,p)
                    try:load(p,prev,g.IntegerCheck(),rng[1])
                    except ValueError:stale+=1
                    else:raise ValueError('old accepted')
                paths.append([domain,rule,sha256(pack(log)).hexdigest(),token])
    return dict(paired_boundaries=matched,stale_rejections=stale,paths=paths)


if __name__=='__main__':print(json.dumps(exercise(),sort_keys=True,indent=1))
