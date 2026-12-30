"""Bilingual input to dates. No expected output enters this module."""
import os,sys,re,json,unicodedata
from pathlib import Path
from datetime import date,timedelta
from collections import Counter
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
sys.path.insert(0,str(ROOT.parent/'dialogue_date'))
import clock as C
from clock import guard
os.environ['LOOP_FIELD_BACKEND']='c'
from loop_field import Interval,Network
from loop_field.weights import COUNT
F=json.loads((ROOT/'FIELD.json').read_bytes())
HEADS=['loop','dp','longest','single','absolute','relative','fixed_pair','anchor']
AZ=r'(?<![A-Za-z0-9])'
ZA=r'(?![A-Za-z0-9])'
MONTH={w.lower():i for i,w in enumerate(C.MONTH,1)}
MONTH.update({k[:3]:v for k,v in list(MONTH.items())})
MONTH['sept']=9
EN_NUM='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
EN_ORD='nil first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth'.split()
HAN='零一二三四五六七八九'
H='[0-9一二三四五六七八九十零〇两]+'
def num(s):
    if s in EN_NUM:return EN_NUM.index(s)
    if s in EN_ORD:return EN_ORD.index(s)
    s=re.sub(r'(?<=[0-9])(?:st|nd|rd|th)$','',s)
    if s.isdigit():return int(s)
    s=s.replace('两','二').replace('〇','零')
    if '十' in s:
        a,b=s.split('十',1)
        return (num(a) if a else 1)*10+(num(b) if b else 0)
    return int(''.join(str(HAN.index(t)) for t in s))
def rawdate(y,m,d):
    if not C.LOW<=y<=C.HIGH:return None
    try:t=date(y,m,d)
    except ValueError:return None
    guard(C.cells(C.ordinal((y,m,d)))==(y,m,d))
    return t
def interval(m,d,y,ref):
    if y is not None:
        if y<100:y+=2000 if y<=29 else 1900
        val=rawdate(y,m,d)
        return (val,val) if val else None
    if ref is None:return None
    candidate=[rawdate(k,m,d) for k in range(ref.year-8,ref.year+9)]
    a=[z for z in candidate if z and z<ref]
    b=[z for z in candidate if z and z>=ref]
    return (max(a),min(b)) if a and b else None
def move(ref,k,unit='day'):
    if ref is None or abs(k)>2500:return None
    x=(ref.year,ref.month,ref.day)
    if unit in ('day','week'):
        refval=ref+timedelta(days=k*(7 if unit=='week' else 1))
        if not C.LOW<=refval.year<=C.HIGH:return None
        val=date(*C.decode(x,k,unit))
    else:
        i,r=divmod(ref.month-1+(k if unit=='month' else 12*k),12)
        if not C.LOW<=ref.year+i<=C.HIGH:return None
        y,m,_=C.decode(x,k,unit)
        # Application arithmetic clamps the day at the destination month boundary.
        d=min(ref.day,C.DAY[m-1]+(C.leap(y) if m==2 else 0))
        val=date(y,m,d)
        probe=ref.day
        while True:
            try:refval=date(ref.year+i,1+r,probe);break
            except ValueError:probe-=1
    guard(val==refval)
    return val
def equal(t):return (t,t) if t else None
def weekday(ref,target,prefix):
    if not ref:return None
    k=target-C.ordinal((ref.year,ref.month,ref.day))%7
    if prefix in F['prefix']:return equal(move(ref,k+7*F['prefix'][prefix],'day'))
    # Current day or next occurrence is the forward alternative.
    return move(ref,k if k<0 else k-7),move(ref,k if k>=0 else k+7)
def getref(s):
    if not isinstance(s,str):return None
    try:return date.fromisoformat(s[:10])
    except ValueError:return None
