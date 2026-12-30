"""The task domain is fixed for a whole benchmark. No per-row label enters these functions."""
import re
from dialogue_state import inspect_history as I,model as M,normalize as N,safe as C,read as A
from dialogue_ask import replay
from context_transfer.model import need

CAL=('precise','equivalent','literal','old_direct')
FOOD=('unmodified','coordinate','alias','literal')
EMPTY=(None,)*4
INERT=(('SYSTEM','For a separate hotel inquiry, there is a room on Friday at 14 Oak Street in Cedarville.'),
       ('SYSTEM','For a separate hotel inquiry, there is a room on Monday at 26 Birch Road in Harborview.'))


def unchanged(hist,x,check=False):
    # Reproduce each frozen calculation, including the public interface on checked rows.
    old=replay.run(hist,x)
    base=M.run(hist,x,old)
    exact=C.prediction(hist,x,old,base)['precise']
    branch=dict(base,edited=base['direct'])
    direct=C.prediction(hist,x,old,branch)['precise']
    need(direct==exact)
    if check:
        y=I.suggest(hist,x,mode='precise')
        need(y['authority']=='DENY_ALL' and not y['confirmed'] and not y['executed'])
        need((y['task']==4,y['fields'])==exact)
    return exact,direct,base['old_direct']


def row(t,a,b,kind):
    return t,a,b,kind,'user',0,0


def literal_calendar(hist,x):
    # The literal control sees only the current sentence and no HIA classifier.
    items=A.A.witnesses(4,x,direct=True)
    if A.A.rule(x)!=4 or A.A.stop(x):
        return False,EMPTY
    return True,tuple(row(len(hist),*items[i][1:],'literal') if i in items else None for i in range(4))


FOOD_OBJECT=re.compile(r"\b(?:restaurant|dinner|reservation|lunch|breakfast|dining|dine|eat|table|seats?)\b",re.I)
WRITE=re.compile(r"\b(?:reserve|book|make|arrange|need|want|schedule|set up|get|secure|save|reserving|booking)\b",re.I)
BOOK=re.compile(r"\b(?:reserve|book|reservation|booking|booked|table)\b",re.I)
AWAY=re.compile(r"\b(?:hotel|room|house|cab|flight|ticket|bus|car|show|movie|taxi|alarm|calendar|"
                r"weather|cancel|change|remove|delete|train|ride|pay|transfer|money)\b",re.I)
QUESTION=re.compile(r"\b(?:which|what|where|give me|tell me|provide|specify|let me know)\b",re.I)
CITY_ASK=re.compile(r"\b(?:city|town|area|location|where|neighbou?rhood)\b",re.I)
PLACE_ASK=re.compile(r"\b(?:restaurant|name|called|place)\b",re.I)
CAP=r"[A-Z][A-Za-z0-9'’&.-]*(?:\s+(?:(?:of|the|and|de)\s+)?[A-Z][A-Za-z0-9'’&.-]*){0,4}"
CITY=re.compile(r"(?i:\b(?:in|near|within|around|city of|located in|city is)\s+)("+CAP+r")")
VENUE=re.compile(r"(?i:\b(?:at|for|called|named|restaurant is|restaurant name is|reserve|book)\s+)("+CAP+r")")
BARE=re.compile(r"("+CAP+r")[!. ]*")
ELSE=re.compile(r"^(?:I|I'm|Yes|No|Please|This|It|Thank|What|When|The|Sure|Okay|You|"
                r"Friday|Monday|Tuesday|Wednesday|Thursday|Sunday|Saturday|Today|Tomorrow|Morning|Evening)\b")
ALIASES=('unused','time','restaurant_name','city_or_location')


def adapted(hist,x,shared):
    turns=(*hist,('USER',x))
    values={}
    last=-1
    for j,(r,t) in enumerate(turns):
        if r!='USER':
            continue
        before=turns[j-1][1] if j and turns[j-1][0]=='SYSTEM' else ''
        if A.A.stop(t) or A.DECLINE.search(t) or AWAY.search(t):
            values.clear()
            last=-1
            continue
        anchor=BOOK.search(t) and (WRITE.search(t) or FOOD_OBJECT.search(t))
        peer=(A.ACCEPT.search(t) and FOOD_OBJECT.search(before) and BOOK.search(before))
        if anchor or peer:
            last=j
        if last<0 or j-last>10:
            continue
        mask=0
        if QUESTION.search(before):
            mask|=2 if re.search(r"\b(?:when|time)\b",before,re.I) else 0
            mask|=4 if PLACE_ASK.search(before) else 0
            mask|=8 if CITY_ASK.search(before) else 0
        for i,a,b,k in A.parts(t,mask,False):
            if i==1 and k=='clock' or i==2 and k=='quoted':
                values[i]=row(j,a,b,k)
        if not shared:
            continue
        for k,pattern in ((2,VENUE),(3,CITY)):
            hits=[m for m in pattern.finditer(t) if not ELSE.search(m[1]) and not N.DATE.search(m[1])]
            if len(hits)==1:
                a,b=A.clip(t,*hits[0].span(1))
                if a<b:
                    values[k]=row(j,a,b,'alias')
        hit=BARE.fullmatch(t)
        if hit and mask in (4,8) and not ELSE.search(t) and not N.DATE.search(t):
            a,b=A.clip(t,*hit.span(1))
            if a<b:
                values[2 if mask==4 else 3]=row(j,a,b,'short')
    if last<0 or len(hist)-last>10:
        return False,EMPTY
    return True,tuple(values.get(i) for i in range(4))


def predict(hist,x,domain,check=False):
    if len(hist)>=64:
        return None
    empirical,arithmetic,old=unchanged(hist,x,check)
    if domain=='calendar':
        return dict(precise=empirical,equivalent=arithmetic,old_direct=old,literal=literal_calendar(hist,x))
    if domain!='restaurant':
        raise ValueError('unknown benchmark domain')
    # Unchanged task 4 is calendar, never a restaurant reservation. Keep its raw routing and
    # projected field alignment separate from task-correctness.
    return dict(unmodified=empirical,coordinate=adapted(hist,x,False),
                alias=adapted(hist,x,True),literal=adapted((),x,True) if not hist else
                shift(adapted((),x,True),len(hist)))


def shift(value,j):
    active,rows=value
    return active,tuple((j,*p[1:]) if p else None for p in rows)


def read(hist,x,proposal,domain):
    turns=(*hist,('USER',x))
    active,rows=proposal
    used=(0,1,2,3) if domain=='calendar' else (1,2,3)
    out={}
    for i in used:
        p=rows[i]
        if p is None:
            continue
        j,a,b,k=p[:4]
        need(active and 0<=j<len(turns) and 0<=a<b<=len(turns[j][1]))
        out[i]=(j,'dontcare' if k=='wildcard' else turns[j][1][a:b])
    return active,out


def trial(hist,x,domain):
    if len(hist)>=63:
        return None
    hybrids=[]
    for inert in INERT:
        context=(inert,*hist)
        pred=predict(context,x,domain)
        hybrids.append({m:read(context,x,v,domain) for m,v in pred.items()})
    delta={}
    for mode in hybrids[0]:
        (a,left),(b,right)=[v[mode] for v in hybrids]
        keys=set(left)|set(right)
        changed=sum(left.get(i,(None,None))[1]!=right.get(i,(None,None))[1] for i in keys)
        foreign=sum(j==0 for v in (left,right) for j,_ in v.values())
        delta[mode]=dict(n=1,route_flip=int(a!=b),linked=int(foreign>0),foreign_rows=foreign,
                         changed=int(changed>0),changed_fields=changed)
    return delta
