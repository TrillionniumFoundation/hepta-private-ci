"""Compared arms receive raw hypotheses before any execution."""
from rq_slots import prepared,compile_query,words
from rq_policy import guards,covers
from r2q_rank import parse,locate_slots
from r2q_vote import improved
from sheet_split import check
TEMP=('erase','back','ewma','expiry','bag','nohead')
ARMS=('edited','manual','old','rank','vote','raw','strict','gate','added')+TEMP
TEST=('old','manual','nohead','erase','ewma','expiry','bag','back')
EXTREME={1:{'greatest','largest','biggest','highest','maximum'},
         2:{'fewest','lowest','smallest','minimum'},5:{'mean','average'}}
def explicit(data,schema,candidate,risks):
    if not candidate or candidate[1]not in EXTREME:return False
    j,a,conditions=candidate
    if risks or not conditions or any(op!=0 for c,op,v in conditions):return False
    w=data[0]
    active=[z for z in w if z in EXTREME[a]]
    if len(active)!=1:return False
    tokens=[schema[0][j]]+[schema[0][c]for c,op,v in conditions]+[words(v)for c,op,v in conditions]
    if not all(h and any(w[u:u+len(h)]==h for u in range(len(w)))for h in tokens):return False
    if any(active[0]in h for h in tokens):return False
    return covers(w,tokens+[tuple(active)])
def infer(schema,text,head,child,parent):
    old=prepared(schema,text)
    prev,risks=compile_query(old,'main','clock',head)
    g=guards(old,prev,risks,schema[0])
    protect=g.get('text_tight',False)
    keep=lambda q:prev if protect else q
    p=parse(schema,text)
    now=locate_slots(p,head.bank,'clock')
    raw,gap,attrs=improved(now,schema,head,child)
    ans={'edited':keep(raw),'manual':keep(improved(now,schema,head,parent)[0]),'old':prev,
         'rank':keep(compile_query(now,'main','clock',head)[0]),
         'vote':keep(improved(old,schema,head,child)[0]),
         'raw':raw,'strict':prev if protect else None}
    for mode in TEMP:
        alt=locate_slots(p,head.bank,mode)
        proposal=improved(alt,schema,head,child,'clock'if mode=='nohead'else mode)[0]
        ans[mode]=keep(proposal)
    agree=all(ans[k]==prev for k in ('raw','rank','vote','manual','back','ewma','expiry','bag','nohead'))
    text=g.get('text_named')and all(schema[2][c]=='text'for c,op,v in prev[2])
    extra=not protect and agree and (text or explicit(old,schema,prev,risks))
    ans['gate']=prev if protect or extra else None
    ans['added']=prev if extra else None
    check(set(ans)==set(ARMS),'arms')
    check(not protect or all(ans[k]==prev for k in ARMS if k not in ('raw','added')),'gate replay')
    check(not ans['gate'] or ans['gate']==ans['edited'],'gate')
    return ans,gap,len(attrs)
