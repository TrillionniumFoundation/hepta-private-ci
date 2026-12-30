"""A fixed integer location generator and a separate persistence readout.
Only English participant names and visible sentences are read. No learned
weights, train file or model answers are loaded. Python stdlib.
"""
import re
from typing import NamedTuple

# Larger price wins. Family order is an ablation, not an online update.
STAGES=('role','noun','peer','join','direction','morph')
PRIMARY={'in':28,'inside':29,'within':29,'into':32,'onto':31,'on':27,'at':26,'to':25}
OTHER={'through':19,'across':18,'above':22,'below':22,'under':25,'over':19,
 'underneath':25,'around':19,'along':18,'against':18,'behind':23,'beside':24,
 'by':12,'near':25,'between':22,'outside':24,'toward':18,'towards':18,
 'from':14,'throughout':19,'beyond':20,'off':14,'among':20,'beneath':25,'upon':24,
 'inside of':26,'past':15,'up':14,'down':14,'via':15,'underwater':15,'out':14}
SPATIAL=set('top bottom middle end side edge center centre surface base part interior exterior back front corner left right inside outside beneath upper lower east west north south ground underground upward downward here there below above overhead nearby outdoors indoors'.split())
DET=set('a an the this that these those my their its his her your our another some each every any all many more most other several both such'.split())
ADJ=set('big small hot cold old new tiny wet dry large larger smaller high lower upper deep highest lowest light heavy long short red blue white black green yellow dark open closed empty different same warm cool outer inner next local nearby little'.split())
LINK=set('and or plus'.split())
PAUSE=set('.,;:!?()')
STOP=set('be am is are was were been being do does did can could has have had will would may might must should would then it itself they them themselves he she we us you i there here where which who how why when that as if after before until now once so with because for since while by like not yet also well finally again but still than thus meanwhile no just very too part each become most first get being other another only'.split())
VERB=set('move travel go stay rest sit rise fall lie drop reach leave appear lose use return remove destroy create make become change disappear evaporate flow run pass come form start stop turn go fill hold remain contain enter cause grow break spread transfer send push carry wash take release bring play cover gather reduce fade drain push pull end mix carry add produce collect hit reach lose accumulate bind transport happen develop keep help give arrive lift collect flow gather build happen cool die pour produce place absorb'.split())
VERB|=set('went seen held made built put sat risen grew flown came gave saw gone left taken brought became went falls reaches begins stops found rises done blown gives gets moves enters'.split())
KILL=set('disappear disappears disappeared gone removed destroyed consumed vanish vanishes lost erased discarded dies died'.split())
TRANS=set('turn turns turned change changes changed transform transforms transformed convert converts converted becomes become became'.split())
ENTER=set('enters enter entered reaches reach reached fills fill filled penetrates occupies occupied'.split())
HOLD=set('contains contain holds hold held receives stores collects'.split())
PL={'feet':'foot','teeth':'tooth','leaves':'leaf','shelves':'shelf','halves':'half','children':'child',
    'bodies':'body','mice':'mouse','knives':'knife','people':'person','boxes':'box','cities':'city'}
SING={v:k for k,v in PL.items()}
IMMUTABLE=set('gas mass glass grass class surface process nucleus species series air water dust sand heat space earth ground soil snow rain light sunlight sunlight oxygen wind ice smoke moisture furniture ground equipment mud food'.split())
TOKEN=re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*|[.,;:!?()]")
def norm(s):return ' '.join(s.casefold().split())
def words(s):return tuple(TOKEN.findall(norm(s)))
def singular(x):
    if x in PL:return PL[x]
    if x in IMMUTABLE or len(x)<4:return x
    if x.endswith('ies'):return x[:-3]+'y'
    if x.endswith(('ches','shes','sses','xes','zes','oes')):return x[:-2]
    if x.endswith('s')and not x.endswith(('ss','us','is','ous','ness')):return x[:-1]
    return x
def sibling(x):
    if x in SING:return SING[x]
    if x in IMMUTABLE or len(x)<2 or not x.isalpha():return None
    sg=singular(x)
    if sg!=x:return sg
    if x.endswith('y') and x[-2]not in 'aeiou':return x[:-1]+'ies'
    return x+('es'if x.endswith(('x','z','ch','sh','s'))else 's')
def verb(x):
    if x in VERB or x in KILL or x in TRANS or x in ENTER or x in HOLD:return True
    if singular(x)in VERB:return True
    return any(x.endswith(end)and(x[:-len(end)]in VERB or x[:-len(end)]+'e'in VERB)
               for end in ('ed','ing','es'))
def stem(a):return tuple(map(singular,a))
def noun_alias(n):
    return tuple(sorted({stem(words(v))for v in n.split(';')if words(v)},key=lambda x:(-len(x),x)))
def cut(x):
    return x in PAUSE or x in LINK or x in STOP or x in PRIMARY or x in OTHER or x=='of' or verb(x)
def mentions(t,names):
    sg=stem(t)
    return tuple(tuple((i,i+len(a))for i in range(len(t))for a in aliases if sg[i:i+len(a)]==a) for aliases in names)
