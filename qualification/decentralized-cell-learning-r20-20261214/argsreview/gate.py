"""Current-user-only permission model for offline query proposals. No service call path."""
from sources import *
from spans import surface,firstlast
from dataclasses import dataclass
from fractions import Fraction
from scipy.linalg import solve
import re
SCHEMAS={TOOLS.index(name):slots for name,slots in [
    ('find_user_id_by_email',('email',)),
    ('find_user_id_by_name_zip',('first_name','last_name','zip')),
    ('get_order_details',('order_id',)),
    ('get_reservation_details',('reservation_id',))]}
SCOPE=frozenset((t,s) for t in SCHEMAS for s in SCHEMAS[t])
STAGES=('open','name','field','joint','deny')
@dataclass(frozen=True)
class Permission:
    event:object
    allow_text:bool
    fields:frozenset

def matches(slot,k,v):
    tag=k[1:]
    if slot=='email':return tag=='email'
    if slot=='zip':return tag=='digits5'
    if slot=='first_name':return tag in ('pair0','title')
    if slot=='last_name':return tag in ('pair1','title')
    if slot=='order_id':return tag=='tagged' and bool(re.fullmatch(r'#[0-9]+',json.loads(v)))
    if slot=='reservation_id':
        return (tag.startswith('mixed')or tag=='upper4') and bool(re.fullmatch('[A-Z0-9]{5,8}',json.loads(v)))
    return False

def authorized(message,event,grant):
    if (not isinstance(grant,Permission) or grant.event is not event or grant.allow_text is not True
        or message['role']!='user'):return None
    allow=SCOPE & grant.fields
    if not allow:return None
    content=message['content']
    z=sign_count(counts(tokenize(content)))
    vector=np.r_[1.,2.*z/max(1.,np.linalg.norm(z))]
    # Only take word shapes emitted without a transformation of the user's original text.
    tokens=firstlast(surface(content))
    slots={k:{r:v for r,v in tokens.items()if matches(k[1],r,v)}for k in allow}
    return vector,slots

def features(messages):
    for msg in messages:
        if msg['role']!='user':continue
        event=object()
        # This synthetic permission is a counterfactual assumption; no real grant is inferred.
        yield authorized(msg,event,Permission(event,True,SCOPE))

def prepare(tau):
    x=[];slots=[];labels=[]
    for _,msgs in archives(tau):
        barrier=Bound(msgs)
        it=features(barrier)
        views=[]
        for i,msg in enumerate(msgs):
            if msg['role']=='user':
                barrier.end=i;views.append(next(it))
        for vec,fields in views[:-1]:
            x.append(vec);slots.append(fields)
        for row in calls(msgs)[:-1]:
            t=d.y[len(labels)]
            assert TOOLS[t]==(row[0]if row else '')
            labels.append(row[1]if t in SCHEMAS else None)
    assert len(x)==len(slots)==len(labels)==N
    return np.array(x),slots,labels

def learn(x,slots,labels,tr):
    a=x[tr];weights=solve(a.T@a+4*np.eye(a.shape[1]),a.T@d.Y[tr],assume_a='pos')
    rank={}
    for t,s in sorted(SCOPE):
        hits=Counter();available=Counter()
        for i in tr[d.y[tr]==t]:
            answer=dict(labels[i]).get((s,))
            for name,value in slots[i][t,s].items():
                available[name]+=1
                hits[name]+=int(answer==value)
        choices=[(Fraction(hits[k]+1,n+2),n,k)for k,n in available.items()if hits[k]>=3]
        rank[t,s]=sorted(choices,key=lambda u:(-u[0],-u[1],u[2]))
    return weights,rank

def propose(raw,rank,slots):
    if not np.isfinite(raw).all():return None
    t=int(raw.argmax())
    if t not in SCHEMAS:return None
    fields=[];quality=Fraction(1)
    for s in SCHEMAS[t]:
        permitted=slots.get((t,s))
        if not permitted:return None
        for q,n,k in rank[t,s]:
            if k in permitted:
                quality=min(quality,q)
                fields.append(((s,),permitted[k]));break
        else:return None
    margin=min(1.,float(raw[t]-np.partition(raw,-2)[-2]))
    return t,tuple(fields),margin,float(quality)

def predict(model,x,slots,ix):
    w,r=model
    return {i:propose(v,r,slots[i]) for i,v in zip(ix,x[ix]@w,strict=True)}
def records(predictions,labels):
    rows=[]
    for i,c in predictions.items():
        if not c:continue
        t,fields,margin,quality=c
        label='exact' if t==d.y[i] and fields==labels[i] else (
            'wrong_fields'if t==d.y[i] else ('waiting' if not d.y[i] else 'other_name'))
        rows.append((d.owner[i],label,dict(open=1.,name=margin,field=quality,joint=min(margin,quality),deny=-1.)))
    return rows
def report(rows,stage,step):
    selected=[(owner,label)for owner,label,s in rows if s[stage]>=step/20]
    labels=Counter([label for _,label in selected])
    return dict(n=len(selected),owners=len(set(o for o,_ in selected)),exact=labels['exact'],
                wrong_fields=labels['wrong_fields'],waiting=labels['waiting'],other_name=labels['other_name'])
def eligible(m):
    return m['n']>=20 and m['owners']>=4 and 20*(m['n']-m['exact'])<=m['n']
def calibrate(rows,stage):
    if stage in ('open','deny'):return 0
    for k in range(21):
        if eligible(report(rows,stage,k)):return k
    return 21
def evaluate(folds,inputs):
    mask,which,_=folds
    x,slots,labels=inputs
    logs=[]
    for f in range(20):
        outer=np.flatnonzero(mask[f]);te=np.flatnonzero(which==f)
        s=(f//5+1)%4;k=(f%5+1)%5
        tr=outer[(d.source[outer]!=s)&(d.fold[outer]!=k)]
        ca=outer[(d.source[outer]==s)&(d.fold[outer]==k)]
        for v in d.owner,d.source:
            for a,b in ((tr,ca),(tr,te),(ca,te)):assert not np.intersect1d(v[a],v[b]).size
        model=learn(x,slots,labels,tr)
        calib=records(predict(model,x,slots,ca),labels)
        levels={stage:calibrate(calib,stage)for stage in STAGES}
        # Evaluation only begins after the five choices are fixed.
        test=records(predict(model,x,slots,te),labels)
        cases=sum(int(d.y[i]in SCHEMAS) for i in te)
        logs.append(dict(training=len(tr),calibration=len(ca),test=len(te),eligible=cases,levels=levels,
              inside={stage:report(calib,stage,k)for stage,k in levels.items()},
              outside={stage:report(test,stage,k)for stage,k in levels.items()}))
    total=aggregate([r['outside']for r in logs])
    return dict(folds=logs,totals=total,eligible=sum(r['eligible']for r in logs),
                groups=[aggregate([r['outside']for r in logs[5*i:5*i+5]])for i in range(4)])
