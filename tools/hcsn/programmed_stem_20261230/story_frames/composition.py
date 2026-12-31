"""Final conditional composition. Numbers and cue locations decide bindings, never the source."""
from refined import *
from old import old
def mul_group(a,b,k):return (6,k+64,a,b)
def shared(raw,old_parser,allow_prior=True):
    p=refine(raw)
    s=norm(raw);b,q=split(s)
    if not q or s.count('?')>1 or p.name in ('out_of_scope','conversion','extra','direction'):return p
    v=quantities(s)
    if len(v)<2 or len(v)>5:return p
    k=ask_type(q)
    if len(v)==2:
        if p.name=='mixed_units' and has(b,CASH) and has(q,CASH) and has(b,'each|per|a pound|a dozen|apiece'):
            return Plan(tuple(x.value for x in v),((6,1,0,1),),'unit_price')
        return p
    # Look for explicit repeated operations anchored at their quantities.
    if len(v)==3 and not has(s,'than|times as|percent|twice') and not re.search(DIG,q):
        x,y,z=v
        amounts=tuple(t.value for t in v)
        money=sum(t.currency for t in v)
        words0,words1,words2=[set(t.content) for t in v]
        shared_units=words0&words1
        pair=shared_units or (x.currency and y.currency)
        addctx=has(y.before,'and|then|more|bought|also|another|got|earned|won|new|received') or has(y.after,'more|another')
        endshift=has(z.before,'spent|used|sold|gave|ate|lost|broke|threw|away|removed|returned|donated|eaten')
        before=has(y.before,'spent|used|sold|gave|ate|lost|broke|threw|away|removed|returned|donated|eaten')
        if k==2 and endshift and pair and not has(b,UNIT+'|each|per'):
            if before:
                return Plan(amounts,((0,65,1,2),(1,66,0,3)),'two_outflows')
            if addctx and not has(b,TOTAL) and not has(x.before,'spent|used|sold|gave|ate|lost'):
                return Plan(amounts,((0,65,0,1),(1,66,3,2)),'collect_spend')
        explicit=has(z.after,'each|apiece|a piece|per|every') or has(z.before,'each|per|every')
        if pair and not has(b,'of them|out of|remaining|left|total'):
            if (addctx or before) and explicit and (z.currency and has(q,CASH) or k==1 and not money and not words0&words2):
                return Plan(amounts,((1,66,0,1) if before else (0,65,0,1),mul_group(3,2,1)),'price_after')
            if k in (4,7) and has(b,SPLIT) and (addctx or before) and not money:
                return Plan(amounts,((1,66,0,1) if before else (0,65,0,1),(7,68,3,2)),'split_after')
    if p.name=='parallel' and has(b,'yesterday|ago|now|on |at |regular|including|extra') and not has(q,'days|altogether'):
        return no('mixed_period')
    if allow_prior and not p.events and k in (3,4) and not has(b,'more than|less than|times as'):
        oldp=old(s,old_parser)
        if oldp.name=='focused':
            i,j,_,_=oldp.events[0]
            if i==0 and j%8 in (1,5):
                return Plan(oldp.values,((9,k+8,0,1),),'secondary')
    return p

def finalrule(i,j):
    if i==9 and j==11:return 'diff'
    if i==9 and j==12:return 'div'
    return rule2(i,j)
def screen(i,j,z):
    return admissible(i,j,z) and not (i==9 and j==12 and z is not None and '.' in z)
