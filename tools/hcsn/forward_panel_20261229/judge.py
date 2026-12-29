"""Time-bound read-only adjudication. Partial windows can never pass the full gate."""
from collections import Counter,defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import json
import math
import sys
import numpy as np
from .commit import Q,METHODS,FREEZE,select,windows,ratio,token,require,clip,binary_prefixes

DATA=Path(__file__).resolve().parents[3]/'research/hcsn_forward_panel_20261229'
FORECAST='4ed0ca3b6abe82a3643a8e1cff09e4067eed4879'
BOUND='36aa5723060985dc1b59b0aa1af9e89052043aaec4aa34b57392febeff93df46'
START='2026-12-29T05:54:14Z'
STOP='2026-12-30T13:54:14Z'


def read():
    blob=(DATA/'PREDICTIONS.json').read_bytes()
    require(sha256(blob).hexdigest()==BOUND,'prediction identity')
    d=json.loads(blob)
    raw=(DATA/'CONTEXT.json').read_bytes()
    require(sha256(raw).hexdigest()==d['raw_sha256'] and
            sha256(Path(__file__).with_name('commit.py').read_bytes()).hexdigest()==d['source'] and
            d['protocol']==FREEZE and d['methods']==METHODS,'frozen sources')
    panel=select(json.loads(raw))
    require(json.loads(json.dumps(panel))==d['panel'],'history selection')
    keys=windows(panel)
    require(set(d['forecasts'])==set(map(token,keys)),'prefix coverage')
    for y in keys:
        q,b,o,p,z,ps,wt,h=d['forecasts'][token(y)]
        require((p,z)==ratio(y) and len(wt)==len(h)==64,'field')
        require(ps==[clip(q/Q),clip(b/Q),y[-1],(sum(y)+1)/18,p/z,clip(b/(4*Q)+.75*p/z),clip(o/Q)],'prediction')
    return d


def utc(x):
    t=datetime.strptime(x,'%Y-%m-%dT%H:%M:%SZ')
    require(t.strftime('%Y-%m-%dT%H:%M:%SZ')==x,'time format')
    return t.replace(tzinfo=timezone.utc)


def eligible(periods,flows,last):
    next_time=utc(START)
    seen=defaultdict(set)
    for chunk in periods:
        require(utc(chunk['start'])==next_time and chunk['start']<=chunk['end'],'coverage')
        next_time=utc(chunk['end'])+timedelta(seconds=1)
        require(len(chunk['rows'])<=chunk['total'] and chunk['pages']==max(1,math.ceil(chunk['total']/100))
                and chunk['pages']<=10,'pagination')
        for run,w,created,updated,status,attempt in chunk['rows']:
            require(w in flows and utc(chunk['start'])<=utc(created)<=utc(chunk['end']) and
                    type(run)==int and utc(created)<=utc(updated),'scope')
            seen[run].add((w,created,updated,status,attempt))
    require(next_time==utc(last)+timedelta(seconds=1),'incomplete interval')
    rows=defaultdict(list)
    for run,entries in seen.items():
        if len(entries)!=1:continue
        w,c,t,state,n=next(iter(entries))
        if state in ('success','failure') and n==1 and START<=t<=last:
            rows[w].append((t,run,int(state=='success')))
    result={}
    for w,r in rows.items():
        counts=Counter(t for t,run,y in r)
        result[w]=sorted(x for x in r if counts[x[0]]==1)[:4]
    return result


def score(d,source,now=None):
    if now is None:now=datetime.now(timezone.utc)
    end=source['end']
    require(source['forecast']==FORECAST and source['start']==START and START<=end<=STOP
            and utc(end)<=now,'scope or future results')
    final=end==STOP
    by_repo=source['by_repo']
    index=defaultdict(dict)
    for r in d['panel']:
        if 'history' in r:index[r['repo']][r['workflow']]=r
    require(set(index)==set(by_repo),'repositories')
    all_scores=[]
    streams=[]
    misses=np.zeros(len(METHODS),int)
    n=bad=0
    unresolved=[]
    for name,group in index.items():
        if by_repo[name] is None:
            unresolved.append(name)
            continue
        selected=eligible(by_repo[name],set(group),end)
        current=[]
        for flow,r in group.items():
            y=[t[-1] for t in r['history']]
            known={t[1] for t in r['history']}
            forecasts=[]
            observed=[]
            for t,rid,target in selected.get(flow,[]):
                require(rid not in known and t>r['history'][-1][0],'event reuse')
                forecasts.append(d['forecasts'][token(y[-16:])][5])
                observed.append(target)
                y.append(target)
            report=dict(repo=name,workflow=flow,n=len(observed))
            streams.append(report)
            if not observed:continue
            n+=len(observed)
            bad+=len(observed)-sum(observed)
            p=np.array(forecasts)
            y=np.array(observed)[:,None]
            err=(p-y)**2
            pair=np.stack([err.mean(0),np.log(np.exp(2*err).mean(0))/2],axis=1)
            misses+=np.sum((p>=.5)&(y==0),axis=0)
            current.append(pair)
            report.update(failed=int(np.sum(y==0)),scores=pair.tolist())
        if current:all_scores.append((name,np.mean(current,axis=0)))
    eligible_count=sum(s['n']>0 for s in streams)
    result=dict(observed_through=end,final_window=final,repos=len(all_scores),
                flows=eligible_count,scorable=n,failures=bad,unresolved=unresolved,
                methods=METHODS,streams=streams,missed_failures=misses.tolist(),
                stable=False,physical_advantage=False,descriptive_only=True)
    if not all_scores:return result
    data=np.stack([a for _,a in all_scores])
    result['means']=data.mean(axis=0).tolist()
    result['repositories']={k:v.tolist() for k,v in all_scores}
    delta=data[:,0:1,:]-data[:,1:,:]
    rng=np.random.default_rng(61229)
    samples=rng.integers(0,len(data),size=(20000,len(data)))
    paired=delta[samples].mean(1)
    ci=np.quantile(paired,[.025,.975],axis=0)
    result['direct_minus_others']={key:dict(point=point.tolist(),lower=lo.tolist(),upper=hi.tolist())
        for key,point,lo,hi in zip(METHODS[1:],delta.mean(0),ci[0],ci[1])}
    if final and not unresolved and len(data)>=12 and eligible_count>=30 and bad>=12:
        result['descriptive_only']=False
        result['stable']=all(bool(np.all(hi<0)) for m,hi in zip(METHODS[1:],ci[1]) if m!='readonly')
        result['physical_advantage']=bool(np.all(ci[1,METHODS.index('readonly')-1]<0))
    return result


if __name__=='__main__':
    print(json.dumps(score(read(),json.loads(Path(sys.argv[1]).read_bytes())),indent=2,allow_nan=False))