class Candidate(NamedTuple):
    text:str
    source:int    # sentence number, 1..T
    start:int
    end:int       # exclusive
    role:str
    origin:str
    level:int
    prior:int
class Pick(NamedTuple):
    value:str
    price:int
    source:int
    start:int
    end:int
    role:str
    origin:str

def generate(t,src,hits):
    """Construct all candidates. No state, truth or score is an input."""
    n=len(t);ans={}
    def put(a,b,role,origin,L,p,v=None):
        if a>=b or b>n or b-a>9:return
        x=v if v is not None else ' '.join(t[a:b])
        if not x or not any(i.isalpha()for i in x)or x in DET or x in LINK:return
        key=(a,b,x,role,L)
        c=Candidate(x,src,a,b,role,origin,L,p)
        if key not in ans or p>ans[key].prior:ans[key]=c
    def skip(j):
        while j<n and(t[j]in DET or t[j]in ('very','far','only','deeply')):j+=1
        return j
    def stop(a):
        b=a
        while b<min(n,a+5)and not cut(t[b])and t[b]not in DET:b+=1
        return b
    def phrase(a,b,role,origin,L,p):
        if a>=b:return
        put(a,b,role,origin,L,p+6-max(0,b-a-3))
        k=a
        while k+1<b and t[k]in ADJ:k+=1
        if k!=a:put(k,b,role,'without_modifier',max(1,L),p+7)
        for i in range(a,b):
            put(i,b,role,'head',max(L,1),p+3-(i-a))
            put(a,i+1,role,'left_boundary',max(L,1),p-(b-i-1))
            put(i,i+1,role,'noun',max(L,1),p-6)
        if a and t[a-1]in ('a','an','the'):put(a-1,b,role,'article',max(L,1),p-3)
    for j,x in enumerate(t):
        if x in PRIMARY or x in OTHER or x in ENTER:
            a=skip(j+1)
            if a<n and t[a]=='of'and x in ('inside','outside','out','off'):a=skip(a+1)
            b=stop(a)
            p=PRIMARY.get(x,OTHER.get(x,22))
            if x in ('to','into') and j and t[j-1]in TRANS:p-=18
            if a>=b:continue
            phrase(a,b,x,'prep',0,p)
            # Conjunction licenses a second object, optionally with its own preposition.
            right=b
            for _ in range(3):
                if right>=n or t[right]not in LINK|{','}:break
                k=right+1
                if k<n and t[k]in LINK:k+=1
                role=x
                if k<n and t[k]in PRIMARY:role=t[k];k+=1
                k=skip(k);e=stop(k)
                if k>=e:break
                phrase(k,e,role,'coordinate',3,p-2)
                put(a,e,x,'joined',3,p-4)
                if b==right:put(a,e,x,'joined_clean',3,p-5,' '.join((*t[a:b],'and',*t[k:e])))
                right=e
        # Soft noun island. It has a low price and cannot by itself fill a slot.
        if not cut(x)and x not in DET and (not j or cut(t[j-1])or t[j-1]in DET):
            phrase(j,stop(j),'island','boundary',1,0)
        if x=='of'and j:
            a=skip(j+1);b=stop(a);h=j-1
            if a>=b:continue
            d=t[h]in SPATIAL
            p=22 if d else 9
            phrase(a,b,'of','complement',4,p)
            put(h,b,'part','part_phrase',4,p-1)
            put(h,b,'part','part_clean',4,p-2,' '.join((t[h],'of',*t[a:b])))
            if h and t[h-1]=='the':put(h-1,b,'part','part_article',4,p-5)
        if x in SPATIAL:
            put(j,j+1,'direction','direction',4,9)
            if j and (t[j-1]in PRIMARY or t[j-1]in OTHER):
                put(j-1,j+1,'direction','direction_pair',4,6)
    for H in hits:
        for a,b in H:
            price=20 if b<n and t[b]in HOLD else 3
            put(a,b,'entity','entity',2,price)
            if a and t[a-1]in PRIMARY:put(a,b,t[a-1],'entity_target',2,PRIMARY[t[a-1]]+6)
    # Low-cost spelling options at the head, without a table of label strings.
    for c in list(ans.values()):
        chunks=c.text.split();last=chunks[-1]
        q=sibling(last)
        if q:
            loss=-3 if singular(last)!=last else 8
            put(c.start,c.end,c.role,'inflected',5,c.prior-loss,' '.join([*chunks[:-1],q]))
        if '-'in last:put(c.start,c.end,c.role,'hyphen',5,c.prior-6,c.text.replace('-',' '))
    return tuple(sorted(ans.values(),key=lambda x:(x.start,x.end,x.level,x.text,x.role)))

