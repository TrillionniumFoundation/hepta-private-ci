"""Retrospective exact edit bounds and train-only additive row selection."""
from functools import lru_cache
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
import json,gzip,hashlib
import r2q_main
from rq_clock import Bank,ClockHead,reopen
from rq_control import restore
from rq_judge import exact
from rq_slots import columns,compile_query
from r2q_rank import parse,locate_slots
from r2q_vote import attributes,Proxy,Vote
from r2q_ceiling import boundary
from r2q_judge import audit
from r3q_measure import context,eligible,change,measures,edit
from sheet_split import write,sha,canonical,check
ROOT=Path(r2q_main.__file__).resolve().parent
PARENT='1cb5a442161121e895f9309d9b57976d8277b78fc78ae7dc771a98c2bdc30c3d'
def session(a):
    protocol=r2q_main.bind(a)
    check(protocol==PARENT,'parent')
    return audit(a,protocol)
def legacy(a):
    h=json.loads((a.legacy/'rq_child.json').read_bytes())
    return ClockHead(restore(h['packets']),Bank(reopen(h['clock']))),Vote(json.loads((ROOT/'r2q_child.json').read_bytes()))
class Limits:
    def __init__(self):self.pool=defaultdict(dict)
    def step(self,key,before,is_sum,answers):
        count=self.pool[key]
        for i,ok in enumerate(answers):
            c=count.setdefault(i,[0,0,0])
            c[0]+=ok
            c[1]+=(ok-before)*is_sum
            c[2]+=(1-ok)*before
    def finish(self,base,restore):
        n=zero=mixed=0
        allrows=[]
        for rows in self.pool.values():
            free=[s for s,x,z in rows.values()if z==0]
            check(bool(free),'identity')
            n+=max(s for s,x,z in rows.values());zero+=max(free)
            mixed+=any(x>0 and z>0 for s,x,z in rows.values())
            allrows.append([(x,z)for s,x,z in rows.values()])
        costs,k=boundary(allrows)
        aim=max(restore-base,0)
        return dict(contexts=len(self.pool),included=k,conflicts=mixed,logical_max=n,
                    preserve_max=zero,preserve_sum=base+sum(x==0 for x in costs)-1,
                    sum_max=base+len(costs)-1,
                    restore_loss=costs[aim]if aim<len(costs)else None,
                    cost_curve=costs)
def analyze(a):
    path,t,q,groups,meta,refs,conn,pin=session(a)
    conn.close()
    head,child=legacy(a)
    tab=lru_cache(512)(lambda k:columns(t[k]))
    c=Counter()
    pools={k:Limits()for k in ('old','type','role','full','switch')}
    local=defaultdict(lambda:[0,0])
    with gzip.open(path,'rb')as f:
        for (k,text),z,(g,clean),line in zip(q,refs,groups,f,strict=True):
            if not clean:continue
            goal=exact([z['sel'],z['agg'],z['conds']])
            b=json.loads(line)
            pred=b['edited'];ok=int(exact(pred)==goal)
            old=int(exact(b['old'])==goal);is_sum=int(z['agg']==4)
            view=tab(k)
            p=locate_slots(parse(view,text),head.bank,'clock')
            agg,op=head.run(p[2],'clock')
            attrs=tuple(attributes(p,view,agg))
            winner=child.winner(attrs)[0]
            answers=[]
            for i in range(6):
                prop=compile_query(p,'main','clock',Proxy(i,op))[0]
                if i==winner:check(prop==b['raw'],'replay')
                answers.append(int(exact(b['strict']or prop)==goal))
            check(answers[winner]==ok,'identity')
            m=measures(view,p,pred)
            choices=eligible(pred,view[2],b['gate'])
            ix=context(m)if choices else -1
            post=int(choices and exact(change(pred))==goal)if choices else ok
            if choices:
                check(post==answers[4],'nested edit')
                local[ix][0]+=post*(1-ok);local[ix][1]+=ok*(1-post)
            keys={'old':attrs,'type':(attrs,choices),'role':(attrs,choices,ix),'full':(attrs,choices,ix,m)}
            for name,key in keys.items():pools[name].step(key,ok,is_sum,answers)
            pools['switch'].step(ix,ok,is_sum,(ok,post))
            c.update(n=1,old=old,old_sum=old*is_sum,edited=ok,edited_sum=ok*is_sum,
                strict=int(b['strict']is not None),gate=int(b['gate']is not None),
                eligible=choices,slot_oracle=max(answers),slot_sum=max(answers)*is_sum)
    report={k:p.finish(c['edited_sum'],c['old_sum'])for k,p in pools.items()}
    for key in ('preserve_max','preserve_sum','logical_max','sum_max'):
        v=[report[k][key]for k in ('old','type','role','full')]
        check(v==sorted(v),'refinement')
    rec=dict(source=a.pin,parent=PARENT,split=a.split,counts=c,bounds=report)
    if a.split=='train':
        update=edit(local)
        protected=c['edited_sum']+sum(local[k][0]for k in update['enabled'])
        check(protected==report['switch']['preserve_sum'],'optimum')
        rec['patch']=write(a.dest/'r3q_packet.json',update)
    print(write(a.dest/('r3q_'+a.split+'_audit.json'),rec),c)
    for k,v in report.items():print(k,{n:r for n,r in v.items()if n!='cost_curve'})
