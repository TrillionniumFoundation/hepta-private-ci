"""Relative-time tags written from each visible utterance before it is queried."""
import clock as C
from clock import W,MONTH,guard,ordinal,decode
N={t:i for i,t in enumerate(W['number'])}
N.update(a=1,an=1,couple=2)
N.update({str(i):i for i in range(1,101)})
WEEK=W['weekdays']
FORM={m.lower():i+1 for i,m in enumerate(MONTH)}
NOISE=set('next last previous yesterday day tomorrow week month year before after earlier later night time morning afternoon today evening weekend'.split())|set(WEEK)
def ask(q):
    return bool(q and (q[0]=='when' or (q[0] in ('what','which','on','in','at') and set(q[:4])&set(W['intake'])) or q[:2]==['how','long']))
def cues(tokens,stamp):
    y,m,d=stamp
    a=tokens
    for i,t in enumerate(a):
        prev=a[i-1] if i>=1 else ''
        prev2=a[i-2] if i>=2 else ''
        nxt=a[i+1] if i+1<len(a) else ''
        nxt2=a[i+2] if i+2<len(a) else ''
        unit=t.rstrip('s')
        if t=='yesterday' or t=='tomorrow':
            k=1 if t=='tomorrow' else -1
            if prev=='before' and t=='yesterday':k-=1
            if prev=='after' and t=='tomorrow':k+=1
            yield (i,k,'day','date',1.)
        elif t in ('today','tonight') or (prev=='this' and t in ('morning','afternoon','evening')):
            yield (i,0,'day','date',.9)
        elif t=='night' and prev=='last':yield (i,-1,'day','date',1.)
        elif unit in W['span']:
            if nxt in ('ago','earlier','later') and prev in N:
                delta=N[prev]*(1 if nxt=='later' else -1)
            elif prev in ('next','last','previous','past','this'):
                delta=1 if prev=='next' else 0 if prev=='this' else -1
            elif prev in N and prev2=='in':delta=N[prev]
            else:continue
            fmt={'day':'date','week':'week','fortnight':'week','month':'month','year':'year'}[unit]
            yield (i,delta,unit,fmt,1. if abs(delta)<=1 else .9)
        elif t=='weekend' and prev in ('last','past','this','next'):
            yield (i,-1 if prev in ('last','past') else 1,'week','weekend',.85)
        elif t in WEEK:
            diff=WEEK.index(t)-ordinal(stamp)%7
            if prev in ('next','this'):delta=diff if diff>0 else diff+7
            else:delta=diff if diff<0 else diff-7
            yield (i,delta,'day','date',.8 if prev in ('next','last') else .54)
        elif t in FORM:
            month=FORM[t]
            if prev in ('next','upcoming'):yy=y+int(month<=m)
            else:yy=y-int(month>m)
            if nxt.isdigit() and 1800<=int(nxt)<=2199:yy=int(nxt)
            yield (i,12*(yy-y)+(month-m),'month','month',.78)
        elif t.isdigit() and len(t)==4 and 1800<=int(t)<=2199 and prev in ('in','since','until','from','around'):
            yield (i,int(t)-y,'year','year',.74)
def emit(stamp,tag,q,method='hia'):
    _,n,unit,form,_=tag
    y,m,d=decode(stamp,n,unit,'direct' if method=='direct' else 'hia')
    if method=='zero':y,m,d=stamp
    if 'year' in q[:4] and q[0] in ('what','in','which'):form='year'
    if 'month' in q[:4] and q[0] in ('what','in','which'):form='month'
    base=f'{d} {MONTH[m-1]}, {y}'
    return {'date':base,'month':f'{MONTH[m-1]} {y}','week':'the week of '+base,
            'weekend':'the weekend of '+base,'year':str(y)}[form]
