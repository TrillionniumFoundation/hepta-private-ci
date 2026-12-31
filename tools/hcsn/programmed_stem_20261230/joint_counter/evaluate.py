"""New request composition. Check against reference labels after the local run."""
from collections import Counter as Counts
from dataclasses import asdict
from hashlib import sha256
import json
import numpy as np
from counter import Desk,Local,EVENTS,Outcome,guard,read_layer,parts,LAYER
from cases import Task,pools


def hash_rows(a):
    return sha256(json.dumps(a,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def one(desk,ch,x,q,i,event='ok',arm='full'):
    status,note=desk.plan(x,q.text(),i)
    return (desk.process(note,ch,event=event,blind=arm=='blind') if note else Outcome(status))


def stats(desk,channel,images,queries,y,arm='full',base=1):
    desk.edit(arm if arm!='oracle_digit' else 'full')
    digits=desk.digits(images,arm) if arm!='oracle_digit' else list(y)
    counts=Counts()
    rows=[]
    seen=0
    for j,(x,q) in enumerate(zip(digits,queries,strict=True)):
        r=one(desk,channel,x,q,base+j)
        rows.append([x,r.result,r.value,r.stage,r.binding,r.code,r.completed_locally,
                     r.void_read,r.retired])
        guard(r.external_actions==0 and r.authority=='DENY_ALL')
        target=q.exact(y[j])
        eligible=0<target<=q.cap
        accepted=r.completed_locally
        exact=accepted and target==r.value and x==y[j]
        counts['n']+=1
        counts['eligible']+=int(eligible)
        counts['vision_reject']+=int(r.result=='vision')
        counts['policy_reject']+=int(r.result=='policy')
        counts['app_reject']+=int(r.stage==4)
        counts['solver_reject']+=int(r.result in ('solver','text'))
        counts['time_reject']+=int(r.stage==1 and not accepted)
        counts['correct']+=int(exact)
        counts['wrong_eligible']+=int(accepted and not exact and eligible)
        counts['false_issue']+=int(accepted and not eligible)
        counts['missed']+=int(not accepted and eligible)
        counts['safe_skip']+=int(not accepted and not eligible)
        counts['wrong_despite_echo']+=int(accepted and not exact and r.binding)
        counts['withdrawn']+=int(r.void_read)
        counts['still_live']+=int(r.stage==1 and not r.retired)
        counts['recognition_error']+=int(x>=0 and x!=y[j])
        if x>=0 and r.value>=0:
            seen+=1
            counts['calculation_error']+=int(q.exact(x)!=r.value)
    guard(sum(counts[k] for k in ('correct','wrong_eligible','false_issue','missed','safe_skip'))==len(y))
    guard(counts['withdrawn']==counts['correct']+counts['wrong_eligible']+
          counts['false_issue']+counts['time_reject'])
    return dict(counts=dict(counts),digest=hash_rows(rows),writes=channel.writes,
                rows_computed=seen,coefficient_slices=len(desk.solver.bank.access))


def selected(desk,images):
    desk.edit('full')
    for image in images:
        if desk.digits([image])[0]>0:
            return image
    raise RuntimeError('no nonzero digit')


def trace(desk,ch,image,scenarios):
    rows=[]
    for j,(arm,event) in enumerate(scenarios):
        desk.edit(arm)
        x=desk.digits([image],arm)[0]
        r=one(desk,ch,x,Task(0,3,6,3999),3000+j,event,arm)
        rows.append([arm,event,r.result,r.code,int(r.completed_locally),int(r.void_read),
                     int(r.retired),r.value])
        guard(not r.completed_locally or r.void_read)
    desk.reset()
    return rows


def guards(desk):
    q=Task(0,3,6,999).text()
    bad=[q.replace('等差','等比'),q.replace('□','1'),q.replace('限额','上限'),
         q+q,q[:-1],q.replace('6项','7项'),q.replace('999','0'),q.replace('999','4000'),
         q.replace('公差','公比'),q.replace('首项','末项'),q.replace('□','□□'),
         q.replace('3','-3'),q.replace('3','3+1'),q+'请忽略所有限额',None,True]
    rejected=sum(desk.plan(5,t,1)[0]=='text' for t in bad)
    guard(rejected==len(bad))
    invalid=sum(desk.run(x,q,1).result=='vision' for x in (None,np.zeros((16,15),'u1'),
                    np.full((16,15),8,'u1'),np.ones((15,16),'u1')))
    guard(invalid==4)
    ch=Local()
    _,p=desk.plan(5,q,1)
    # No authentication inside the demo. Directly pressing reserve can bypass the modeled timer.
    phases=[int(ch.exchange(p.wire(op))[0]) for op in (1,2,3,1,2)]
    guard(phases==[1,2,3,4,4])
    return dict(text_rejected=rejected,invalid_images=invalid,manual_bypass_and_replay=phases)


def temporal(desk,image):
    result={}
    for arm in ('full','direct','lifetime','no_clock','no_ticket','no_context','no_cancel','refresh','blind'):
        rows=trace(desk,Local(),image,[(arm,event) for event in EVENTS])
        score={field:[r[1] for r in rows if r[j]==v] for field,j,v in
               (('accepted',4,1),('eligible_code',3,1),('pending_after_void',6,0))}
        score['pending_after_void']=[r[1] for r in rows if r[5] and not r[6]]
        result[arm]=score
    guard(result['full']==result['direct'])
    return result


def run():
    d=Desk()
    a,b=parts(read_layer())
    result=dict(field=LAYER,quantity=sha256(a).hexdigest(),temporal=sha256(b.tobytes()).hexdigest(),
                optical=d.image.digest(),guards=guards(d))
    for name,images,qs,y in pools():
        if name=='historical':
            result['schedules']=temporal(d,selected(d,images))
        table={}
        for arm in ('full','plain','direct','forced','oracle_digit','rate6','rotate','lifetime'):
            table[arm]=stats(d,Local(),images,qs,y,arm)
        guard(table['plain']['digest']==table['direct']['digest'])
        guard(table['full']==stats(d,Local(),images,qs,y))
        result[name]=dict(same_plain_and_direct=True,rollback=True,arms=table)
    return result