def bid(c,j,t,hits,names):
    v=c.prior
    # A candidate has a different price at every participating slot.
    if stem(words(c.text))in names[j]:v-=25
    own=hits[j]
    if not own:return v-11
    best=-999
    for l,r in own:
        if c.start<r and c.end>l:penalty=-27
        else:
            a,b=(r,c.start)if r<=c.start else(c.end,l)
            others=sum(1 for k,H in enumerate(hits)if k!=j and any(a<=start<b for start,end in H))
            clause=t[a:b]
            penalty=(11 if r<=c.start else 1)-min(b-a,14)-6*others
            if any(x in (';',':','but','whereas','while') for x in clause):penalty-=11
            if ','in clause:penalty-=4
            if c.role in ENTER and r<=c.start:penalty+=3
            if c.role=='from' and any(x in ('go','went','moved','moves','to','into')for x in t):penalty-=9
        best=max(best,penalty)
    return v+best

SCOPES=('current','prefix','full')
MODES=('state','instant','infinite','no_proxy','no_roles')
def visible(row):
    return dict(participants=list(row['participants']),sentence_texts=list(row['sentence_texts']))

class LocationField:
    """One field per paragraph. External API observes only the two named inputs."""
    def __init__(self,row):
        q=visible(row)
        names=q['participants'];self.ss=q['sentence_texts']
        if not names or not self.ss or not all(type(x)is str and x.strip() for x in names+self.ss):
            raise ValueError('sentences and participants required')
        self.names=tuple(map(noun_alias,names))
        if not all(self.names):raise ValueError('expected English participants')
        self.T=len(self.ss);self.P=len(self.names)
        self.tokens=tuple(map(words,self.ss))
        self.hits=tuple(mentions(t,self.names)for t in self.tokens)
        self.frames=tuple(generate(t,k+1,self.hits[k])for k,t in enumerate(self.tokens))
        self.prices=tuple(tuple(tuple(bid(c,j,self.tokens[k],self.hits[k],self.names)for c in frame)
                         for k,frame in enumerate(self.frames))for j in range(self.P))

    def ranked(self,slot,tick,scope='prefix',stage='morph',limit=None):
        """Zero-based slot. tick 1..T is after the corresponding sentence."""
        if scope not in SCOPES or stage not in STAGES or not 0<=slot<self.P or not 1<=tick<=self.T:
            raise ValueError('query')
        if limit is not None and(type(limit)is not int or limit<0):raise ValueError('limit')
        hi=self.T if scope=='full' else tick
        lo=tick-1 if scope=='current' else 0
        m=STAGES.index(stage);pool={}
        for k in range(lo,hi):
            delta=tick-1-k
            decay=4*abs(delta)+(9 if delta<0 else 0)
            for c,p in zip(self.frames[k],self.prices[slot][k]):
                if c.level>m:continue
                a=Pick(c.text,p-decay,c.source,c.start,c.end,c.role,c.origin)
                if a.value not in pool or a.price>pool[a.value].price:pool[a.value]=a
        return sorted(pool.values(),key=lambda a:(-a.price,-a.source,a.start,a.end,a.value))[:limit]

    def predict(self,mode='state',stage='morph'):
        if mode not in MODES or stage not in STAGES:raise ValueError('readout')
        out=[['-']for _ in self.names]
        last=[-1000]*self.P
        previous=set()
        for k,(t,H)in enumerate(zip(self.tokens,self.hits)):
            explicit={i for i,h in enumerate(H) if h}
            proxy=not explicit and len(previous)==1 and any(x in ('it','them','they')for x in t[:3])
            for j,h in enumerate(H):
                tick=k+1
                x=out[j][-1]
                pronoun=proxy and j in previous and mode!='no_proxy'
                active=bool(h or pronoun)
                old=mode=='infinite' or mode!='instant' and tick-last[j]<=2
                if not active:
                    new=x if old else '-'
                else:
                    l,r=h[0]if h else (0,1)
                    after=set(t[r:r+4]);before=set(t[max(0,l-2):l])
                    lost=bool(after&KILL or before&{'consumes','destroys','removes'} or
                         after&TRANS and ('into'in after or 'becomes'in after))
                    new=x if old and x!='-' else '?'
                    if lost:new='-'
                    else:
                        best=self.ranked(j,tick,'current',stage,1)
                        if best:
                            b=best[0]
                            # Weak unsupported terms and bare source phrases cannot
                            # silently replace a recorded destination.
                            if b.price>=(20 if pronoun else 29) and b.role!='from' and b.role not in ('island','direction'):
                                new=b.value
                            if mode=='no_roles':new=b.value
                    last[j]=tick
                out[j].append(new)
            previous=explicit
        return out

    def overlay(self,base,stage='morph'):
        """Fill only unknown addresses of a supplied, immutable state grid."""
        if len(base)!=self.P or any(len(q)!=self.T+1 for q in base):raise ValueError('shape')
        candidate=self.predict('state',stage)
        return [[v if v not in ('-','?')and a=='?' else a for a,v in zip(x,y)]
                for x,y in zip(base,candidate)]

def predict(row,mode='state',stage='morph'):
    return LocationField(row).predict(mode,stage)

def candidates(row,slot,tick,scope='prefix',stage='morph',limit=None):
    return LocationField(row).ranked(slot,tick,scope,stage,limit)
