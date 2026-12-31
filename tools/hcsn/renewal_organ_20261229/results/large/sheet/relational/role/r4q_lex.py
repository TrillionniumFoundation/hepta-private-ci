"""Column and table roles. The shared input contains no reference plans or outputs."""
from collections import Counter,defaultdict
from functools import lru_cache
import re
from sheet_split import check
from rq_slots import words,stem,span_text,NOISE
from rq_control import LEX
from r2q_rank import parse,locate_slots,role
from r3q_schema import MEASURES
from r4q_ir import target,clause
IRREGULAR={
    'people':'person','men':'man','women':'woman','children':'child',
    'cities':'city','countries':'country','indices':'index','companies':'company',
    'classes':'class','addresses':'address','universities':'university','buses':'bus',
    'salaries':'salary','degrees':'degree','statuses':'status','dollars':'dollar'
}
SYNONYM=(
    'student pupil learner','employee worker personnel staff','teacher professor instructor faculty',
    'school university college','city town','country nation','film movie','author writer',
    'singer artist performer musician','track song recording','department dept','department division',
    'venue stadium hall','company corporation firm organization','price cost fee amount',
    'highest greatest maximum largest biggest maximal','smallest lowest minimum least',
    'older younger youngest oldest age','tall height tallest shortest','fastest speed',
    'newest latest earliest year date','population inhabitants','capacity seats',
    'nationality country citizenship','where location address place city','when date year',
    'name title','birth born','birthday birth','manager head supervisor','income pay salary wage',
    'duration length','kilometers distance mileage','model make','score points','player athlete',
    'zipcode zip postal','product item','job position occupation','telephone phone',
    'weight heaviest lightest','category type kind','balance amount','grade gpa',
    'customer client','flight airline','id identifier','breed type','book publication'
)
STOP=NOISE|set('of a an the and to in on from table data all each by or own per information'.split())
GENERIC={'name','title','id','number','count','type','code','year','date','no','time','amount'}
ENTITY={'name','title','first','last','description','person','fullname'}
DIRECT=set('what who whose which show find list display return give provide tell where select report identify retrieve'.split())
BOUND=set('where whose who that with when having if than from in at born after before during under over above below whose like'.split())
VALUE_PREFIX=set('in at from of called named was is equals equal to after before than above below over under on year during has age aged between with older younger since'.split())
LIMIT_WORDS={'top','first','last','limit','best','worst'}
@lru_cache(None)
def root(x):
    return IRREGULAR.get(x,stem(x))
def tokens(s):return tuple(root(x)for x in words(s)if x not in STOP)
def join(seq):return ''.join(seq)
NEIGHBORS=defaultdict(set)
for block in SYNONYM:
    all_words=set(map(root,block.split()))
    for k in all_words:NEIGHBORS[k].update(all_words-{k})
def spans(names,w,r):
    result=[];seen=set()
    for name in names:
        if not name:continue
        key=join(name)
        if not key or key in seen:continue
        seen.add(key)
        for i,x in enumerate(r):
            if x==key:result.append((i,i+1,'named'));continue
            if len(name)>1 and i+len(name)<=len(r)and r[i:i+len(name)]==name:
                result.append((i,i+len(name),'named'))
            elif x in name and (x not in GENERIC or len(name)==1):result.append((i,i+1,'fuzzy'))
            elif len(name)==1 and x in NEIGHBORS[name[0]]:result.append((i,i+1,'alias'))
    return sorted(set(result))
def interval(w,phrase):
    f=tuple(phrase.split())
    return [i for i in range(1+len(w)-len(f))if w[i:i+len(f)]==f]