def candidates(lang,text,when):
    s=''.join(unicodedata.normalize('NFKC',c).lower() if len(unicodedata.normalize('NFKC',c).lower())==1 else c for c in text)
    ref=getref(when)
    en=lang=='English'
    pool={}
    def add(r,kind,pair,undated=False):
        if not pair or not all(pair):return
        a,b=r.span()
        w=F['weights'][kind]
        edge=(Interval(a,b,w),tuple(k.isoformat() for k in pair),kind,undated)
        if (a,b) not in pool or pool[a,b][0].weight<w:pool[a,b]=edge
    for r in re.finditer(r'(?<![0-9])([0-9]{4})([-/.])([0-9]{1,2})\2([0-9]{1,2})(?![0-9])',s):
        y,_,m,d=r.groups()
        add(r,'ymd',interval(int(m),int(d),int(y),ref))
    for r in re.finditer(r'(?<![0-9/.-])([0-9]{1,2})([-/.])([0-9]{1,2})(?:\2([0-9]{4}|[0-9]{2}))?(?![0-9])',s):
        m,_,d,y=r.groups()
        add(r,'md' if not y else 'ymd',interval(int(m),int(d),int(y) if y else None,ref),not y)
    for marker,delta in F['relative'].items():
        if en!=marker.isascii():continue
        for r in re.finditer(AZ+re.escape(marker)+ZA if en else marker,s):add(r,'anchor',equal(move(ref,delta)),True)
    if en:
        month='('+'|'.join(sorted(MONTH,key=lambda x:-len(x)))+r')\.?'
        day=r'([0-9]{1,2}(?:st|nd|rd|th)?|'+'|'.join(EN_ORD[1:])+r')'
        year=r'(?:,? +([0-9]{4}|[0-9]{2}))?'
        for order,expr in enumerate((month+r' +(?:the +)?'+day+year,day+r' +(?:of +)?'+month+year)):
            for r in re.finditer(AZ+expr+ZA,s):
                a,b,y=r.groups()
                m,d=(b,a) if order else (a,b)
                add(r,'ymd' if y else 'named',interval(MONTH[m],num(d),int(y) if y else None,ref),not y)
        for r in re.finditer(AZ+r'(?:(this|next|last) +)?('+'|'.join(F['days'])+r')'+ZA,s):
            pre,day=r.groups()
            add(r,'relative_week' if pre else 'weekday',weekday(ref,F['days'].index(day),pre),True)
        number=r'([0-9]{1,3}|an?|'+'|'.join(EN_NUM)+')'
        unit=r' +(day|week|month|year)s?'
        for pat in (r'in +'+number+unit,number+unit+r' +(ago|later|from now|after today|before today)'):
            for r in re.finditer(AZ+pat+ZA,s):
                val,u,*direction=r.groups()
                d=1 if val in ('a','an') else num(val)
                if direction and direction[0] in ('ago','before today'):d=-d
                add(r,'offset',equal(move(ref,d,u)),True)
    else:
        for r in re.finditer('(?:('+H+')年)?('+H+')月('+H+')[号日]?',s):
            y,m,d=r.groups()
            add(r,'ymd' if y else 'named',interval(num(m),num(d),num(y) if y else None,ref),not y)
        for r in re.finditer(r'([这本上下])?个?(?:星期|周|礼拜)([一二三四五六日天1-7])',s):
            pre,t=r.groups()
            add(r,'relative_week' if pre else 'weekday',weekday(ref,6 if t in '天日' else num(t)-1,pre),True)
        for r in re.finditer('('+H+')(?:个)?(天|日|周|星期|月|年)(?:以|之)?([前后])',s):
            v,u,d=r.groups()
            unit={'天':'day','日':'day','周':'week','星期':'week','月':'month','年':'year'}[u]
            add(r,'offset',equal(move(ref,num(v)*(1 if d=='后' else -1),unit)),True)
    return sorted(pool.values(),key=lambda x:(x[0].right,x[0].left))

def dp(n,edges):
    # Independent recurrence, first skip or candidate wins ties.
    best=[(1,())]
    for j in range(1,n+1):
        val,path=best[-1]
        for k,(e,*_) in enumerate(edges):
            if e.right!=j:continue
            score=best[e.left][0]+COUNT*(e.right-e.left+e.weight-9)-1
            if score>val:val,path=score,best[e.left][1]+(k,)
        best.append((val,path))
    return best[-1][1]
def greedy(pool):
    used=set()
    chosen=[]
    for i in sorted(range(len(pool)),key=lambda i:(pool[i][0].left-pool[i][0].right,-pool[i][0].weight,pool[i][0].left)):
        e=pool[i][0]
        bits=set(range(e.left,e.right))
        if bits.isdisjoint(used):used.update(bits);chosen.append(i)
    return sorted(chosen)
@lru_cache(1)
def neural():return Network()

def infer(lang,text,when):
    n=len(text)
    if n>F['limit']:return {k:[] for k in HEADS},-1
    edges=candidates(lang,text,when)
    ids=neural().ids(n,[e[0] for e in edges]) if edges else ()
    base=dp(n,edges)
    guard(base==ids)
    def offset(pos):return len(text[:pos].encode('utf-16-le'))//2
    def extract(keys,group=edges,single=False):
        out=[]
        for k in keys:
            x,(a,b),kind,relative=group[k]
            out.append([offset(x.left),offset(x.right)-offset(x.left),b if single else a,b])
        return out
    out=dict(loop=extract(ids),dp=extract(base),longest=extract(greedy(edges)),single=extract(ids,single=True))
    for name,items in [('absolute',[e for e in edges if not e[-1]]),
                       ('relative',[e for e in edges if e[-1]]),
                       ('fixed_pair',[e for e in edges if e[1][0]==e[1][1]]),
                       ('anchor',[e for e in edges if e[2]=='anchor'])]:
        out[name]=extract(dp(n,items),items)
    return out,len(edges)
