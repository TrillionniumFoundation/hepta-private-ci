"""Map one unstructured prompt to quantities and a sequence of typed events.
All inputs here are plain English strings. No answer or arithmetic evaluation."""
import re
from dataclasses import dataclass
from collections import Counter
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'story_math'),str(D.parent)]
from roles import singular

def has(s,p):return re.search(r'\b(?:'+p+r')\b',s) is not None
def norm(s):
    s=s.lower().replace('’',"'").replace('−','-')
    s=re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))','',s)
    s=re.sub(r'(\d+)\.0+\b',r'\1',s)
    s=re.sub(r'(?<!\d)\.(?=\d)','0.',s)
    s=re.sub(r'\$\s+','$',s)
    return ' '.join(s.split())
def split(s):
    m=list(re.finditer(r'\b(how (?:many|much|long|far|old|high|wide|tall|heavy|fast)|what(?:\b|\x27s)|find the|calculate the|which|determine the)\b',s))
    if m:return s[:m[-1].start()].strip(),s[m[-1].start():].strip()
    items=re.split(r'(?<!\d)[.!?]\s+|(?<=\d)[.!?]\s+(?!\d)',s)
    return (' '.join(items[:-1]),items[-1]) if len(items)>1 else (s,'')
SMALL='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
NUMS={s:str(i) for i,s in enumerate(SMALL)}
NUMS.update({s:str(10*i) for i,s in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split(),2)})
WORD='|'.join(NUMS)
DIG=r'\d+(?:\.\d+)?'
TOKEN=re.compile(DIG+r'|[a-z]+|[^\s]')
STOP=set('a an the to for in and of on at if this his her by as is he she was that will it then were all but now many cost more each less left has are from went long total per than their back did same every just out they after into before other still or later number have'.split())
GROUP='bag box case carton crate can bunch row package pack packet group shelf container team table line class set stack bus basket tray week day hour minute trip round dozen pair'.split()
DROP='gave|give|gives|giving|sold|sell|sells|spent|spend|eats|eaten|ate|lost|loses|used|uses|ran out|died|flew away|taken|take away|took away|dropped|sent|left behind|removed|broke|gave away|put back|left the|went away|donated|decreased|threw away|shared|handed'
GAIN='got|receive|received|added|gain|gained|found|joined|picked|picked up|bought|came|more|brought|earned|saved|collected|increased|won|grew'
RATE='each|every|per|everyday|times as|at the rate|apiece|a piece|equal number|same number|groups of|sets of|rows of'
EVEN='evenly|equally|split|shared equally|divide|divides|divided|same amount|same size|equal groups|into groups'
TOTAL='altogether|in all|together|total|combined|in both|sum|all together'
LEFT='left|remain|remaining|still|yet|rest|need|leftover|have now|are there now|does .* now|how many more .* need'
START='start|first|initially|beginning|originally|before|to begin|to start'
COMP='difference|more .* than|less .* than|fewer .* than|more than|less than|fewer than|longer|taller|farther|older|younger|shorter|greater|heavier|larger|smaller'
MOVE='give|sell|lose|take|take away|buy|eat|use|spend|gain|get|receive|collect|pick|add|join|cost|pay|leave|fly|come|bring|find|purchase'
HARD='percent|ratio|fraction|square|rectangle|triangle|circle|perimeter|area|circumference|remainder|least|greatest|half|third|quarter|twice|double|triple|round up|round down|discount|tax|average|speed|minimum|maximum|odd|even number|consecutive|product of|digits|gcd|lcm|negative|divisible|dozen|times more'
def words(s):return [singular(x) for x in re.findall('[a-z]+',s) if x not in STOP]
@dataclass(frozen=True)
class Qty:
    value:str
    before:str
    after:str
    content:tuple
    currency:bool
def quantities(s):
    t=TOKEN.findall(s)
    native=[i for i,w in enumerate(t) if w[0].isdigit()]
    ids=list(native)
    named=[i for i,w in enumerate(t) if w in NUMS and (w!='one' or len(native)<2)]
    if len(native)<2:
        for i in named:
            if i+1<len(t) and t[i+1] in ('of','day','morning','afternoon','time','night','another','year') and t[i]=='one':continue
            if t[i]=='one' and i>0 and t[i-1] in ['each','for','every','in','per']:continue
            if i>0 and t[i-1] in NUMS or i+1<len(t) and t[i+1] in NUMS:return []
            ids.append(i)
    ids.sort()
    out=[]
    for k,i in enumerate(ids):
        val=NUMS.get(t[i],t[i])
        if len(val)>20:return []
        val=(val.lstrip('0') or '0')
        if val.startswith('.'):val='0'+val
        if '.' in val:val=val.rstrip('0').rstrip('.') or '0'
        before=t[(ids[k-1]+1 if k else 0):i]
        after=t[i+1:ids[k+1] if k+1<len(ids) else len(t)]
        b=' '.join(before[-16:]);a=' '.join(after[:12])
        local=re.split(r'\b(?:if|when|and|but|are|with|for|from|at|to|in|of|on|how|what|each|every|per|while|that|was|were)\b|[.?!,;]',a)[0]
        out.append(Qty(val,b,a,tuple(words(local)[:4]),bool(i and t[i-1]=='$')))
    return out
@dataclass(frozen=True)
class Plan:
    values:tuple
    # Each stage points into values followed by preceding stage results.
    events:tuple
    name:str