def positions(w,options):return sorted(set(i for s in options for i in interval(w,s)))
class Graph:
    def __init__(self,db):
        self.db=db;self.s=s=db.info
        self.ts=list(sorted(db.usable))
        self.cs=sorted(c for i in self.ts for c in db.ids[i])
        self.owner={c:target(s,c)for c in self.cs}
        self.tnames={i:(tokens(s['table_names'][i]),tokens(s['table_names_original'][i]))for i in self.ts}
        self.cc={};self.primary=set(s['primary_keys'])
        self.fk={j for j,x in s['foreign_keys']};self.arcs=defaultdict(list)
        for j,h in s['foreign_keys']:
            if j not in self.owner or h not in self.owner:continue
            u,v=self.owner[j],self.owner[h]
            if u==v:continue
            self.arcs[u].append((v,j,h));self.arcs[v].append((u,h,j))
        self.ty={c:s['column_types'][c]for c in self.cs}
        self.fields={c:words(s['column_names'][c][1])for c in self.cs}
        self.facts={}
        for c in self.cs:
            i=self.owner[c]
            name=tokens(s['column_names'][c][1]);source=tokens(s['column_names_original'][c][1])
            bare=tuple(x for x in name if x not in self.tnames[i][0])
            self.cc[c]=(name,source,bare)
            ns=set(name)
            flags=[]
            if self.ty[c]=='number':flags.append('numeric')
            if c in self.primary:flags.append('primary')
            if c in self.fk:flags.append('foreign')
            if ns&{'id','identifier'}or any(x.endswith('id')and x!='paid'for x in name):flags.append('id')
            if ns&ENTITY:flags.append('entity')
            if ns&MEASURES:flags.append('measure')
            if ns<=GENERIC:flags.append('generic')
            self.facts[c]=tuple(flags)
        hh=[words(x)for t,x in s['column_names']];bb=[set(map(stem,h))-NOISE for h in hh]
        types=['real'if x=='number'else'text'for x in s['column_types']]
        values=defaultdict(dict)
        for i in self.ts:
            body,ids,n,large=db.read(db.k,i)
            for row in body['rows']:
                for j,x in enumerate(row):
                    if not x and x!=0:continue
                    if type(x)is float and x.is_integer():x=int(x)
                    key=span_text(words(x))
                    if not key or len(key)>128:continue
                    values[key].setdefault(ids[j],{}).setdefault(str(x).casefold(),x)
        self.view=(hh,bb,types,values)
    def paths(self,u,v,maxlen=3):
        def walk(here,seen,pairs):
            if here==v:
                yield tuple(pairs);return
            if len(pairs)>=maxlen:return
            for i,c,d in self.arcs[here]:
                if i not in seen:yield from walk(i,seen|{i},pairs+[(c,d)])
        yield from walk(u,{u},[])
class Input:
    def __init__(self,graph,text):
        self.graph=g=graph;self.text=text;self.w=w=words(text);self.r=r=tuple(map(root,w))
        self.table={i:spans(g.tnames[i],w,r)for i in g.ts}
        self.column={j:spans(g.cc[j],w,r)for j in g.cs}
        self.data=parse(g.view,text)
        (_,_,ev,at,pos),pro,choices,misc=self.data
        self.ground={}
        bounds=pos+[len(w)]
        for ix,marker in enumerate(at):
            start,end=pos[marker],bounds[marker+1]
            if end==start+1 and (w[start]in STOP|DIRECT|BOUND|{'many','total','number','all','most','least','top','for'}):continue
            if start and w[start-1]in LIMIT_WORDS and w[start].isdigit():continue
            self.ground[start]=(end,choices[ix],marker)
        self.inside=set(z for i,(end,ch,m)in self.ground.items()for z in range(i,end))
        self.group=positions(w,['for each','each','every','per','group by','grouped by'])
        self.count=positions(w,['how many','number of','count','counts','quantity of'])
        self.order=positions(w,['order by','ordered by','sort by','sorted by','alphabetically','alphabetical','ascending','descending','arranged by','in order'])
        self.distinct=bool(set(w)&{'distinct','different','unique'})
        self.limit=[int(w[i])for i in range(1,len(w))if w[i-1]in ('top','first','last')and w[i].isdecimal()and 0<int(w[i])<=1000]
        self.edge={i:min([s for s,e,k in self.table[i]if k=='named']or [1000])for i in g.ts}
        self.explicit={i for i in g.ts if self.edge[i]<1000}
def delta(bank,w,i,mode):
    seq=[role(z)for z in w[max(0,i-10):i]]
    tag=bank.decide(seq,0,mode)
    return (None,'local_role','remote_role')[tag]
def relationship(w,i,head,mode):
    prev=w[max(0,i-5):i];s=' '+' '.join(prev)+' '
    if ' at least 'in s or ' no less than 'in s:return 5
    if ' at most 'in s or ' no more than 'in s:return 6
    if ' not equal 'in s or ' not 'in s:return 7
    seq=[]
    for x in prev:
        tag=1 if LEX.get(x)in (2,5)or x in ('after','older','later','higher','exceeding')else -1 if LEX.get(x)in (3,6)or x in ('before','younger','earlier','lower')else 0
        seq.append(tag)
    return (2,3,4)[head.bank.decide(seq,0,mode)]
