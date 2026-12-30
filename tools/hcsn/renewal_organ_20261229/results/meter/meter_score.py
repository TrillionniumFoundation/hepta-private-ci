"""Exact query audit in independent synthetic sequences. No host-time claim."""
import sys,json
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import meter_policy as q
from meter_policy import pin,need
pin('paid_wake.py','963289a56ed6059aa9f900635f1cd663f8f825df684aedb42d31493c2ec3e3bb')
pin('METER_PLAN_ZH.md','c15b859430952cfe2127d06b2e38c4079a3f80766796f5d7d2ae012dba23189c')
pin('meter_env.py','95cbd0cbe160cd9fa44a1e8bc505a2e72e79ddd4b1b7a1e8ac4e8810b37a5950')
import meter_env as e
from paid_wake import Wake
def answerer(d,t,k):
    j=0
    def ask(item):
        nonlocal j
        j+=1
        return ((t>=item) if d=='level' else (t[item[0]]==item[1]))^(j==k)
    return ask
def path(d,head,rows,method,engine=None):
    s=q.Meter(d,head,method)
    out=[]
    for target,flips in rows:
        a=s.begin()
        child,n=q.drive(d,s.parent,a,answerer(d,target,flips[a]))
        need(child==target,'coverage')
        r,b=s.r,s.b
        y=s.finish(child,n)
        if engine is not None: q.verify(s.rows,engine)
        out.append((n,a,r,b,y,s.balance,s.room[2*r+b]))
    return out,s

def old(d,head,rows):
    z=Wake(d,head,True,q.g.IntegerCheck())
    fees=((128,128,128,128),)*2
    out=[]
    for target,flips in rows:
        a=z.begin(fees,6000)
        ask=answerer(d,target,flips[a])
        while (item:=z.next_query()) is not None:need(z.observe(ask(item),128,128),'old')
        m=z.finish()
        need(z.parent==target,'previous coverage')
        out.append((m['queries'],a,-1,m['baseline'],m['local'],0,0))
    return out,None

def group(d,f):
    names=('prior','wake','react','learn','bank')
    gains={m:Counter() for m in names}
    loss={m:[0,0] for m in names}
    group_totals={}
    rows=[]
    traces=[]
    h=q.g.h.CarryAssembly()
    for i in range(e.N):
        p,steps=e.cases('audit',d,f,i)
        runs={k:old(d,p,steps) if k=='wake' else path(d,p,steps,k,h if i==0 and k=='bank' else None) for k in names}
        ref=runs['prior'][0]
        traces.append(e.digest([runs[k][0] for k in names]))
        record={}
        for k,(log,s) in runs.items():
            total=bad=worst=0
            history=[0]*16
            peak=0
            change=0
            for (n,a,_,b,y,bal,local),(base,_,_,bb,yy,*_),(_,_,r,*_) in zip(log,ref,runs['bank'][0],strict=True):
                need((b,y)==(bb,yy),'same reference')
                key=2*r+b
                diff=base-n
                total+=diff
                change+=int(a!=b)
                bad=max(0,bad-diff)
                history[key]=max(0,history[key]-diff)
                peak=max(peak,history[key])
                worst=max(worst,bad)
                group_totals.setdefault(str(key),Counter())[k]+=diff
                if k=='bank':need(bad<=48-bal and history[key]<=s.bound-local,'interval floor')
            gains[k].update(tasks=len(log),asked=sum(x[0] for x in log),switches=change,gain=total,
                      wins=int(total>0),ties=int(total==0),blocked=s.blocked if s else 0,writes=s.writes if s else 0)
            loss[k]=[max(loss[k][0],worst),max(loss[k][1],peak)]
            record[k]=total
        rows.append(record)
    return dict(aggregate=gains,interval_loss=loss,group_gains=group_totals,gain_each=rows,
                hia_source_checks=h.calls,trace=e.digest(traces))

def main():
    q.install()
    need(json.loads(pin('meter_env.json','40edcb36f1efb733e9d9e8a7d17112317132bdac7b4f0205d94621a7f0405a37'))==e.pins(),'pins')
    scores={}
    for d in e.DOMAINS:
        for f in e.FAMILIES:
            y=group(d,f)
            scores[d+'/'+f]=y
            print(d,f,[y['aggregate'][k]['gain'] for k in y['aggregate']],y['interval_loss']['bank'],file=sys.stderr,flush=True)
    return dict(scores=scores,criterion=all((a:=scores[d+'/mimic']['aggregate'])['bank']['gain']>max(0,a['wake']['gain']) for d in e.DOMAINS))
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
