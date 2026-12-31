"""Retrospective group cross-fitting on the same two partitions."""
from functools import lru_cache
from collections import Counter,defaultdict
from r3q_replay import lines
from r3q_facets import address,candidates,transact,digest
from r3q_measure import measures,eligible,context,change
from r2q_rank import parse,locate_slots
from r2q_vote import attributes
from rq_slots import columns
from rq_sql import execute
from rq_judge import exact,compare
from r3q_audit import session,legacy
from sheet_split import sha,canonical,check,write
import gzip,json
N=5
def fold(name,group):
    return int(sha(canonical([name,group])),16)%N
def table(rows):
    c=defaultdict(Counter)
    for group,ix,x,y in rows:c[ix].update(n=1,pre=x,post=y)
    return c
def audit(a,seal):
    path,view=lines(a,seal)
    source,t,q,groups,meta,refs,db,pin=session(a)
    check(view==meta,'source')
    head,_=legacy(a)
    schema=lru_cache(512)(lambda k:columns(t[k]))
    audit=Counter();base=Counter()
    observations=[]
    with gzip.open(path,'rb')as f,gzip.open(source,'rb')as old:
        for (k,text),z,(g,clean),line,raw in zip(q,refs,groups,f,old,strict=True):
            if not clean:continue
            b=json.loads(raw);p=json.loads(line)['pinned'];r=p['retained']
            gold=[z['sel'],z['agg'],z['conds']]
            types=t[k]['types'];expect=execute(db,k,types,gold,True)
            key=fold(a.split,g)
            base[key]+=1
            hit=lambda e:bool(compare(db,k,types,e,gold,expect)[3])
            first=hit(b['old']);current=hit(b['edited']);after=hit(r)
            was_sum=z['agg']==4
            audit.update(n=1,orig_sum=was_sum and first,prior_sum=was_sum and current,
                retained_sum=was_sum and after,orig_dropped=was_sum and first and not current,
                recovered=was_sum and first and not current and after,orig_missing=was_sum and first and not after,
                replaced=was_sum and after and not first,old_hit_loss=current and not after,
                strict_bytes_changed=b['strict']is not None and b['strict']!=r,
                gate_bytes_changed=b['gate']is not None and b['gate']!=r)
            pred=b['edited']
            if not eligible(pred,types,b['gate']):continue
            v=schema(k)
            p=locate_slots(parse(v,text),head.bank,'clock')
            attrs=attributes(p,v,head.run(p[2],'clock')[0])
            m=measures(v,p,pred)
            ix=address(attrs,m)
            potential=hit(change(pred))
            check(current==(exact(pred)==exact(gold))and potential==(exact(change(pred))==exact(gold)),'logical vs joint')
            observations.append((key,ix,int(current),int(potential)))
    db.close()
    return observations,audit,base
def inspect(train,ta,dev,da):
    one,tc,tb=audit(train,ta);two,dc,db=audit(dev,da)
    rows=one+two
    raw=json.loads((train.dest/'private_r3q_facets.json').read_bytes())
    variants,record=transact(table(one),table(two))
    check(record==raw['record'],'recreated')
    totals=defaultdict(Counter);folds=[]
    for i in range(N):
        fit=table(row for row in rows if row[0]!=i)
        hold=table(row for row in rows if row[0]==i)
        d={}
        for need in (1,2,3):
            keys=candidates(fit,need);c=Counter()
            c.update(n=tb[i]+db[i],edited_coordinates=len(keys))
            for ix,r in hold.items():
                c['eligible']+=r['n']
                if ix in keys:
                    c.update(changed=r['n'],harm=r['pre'],gain=r['post'])
            d[str(need)]=c;totals[str(need)].update(c)
        folds.append(d)
    for v in totals.values():check(v['n']==tc['n']+dc['n'],'denominator')
    combined=table(rows);active=variants['retained']
    support=Counter()
    for k in active:
        pos=combined[k]['post']
        support.update(active=1,only_input=combined[k]['n']==1,only_hit=pos==1,positive=pos)
    result=dict(train=tc,dev=dc,support=support,folds=folds,totals=totals,
                seals=dict(train=ta,dev=da),script=sha(__import__('pathlib').Path(__file__).read_bytes()))
    print(write(train.dest/'r3q_holdout.json',result),tc,dc,support,dict(totals))
