"""Post hoc exact oracle counts. Labels here never enter the frozen predictor."""
from collections import Counter
from itertools import product
from pathlib import Path
import json,sys,tempfile,hashlib
from cases import HELD,DEV,held,drift,parts
from editor import Q,Profile,inequalities,ceil,edit
from model import generations,Frame,HERE
from experiment import hashes,LOCK,MAPPINGS


def interval(p,w,pad=0):
    # Every example here has at most one nonzero relation boost, verified below.
    univariate=p.grouped((0,0,0,0))
    lo,hi=0,Q
    for i,j,a,b,h in inequalities([(univariate,w)],1,pad):
        d=a-b
        if d>0:lo=max(lo,ceil(h,d))
        elif d<0:hi=min(hi,(-h)//(-d))
        elif h>0:return None
    return (lo,hi) if lo<=hi else None


def data():
    rows=[]
    for stem,past in HELD:
        view=generations(past)[-1]
        for group,batch in [('template',held(past,stem)),('drift',drift(past,stem))]:
            for row in batch:
                text,q,y=row[-3:]
                f=Frame(text,q,view)
                p=f.profile
                active=[i for i,v in enumerate(p.strength) if v>0]
                assert len(active)<=1
                channel=p.channel[active[0]] if active else 0
                target=f.target(y)
                bounds=interval(p,target)
                teacher=p.winner((9799,)*4)
                preserve=interval(p,teacher)
                assert preserve[0]<=9799<=preserve[1]
                if bounds:
                    endpoints=set((0,Q,*bounds))
                    if bounds[0]>0:endpoints.add(bounds[0]-1)
                    if bounds[1]<Q:endpoints.add(bounds[1]+1)
                    for x in endpoints:
                        assert (p.winner((x,)*4)==target)==(bounds[0]<=x<=bounds[1])
                rows.append(dict(group=group,label=row[1] if group=='template' else row[0],channel=channel,
                    text=text,q=q,expected=y,target=target,teacher=teacher,active=bool(active),
                    required=bounds,safe=interval(p,target,4),preserve=preserve,p=p))
    return rows


def best(rows,partition,key):
    """Count maximum simultaneous targets for each independent gain, exactly."""
    cond=[]
    for i in range(max(partition)+1):
        block=[r for r in rows if partition[r['channel']]==i]
        events=Counter({0:0,Q+1:0})
        for row in block:
            if row[key]:
                lo,hi=row[key]
                events[lo]+=1
                events[hi+1]-=1
        running=0
        top=-1
        intervals=[]
        boundaries=sorted(events)
        for l,h in zip(boundaries,boundaries[1:]):
            running+=events[l]
            if running>top:
                intervals=[];top=running
            if running==top:
                if intervals and intervals[-1][1]+1==l:intervals[-1][1]=h-1
                else:intervals.append([l,h-1])
        cond.append(dict(count=len(block),best=top,bands=intervals))
    return dict(hit=sum(v['best'] for v in cond),channels=cond)


def partitions():
    for p in product(range(4),repeat=4):
        if p[0]==0 and all(v<=max(p[:i])+1 for i,v in enumerate(p) if i>0):yield p


def survey(rows):
    methods={name:best(rows,g,'required') for name,g in MAPPINGS.items()}
    all_parts={}
    for group in partitions():
        key=''.join(map(str,group))
        all_parts[key]=best(rows,group,'required')['hit']
    assert len(all_parts)==15
    return dict(n=len(rows),oracles=methods,partitions=all_parts,
                guarded_four=best(rows,MAPPINGS['separate'],'safe')['hit'],
                unreachable_single=sum(r['required'] is None for r in rows))


def protected(rows,dev):
    # Labels of old public cases are NOT used in 'all' or 'affected_only'.
    out={}
    for mode in ('all','not_clean','correct_oracle'):
        old=[r for r in rows if (mode=='all' or (mode=='not_clean' and r['channel']!=0)
                   or (mode=='correct_oracle' and r['teacher']==r['target']))]
        obligations=dev+[(r['p'],r['teacher']) for r in old]
        result=edit(obligations,(9799,)*4,0)
        report=dict(retained=len(old),weights=result)
        if result is not None:
            assert all(p.winner(result)==i for p,i in obligations)
            report.update(unchanged=sum(r['p'].winner(result)==r['teacher'] for r in rows),
                          hit=sum(r['p'].winner(result)==r['target'] for r in rows))
        out[mode]=report
    return out


def max_margin(dev,dim):
    group=MAPPINGS[dim]
    obligations=[(p.grouped(group),i) for p,i in dev]
    origin=(31943,)*(max(group)+1)
    low,high=0,1
    while edit(obligations,origin,high) is not None:
        high*=2
    while high-low>1:
        m=(high+low)//2
        if edit(obligations,origin,m) is None:high=m
        else:low=m
    result=edit(obligations,origin,low)
    assert result is not None and edit(obligations,origin,low+1) is None
    return dict(pad_ticks=low,weights=tuple(result[i] for i in group))


def inspect(rows):
    dev=[]
    v=generations('praised')[-1]
    for l,r,y in parts('praised',DEV):
        f=Frame(l+' '+r,'Who did Miro praise?',v)
        dev.append((f.profile,f.target(y)))
    robust={k:max_margin(dev,k) for k in ('merged','separate')}
    for key,d in robust.items():
        for group in ('template','drift'):
            d[group]=sum(r['p'].winner(d['weights'])==r['target'] for r in rows if r['group']==group)
    witnesses={}
    for i in range(4):
        same=[r for r in rows if r['channel']==i and r['required']]
        lo=max(same,key=lambda r:r['required'][0])
        hi=min(same,key=lambda r:r['required'][1])
        if lo['required'][0]>hi['required'][1]:
            witnesses[i]=[{k:r[k] for k in ('group','text','q','expected','required')} for r in (lo,hi)]
    return dict(preservation=protected(rows,dev),margin_from_dev=robust,contradictions=witnesses)


if __name__=='__main__':
    assert __debug__
    tempfile.tempdir=str(HERE)
    assert hashes()==json.loads(LOCK.read_bytes())
    rows=data()
    response=dict(lock=hashlib.sha256(LOCK.read_bytes()).hexdigest(),whole=survey(rows),
            template=survey([r for r in rows if r['group']=='template']),
            drift=survey([r for r in rows if r['group']=='drift']),**inspect(rows))
    with Path(sys.argv[1]).open('x') as f:f.write(json.dumps(response,sort_keys=True,indent=1)+'\n')
