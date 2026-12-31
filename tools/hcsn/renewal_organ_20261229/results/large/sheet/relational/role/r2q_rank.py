"""Column selection and condition role hypotheses. No question identifiers."""
from collections import Counter,defaultdict
import re,unicodedata
from rq_slots import *
from rq_control import LEX
REPLACEMENTS={
 'artist':'performer musician singer actor band',
 'performer':'singer artist musician actor',
 'gamer':'player',
 'director':'directed',
 'college':'university school',
 'award':'prize medal',
 'won':'wins winner win result w',
 'lost':'loss losses loser l',
 'scored':'score point points goals',
 'team':'club franchise school',
 'record':'result score',
 'event':'competition tournament race',
 'venue':'stadium site ground location',
 'population':'people inhabitant',
 'birth':'born birthday',
 'date':'year day',
 'where':'nation location place site city country state venue',
 'nationality':'country nation',
 'district':'county area',
 'place':'rank ranking location position',
 'ranked':'rank position place standing',
 'position':'pos rank placement place',
 'winner':'champion win',
 'recorded':'artist singer date',
 'home':'host',
 'name':'title person',
 'wrote':'author writer',
 'work':'occupation title job',
 'release':'released premiere opening date',
 'role':'character part',
 'distance':'length km mile',
 'duration':'length time',
 'year':'yr season',
 'cost':'price amount fee',
 'who':'name player winner person driver singer artist candidate author recipient',
 'height':'tall',
 'number':'no num',
}
ROLEPLUS=set('what which where when why who whose name give show list find tell determine get number sum total minimum maximum average many count how identify select return'.split())
ROLEMINUS=set('where whose when for with had having if while from than that under over above below less greater lower higher after before as during at in against on and'.split())
def role(w):
    return -1 if w in ROLEMINUS else 1 if w in ROLEPLUS else 0
def delta(seq,bank,mode):
    if mode=='nohead':return 0
    value=bank.decide(seq,0,mode)
    return (0,1,-1)[value]
def paint(w,hh,bb):
    full,align=locate(w,hh,bb)
    cover=defaultdict(set)
    for (a,b),targets in full.items():
        for j in targets:
            if span_text(hh[j])not in NOISE:
                cover[b-1].add(j)
    for i,x in enumerate(w):
        for j,h in enumerate(bb):
            if x in REPLACEMENTS and set(REPLACEMENTS[x].split())&h:
                align[j].append((i,i+1,21))
    return full,align,dict(cover)
def normalize(text):
    return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',str(text))).strip().casefold()
def address(text,w,hh,bb,ty,values,full,align):
    # Reinstate short or header-like constants only with a nearby explicit column.
    spans,used=compact(w,values,full)
    short=[]
    raw=re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',text))
    for i,x in enumerate(w):
        if i in used or i==0 or x not in values or x in ('to','of','the','in','be','as','by','an','if','is','or','and'):continue
        if x in LEX:continue
        if not(len(x)==1 or x in BLOCK or (i,i+1)in full):continue
        at=any(b<=i and i-b<5 and set(tags)&set(values[x])for (a,b),tags in full.items())
        upper=len(x)==1 and i<len(raw)and raw[i].isupper()and len(values[x])==1
        if x in ('a','s','i')and not (upper and at and (i==len(w)-1 or w[i+1]in ('and','or','with','where','for','when'))):continue
        if not at and not upper:continue
        if i and w[i-1]in ('is','was','of','as','with','for','in','at','and','are','equals','from','has','had','to')or upper:
            short.append((i,i+1,x));used.add(i)
    return sorted(spans+short),used,len(short)
def parse(table,text):
    hh,bb,types,values=table
    w=words(text);check(0<len(w)<=512,'text')
    f,al,cover=paint(w,hh,bb)
    spans,used,nshort=address(text,w,hh,bb,types,values,f,al)
    events,positions,tokens=panel(w,spans)
    locs=[tuple((i,j,p)for i,j,p in row if all(k not in used for k in range(i,j)))for row in al]
    marks=[role(z)if i not in used else -1 for i,z in enumerate(w)]
    if w[0]in ('where','who','whose','when'):marks[0]=1
    raw=normalize(text)
    bins=[]
    for ix,(i,b,s)in enumerate(spans):
        options=[]
        for j,variants in values[s].items():
            base=max([0]+[power+near(a,z,i,b,False)for a,z,power in locs[j]])
            ambiguity=len(values[s])>1
            stream=()
            if ambiguity:
                stream=tuple(0 if k not in cover else 1 if j in cover[k]else -1 for k in range(i))
            for v in variants.values():
                explicit=len(variants)>1 and normalize(v)in raw
                options.append((48+base+min(24,4*(b-i-1))+min(16,len(s))+int(explicit)*16,j,v,stream))
        bins.append(options)
    profile=[]
    for j,row in enumerate(locs):
        q=[(weight+14-min(17,i),tuple(marks[:i]))for i,b,weight in row]
        common=len(bb[j]&set(map(stem,w)))
        if common:q.append((17+int(35*common/max(1,len(bb[j]))),()))
        profile.append(q)
    return (w,types,events,positions,tokens),profile,bins,nshort
def locate_slots(packed,bank,mode):
    base,profile,bins,nshort=packed
    options=[]
    for choices in bins:
        scored=[]
        for v,j,x,stream in choices:
            val=v+4*delta(stream,bank,mode)
            scored.append((val,j,x))
        options.append(sorted(scored,key=lambda e:(-e[0],e[1],str(e[2]))))
    used=set();conds=[];flags=Counter()
    if nshort:flags['new_literal']+=1
    for index,candidates in sorted(enumerate(options),key=lambda x:-x[1][0][0]):
        ok=[z for z in candidates if z[1]not in used]
        if not ok:flags['overlap']+=1;continue
        val,j,x=ok[0]
        if len(ok)>1 and val-ok[1][0]<12:flags['tie']+=1
        conds.append((index,j,x,val));used.add(j)
    sel=[]
    for j,tests in enumerate(profile):
        if j in used:continue
        value=max([0]+[b+10*delta(seq,bank,mode)for b,seq in tests])
        sel.append((value,j))
    if not sel and conds:
        _,j,_,_=conds.pop();sel.append((0,j));flags['all']+=1
    slots=(sorted(sel,key=lambda e:(-e[0],e[1])),sorted(conds),flags)
    return (*base,slots,slots)
