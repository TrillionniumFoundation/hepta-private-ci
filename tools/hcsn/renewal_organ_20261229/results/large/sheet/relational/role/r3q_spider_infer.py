"""Cross-source adapter. No SQL field, table annotation or result is consumed."""
from functools import lru_cache
from collections import Counter,defaultdict
from r3q_schema import schema,organize,column_info,back,IDENT
from r3q_policy import proposal,ARMS as PARENT
from rq_slots import words,stem,span_text,NOISE
from sheet_split import check
ALT=('erase','back','ewma','expiry')
ARMS=('column','star','retained','manual','typed')+ALT
class Alternate:
    def __init__(self,head,mode):self.head=head;self.mode=mode;self.bank=self
    def decide(self,x,role,policy):return self.head.bank.decide(x,role,self.mode)
    def run(self,events,mode):return self.head.run(events,self.mode)
COMMON={'id','name','number','code','count','type','time','date','year'}
TABLE_FILL={'the','a','and','in','table','of','data'}
LHS={'over','under','above','below','than','after','before','exceeding','greater','less','more','older','younger',
     'between','birth','born','from','equal','equals','in','is','was','exactly'}
def roots(s):
    return set(map(stem,words(s)))-TABLE_FILL
def choose(table,alternate,view,w):
    # All tables compete. Bare ID/name matches are intentionally cheap.
    lex=set(map(stem,w))
    exact=full=0
    for key in (roots(table),roots(alternate)):
        full=max(full,int(12*len(lex&key)/max(1,len(key))))
        exact=max(exact,int(bool(key)and key<=lex))
    strong=weak=0
    for h in view[1]:
        if h and h<=lex:
            if h-COMMON:strong+=1
            else:weak+=1
    literals=set()
    for i in range(len(w)):
        s=''
        for j in range(i,min(len(w),i+8)):
            s+=w[j]
            if s in view[3]and len(s)>2 and not s.isdigit()and s not in NOISE|TABLE_FILL:
                literals.add(s)
    return 26*exact+full+15*min(4,strong)+4*min(3,weak)+13*min(3,len(literals))
def extend(view,w):
    # A bounded augmentation for numeric constants absent from the table.
    hh,bb,ty,values=view
    ext=defaultdict(dict,values)
    for i,x in enumerate(w):
        if not x.isdecimal()or not 1<=len(x)<=7 or x in ext:continue
        before=set(w[max(0,i-8):i])
        if not before&LHS:continue
        scored=[]
        for j,b in enumerate(bb):
            if ty[j]!='real':continue
            match=len(b&set(map(stem,before)))
            if 'age'in b and before&{'older','younger','old'}:match+=2
            if match:scored.append((match,j))
        if scored:
            score=max(a for a,j in scored)
            ext[x]={j:{x:int(x)}for a,j in scored if a==score}
    return hh,bb,ty,ext
def aggregate(w,q):
    if not q:return None
    j,a,c=q
    s=' '+' '.join(w)+' '
    # Surface forms only. No table-specific names or output constants.
    if (' how many 'in s or ' number of 'in s or 'count'in w)and not set(w)&{'sum','average','mean','max','minimum','maximum','min'}:
        return [j,3,c]
    return q
def export(prop,order,bad,table,ids,star):
    q=back(prop,order,bad)
    if not q:return None
    j,a,c=q
    return [table,0 if star and a==3 else ids[j],a,sorted([ids[x],op,v]for x,op,v in c)]
class Select:
    def __init__(self,source,head,child,switch):
        self.s=source;self.model=(head,child,switch)
        self.stats=Counter()
        @lru_cache(None)
        def read(k,i):
            v,ids,n,large=source.read(k,i)
            self.stats.update(tables=1,rows=n,schema_only=large)
            return v,ids,column_info(v)
        self.read=read
        self.lex=lru_cache(128)(lambda k,i,r:schema(read(k,i)[0],r))
        self.memo=lru_cache(30000)(self.answer)
    def answer(self,k,text):
        source=self.s.schema[k]
        names=source['table_names'];raw=source['table_names_original']
        w=words(text)
        opts=[]
        for i,name in enumerate(names):
            view,ids,info=self.read(k,i)
            lexical=self.lex(k,i,tuple(range(len(ids))))
            score=choose(name,raw[i],lexical,w)
            opts.append((-score,raw[i].casefold(),i))
        _,_,i=min(opts)
        v,ids,info=self.read(k,i)
        order,bad=organize(v,info,text)
        original=self.lex(k,i,order)
        augmented=extend(original,w)
        prior=dict(zip(PARENT,proposal(original,text,*self.model),strict=True))
        extra=dict(zip(PARENT,proposal(augmented,text,*self.model),strict=True))if augmented!=original else prior
        head,child,switch=self.model
        options=dict(column=prior['base'],star=prior['base'],retained=prior['retained'],manual=prior['manual'],
                     typed=aggregate(w,extra['retained']))
        for mode in ALT:
            p=proposal(augmented,text,Alternate(head,mode),child,switch)
            options[mode]=aggregate(w,p[PARENT.index('retained')])
        return {a:export(options[a],order,bad,i,ids,a!='column')for a in ARMS}
