"""Frozen consensus and metamorphic audits. No label input."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
import json,re,tempfile,sys

ROOT=Path(__file__).resolve().parent
LOCK=(ROOT/'FROZEN.json').read_bytes()
for name,pin in json.loads(LOCK).items():
    if sha256((ROOT/name).read_bytes()).hexdigest()!=pin:
        raise ValueError('frozen audit changed')
sys.path.insert(0,str(ROOT.parent/'table_reason'))
from core import (Grid,Engine,Request,Skip,fallback,RANK,terms,digest,need,exact_set,
                  normalize,synthetic_reason,synthetic,selftest)
tempfile.tempdir=str(ROOT)
HIGH=set('highest largest biggest greatest longest tallest maximum max most heaviest latest newest'.split())
LOW=set('lowest smallest shortest minimum min fewest least cheapest earliest'.split())
REVERSE={'first':'last','last':'first','before':'after','after':'before','next':'previous','previous':'next'}
ORDER=set(REVERSE)|set('second third fourth fifth 1st 2nd 3rd 4th 5th top bottom end beginning preceding followed following prior passed final initial opening closing consecutive order succeeded subsequent'.split())
BLOCK=HIGH|LOW|ORDER|set('name team total place number group state time country rank year city date point player score against person round average count red blue green gold at on in of as did has who was are were the what where when which their that for all and not with how many does have had from more less than win won between both row column listed only three one two four five north east west south'.split())
PROBES=('rows','columns','rename','threshold','cue','rule')
WORD=re.compile(r'[^\W_]+')
COMPARE=re.compile(r'\b(more than|greater than|higher than|above|over|less than|fewer than|lower than|below|under) ([0-9]{1,7})(?![\w.,%])',re.I)
GT={'more than','greater than','higher than','above','over'}
INTEGER=re.compile(r'[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)')


def fold(s):
    return ' '.join(normalize(s).casefold().split())


@dataclass(frozen=True)
class Decision:
    sign:tuple
    answer:object


def route(engine,g,q):
    j,flag,step,ops=engine.joint.operators(q,g.h,g.types)
    z=engine.joint.reader.extract(q,g.h,g.types,ops[1],j,g.index,'hia48')
    base=Decision(('base',*z),fallback(g,z))
    r=Request(q,g,z)
    raw=engine.router.encode(r.q)
    inverted=engine.bad.encode(r.q)
    a=engine.router.route(raw,'hia48')
    b=engine.router.route(raw,'direct')
    c=engine.bad.route(inverted,'hia48')
    def arm(signal,mode):
        role,at=signal
        try:out=r.resolve(signal,mode)
        except Skip:return base
        direct=mode=='direct'
        dest=r.projection(role,at,direct)
        key=r.sortkey(role,at,dest,direct) if role in ('max','min','difference') else -1
        rank=next((RANK[t] for t in r.q if t in RANK),1) if role in ('max','min','first','last') else 1
        anchors=tuple((i,txt) for _,i,txt in r.anchors) if role in ('next','previous','difference') else ()
        return Decision((role,-1 if role=='difference' else dest,key,
                         r.filter_terms(role,mode),rank,anchors),out)
    return arm(a,'clock'),arm(b,'direct'),arm(c,'inverted')


def canonical(answer):
    return exact_set(answer) if answer else None


def common(a,b):
    return bool(a.answer and a.sign==b.sign and canonical(a.answer)==canonical(b.answer))


def eq_word(words,phrase):
    return next((i for i in range(len(words)-len(phrase)+1) if words[i:i+len(phrase)]==phrase),None)


def direction(q):
    t=set(terms(q))
    if t&{'difference','gap','spread','range','apart'}:return None
    cues=({k for k in ('first','last','previous','next','before','after') if k in t} |
          ({'max'} if t&HIGH else set()) | ({'min'} if t&LOW else set()))
    if len(cues)!=1:return None
    k=next(iter(cues))
    return {'after':'next','before':'previous'}.get(k,k)


def cue_alarm(q,d):
    k=direction(q)
    if k is None or d.sign[0]=='base':return None
    return k!=d.sign[0]


def integers(rows):
    columns={}
    for j,col in enumerate(zip(*rows,strict=True)):
        x=[fold(v) for v in col]
        if all(len(v)<=24 and INTEGER.fullmatch(v) for v in x):
            columns[j]=[int(v.replace(',','')) for v in x]
    return columns


def mentions(q,h):
    t=terms(q)
    result=[]
    for j,name in enumerate(h):
        heading=terms(name)
        if not heading or heading in (('a',),('the',),('in',),('no',)):continue
        i=eq_word(t,heading)
        if i is not None:result.append((i,j))
    return sorted(result)


def compare(q,h,cols):
    events=list(COMPARE.finditer(q))
    if len(events)!=1:return None
    m=events[0]
    mentioned=[j for p,j in mentions(q,h) if j in cols]
    if len(mentioned)==1:j=mentioned[0]
    elif len(cols)==1:j=next(iter(cols))
    else:return None
    x=int(m.group(2))
    larger=m.group(1).lower() in GT
    def hits(threshold):
        return tuple(i for i,v in enumerate(cols[j]) if (v>threshold if larger else v<threshold))
    ix=hits(x)
    for y in (x+1,x-1):
        if y>=0 and hits(y)==ix:
            return ix,q[:m.start(2)]+str(y)+q[m.end(2):]
    return ix,None


def standalone(g,q,cols):
    # A header/row scan independent of the proposal's lexical scores and hidden state.
    words=terms(q)
    t=set(words)
    field=mentions(q,g.h)
    x=compare(q,g.h,cols)
    if x and words[:2]==('how','many'):
        return [Fraction(len(x[0]))]
    role=direction(q)
    if role in ('max','min','first','last'):
        markers={'max':HIGH,'min':LOW,'first':{'first'},'last':{'last'}}[role]
        start=next(i for i,u in enumerate(words) if u in markers)
        out=next((j for p,j in field if p<start),None)
        if out is None:
            if 'who' in t:
                out=next((j for j,h in enumerate(g.h) if
                          set(terms(h))&{'name','player','artist','winner','person','team','driver'}),None)
            elif 'when' in t:
                out=next((j for j,h in enumerate(g.h) if set(terms(h))&{'date','year','season'}),None)
        if role in ('first','last'):
            if out is None:return None
            return [g.rows[0 if role=='first' else -1][out]]
        key=next((j for p,j in field if p>=start and j in cols),None)
        if key is None and len(cols)==1:key=next(iter(cols))
        if key is None:return None
        if out is None and words[:1]==('what',):out=key
        if out is None:return None
        top=(max if role=='max' else min)(cols[key])
        return [g.rows[i][out] for i,v in enumerate(cols[key]) if v==top]
    # With one literal header and one unambiguous row value in another column.
    if len(field)==1 and not t&{'many','number','sum','total','average'}:
        j=field[0][1]
        matches=set()
        for i,row in enumerate(g.rows):
            for k,v in enumerate(row):
                if k==j:continue
                phrase=terms(v)
                if not phrase or len(phrase)>12 or not any(w not in BLOCK for w in phrase):continue
                if eq_word(words,phrase) is not None:matches.add(i)
        if len(matches)==1:return [g.rows[next(iter(matches))][j]]
    return None


def reverse_rows(g,q):
    words=list(WORD.finditer(q))
    cues=[m for m in words if m[0].lower() in ORDER]
    if cues:
        if len(cues)!=1 or cues[0][0].lower() not in REVERSE:return None
        w=cues[0]
        q=q[:w.start()]+REVERSE[w[0].lower()]+q[w.end():]
    return q,g.h,g.rows[::-1],None


def rotate_columns(g,q):
    if len(g.h)<2 or len(set(map(fold,g.h)))!=len(g.h):return None
    if set(terms(q))&{'column','columns','leftmost','rightmost'}:return None
    return q,g.h[1:]+g.h[:1],[r[1:]+r[:1] for r in g.rows],None


def rename(g,q):
    text=terms(q)
    if 'verdanox' in text:return None
    protected=set().union(*(set(terms(h)) for h in g.h))
    if 'verdanox' in protected:return None
    for m in WORD.finditer(q):
        old=m[0].lower()
        if old in BLOCK or old in protected or not re.fullmatch(r'[a-z]{4,24}',old):continue
        if text.count(old)!=1 or (old,) not in g.index.keys:continue
        if len(g.index.keys[old,])!=1:continue
        blocked=False
        for r in g.rows:
            for x in r:
                u=terms(x)
                if 'verdanox' in u or (old in u and fold(x)!=old):
                    blocked=True
                    break
            if blocked:break
        if blocked:continue
        name='Verdanox' if m[0][0].isupper() else 'verdanox'
        return (q[:m.start()]+name+q[m.end():],g.h,
                [[name if fold(x)==old else x for x in r] for r in g.rows],(old,'verdanox'))
    return None


def expected(answer,substitute):
    if not substitute:return canonical(answer)
    old,new=substitute
    return exact_set([new if fold(x)==old else x for x in answer])


def evaluate(engine,g,q,cache):
    root=route(engine,g,q)
    a,b,wrong=root
    agreement=common(a,b)
    u=fold(q)
    cols=integers(g.rows)
    rule=standalone(g,u,cols)
    checks={}
    for k,d in [('normal',a),('shared_fault',wrong)]:
        if not d.answer or (k=='normal' and not agreement):continue
        checks[k]={'cue':cue_alarm(u,d),'rule':None if not rule else canonical(rule)!=canonical(d.answer)}
    if not checks:return root,rule,checks
    threshold=compare(q,g.h,cols)
    changed={'rows':reverse_rows(g,q),'columns':rotate_columns(g,q),'rename':rename(g,q),
             'threshold':(threshold[1],g.h,g.rows,None) if threshold and threshold[1] else None}
    for name,case in changed.items():
        if case is None:continue
        prompt,h,rows,sub=case
        if name=='threshold':variant=g
        elif name=='rename':variant=Grid(h,rows)
        else:
            if name not in cache:cache[name]=Grid(h,rows)
            variant=cache[name]
        x,y,z=route(engine,variant,prompt)
        if 'normal' in checks:
            checks['normal'][name]=not common(x,y) or canonical(x.answer)!=expected(a.answer,sub)
        if 'shared_fault' in checks:
            checks['shared_fault'][name]=canonical(z.answer)!=expected(wrong.answer,sub)
    return root,rule,checks


def witnesses():
    m=Engine()
    h=['Name','Team','Score','Year']
    rows=[['Rina','North','41','2001'],['Toma','South','26','2003'],['Nora','South','61','2002']]
    g=Grid(h,rows)
    cache={}
    q='Who had the highest score?'
    (a,b,z),direct,flags=evaluate(m,g,q,cache)
    need(common(a,b) and a.answer==direct==['Nora'] and z.answer==['Toma'])
    need(flags['shared_fault']['cue'] and flags['shared_fault']['rule'])
    need(not flags['shared_fault']['rows'])
    need(not flags['normal']['cue'] and not flags['normal']['rule'])
    for q in ('Who was first?','Who had the lowest score?','Who came immediately after Rina?'):
        (a,b,z),rule,f=evaluate(m,g,q,cache)
        need(common(a,b) and not f['normal']['rows'])
        need(a.answer==m.predict(q,g)[0]['clock'])
    name='Who came immediately after Rina?'
    changed=rename(g,name)
    need(changed and changed[-1]==('rina','verdanox'))
    need(expected(['Rina'],changed[-1])==exact_set(['Verdanox']))
    t='How many score values were above 40?'
    idx,new=compare(t,h,integers(rows))
    need(new==t.replace('40','39') and idx==(0,2))
    need(standalone(g,t,integers(rows))==[Fraction(2)])
    ne=Grid(h,[['Rina','North','40','2001'],['Toma','South','41','2003']])
    need(compare(t,h,integers(ne.rows))[1] is None)
    # A shared constant mistake can satisfy the group actions on row and column order.
    need(all(expected(['99'],sub)==exact_set(['99']) for sub in (None,('rina','verdanox'))))
    return 13