def no(reason):return Plan((),(),reason)
def kind(q):
    if has(q,'how many times|how much per|each|per|every|equally|evenly|cost of one|for one|one of|a piece|apiece'):return 4
    if has(q,'need|how many more .* to|how many more .* before'):return 2
    if has(q,COMP):return 3
    if has(q,START):return 5
    if has(q,TOTAL):return 1
    if has(q,LEFT+'|now'):return 2
    if has(q,MOVE):return 6
    return 0
def structure(raw):
    s=norm(raw);b,q=split(s)
    if not q:return no('question')
    if has(s,HARD) or re.search(r'[%/:]|-\s*\d|\d\s*-\s*\d',s):return no('out_of_scope')
    v=quantities(s)
    if len(v)<2 or len(v)>6:return no('arity')
    n=len(v);k=kind(q)
    unit=has(b,RATE)
    divide=has(b,EVEN)
    loss=has(b,DROP);gain=has(b,GAIN)
    together=has(b,TOTAL)
    final=has(b,'left|remaining|now|finally|rest|still|ended up')
    unknown=has(b,'some|several|a few|certain number|unknown')
    markers=words(q)
    matched=[bool(set(x.content)&set(markers)) for x in v]
    same=bool(set.intersection(*(set(x.content) for x in v)))
    price=sum(x.currency for x in v)
    amounts=tuple(x.value for x in v)
    # flags denote matched nouns, a potentially unknown starting stock, implicit
    # mixed units or character roles, and a dependency on earlier reductions.
    def col(ask,doubt=False,composed=False):
        return ask+8*int(same or sum(matched)>=2)+16*int(unknown)+32*int(doubt)+64*int(composed)
    def one(row,ask,x=0,y=1,doubt=False,label='pair'):
        return Plan(amounts,((row,col(ask,doubt),x,y),),label)
    def fold(indices,ask,flag=False):
        plan=[];z=indices[0]
        for y in indices[1:]:
            plan.append((0,col(ask,flag,True),z,y));z=n+len(plan)-1
        return plan,z
    if n>2:
        # An outgoing stock can have several disjoint destinations.
        if not unit and not divide and (loss or together) and k in (2,0) and not gain and n<=4:
            if k==2 and (loss or together):
                plan,y=fold(list(range(1,n)),1)
                return Plan(amounts,tuple(plan+[(1,col(k,False,True),0,y)]),'outgoing')
        if n==3 and k==1 and has(v[2].after+' '+v[2].before.split(' . ')[-1],'each|per|a piece|apiece') and not loss:
            if same or set(v[0].content)&set(v[1].content) or v[2].currency:
                return Plan(amounts,((0,col(1,False,True),0,1),(6,col(k,False,True),3,2)),'repeat_sum')
        if n==4 and k==1 and price==2 and v[0].currency!=v[1].currency and v[2].currency!=v[3].currency and unit:
            return Plan(amounts,((6,col(1,False,True),0,1),(6,col(1,False,True),2,3),
                    (0,col(k,False,True),4,5)),'paired_costs')
        if not unit and not divide and k==1 and not loss and not together and not has(b,'than|times|gave back|rest'):
            plan,_=fold(list(range(n)),k,not(same or price==n or sum(matched)==n))
            return Plan(amounts,tuple(plan),'many')
        if sum(matched)==2 and not unit and not divide and k in (1,3):
            x,y=[i for i,t in enumerate(matched) if t]
            return one(0,k,x,y,False,'selected')
        return no('multiple')
    if k==3 and not has(q,'times'):
        return one(0,k,doubt=has(b,'more than|fewer than|less than') or unit or divide)
    if has(q,'how many times'):return one(7,4)
    if unit or divide or k==4:
        # Distinguish the number of groups, group size, and the full collection.
        first=set(v[0].content);second=set(v[1].content)
        groups=set(GROUP)
        count_q=set(markers[:3]) & groups
        qty_groups=bool((first|second)&groups)
        query_rate=bool(count_q and not count_q&set.union(first,second))
        group_mentioned=has(b,'packs of|rows of|groups of|sets of|bags of|boxes of')
        if divide and not unit:return one(7,k,doubt=k==1)
        if k==4:
            return one(7,k,doubt=unit and not divide and not qty_groups and not price)
        if query_rate and k!=1 or has(q,'how long|how many .* can .* make|how many .* does .* need'):
            return one(7,7,doubt=not unit and not divide)
        if price==1 and has(q,'how much|cost|pay|money|spend'):
            return one(6,k,doubt=not unit)
        if divide:return one(7,k,doubt=k==1)
        if count_q and qty_groups and not count_q&set.intersection(first,second):
            return one(6,k,doubt=k!=1)
        return one(6,k,doubt=not (k==1 or qty_groups or group_mentioned))
    if together:return one(3,k,doubt=k==1 or loss and gain)
    if final and (unknown or k in (5,6,0)):
        return one(4 if loss else 5,k,doubt=not(loss or gain) or loss and gain)
    if loss and gain:return one(8,k,doubt=k not in (1,2))
    if loss:return one(1,k,doubt=k in (0,6) and not (same or unknown))
    if gain:return one(2,k,doubt=has(b,'more than|less than|fewer than') or k in (0,6) and not same)
    if has(b,'more than|less than|fewer than'):return one(9,k,doubt=True)
    if price==1:return one(10,k)
    return one(0,k,doubt=not same and k not in (1,3))
