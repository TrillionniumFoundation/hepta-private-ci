"""From ordered lexical pairs to immutable per-entity event streams."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_field import *
from eventfield_native import Engine

def first(seq,fallback=None):return next(iter(seq),fallback)
ZERO=(0,)*8
class Parser:
    def __init__(self,w,code):
        self.w=w
        self.code=code
        self.c=w['roles']
        self.stops=set(w['stop'])|{'.',',',';',':'}
        self.exclude=set(w['exclude'])
        self.values={int(k):tuple(x) for k,x in w['transition'].items()}
    @lru_cache(maxsize=16384)
    def sentence(self,s):
        t=tokens(s)
        sg=stems(t)
        keys=[self.c['plain']]+[self.w['dictionary'].get(v,self.c['plain'])for v in t]
        inv={v:k for k,v in self.c.items()}
        role=[inv[k]for k in keys[1:]]
        rv=[self.values.get(self.code[x+64*y],ZERO)for x,y in zip(keys,keys[1:])]
        loc=[]
        for j,(x,m)in enumerate(zip(t,rv)):
            a,b,c,*_=m
            direct=bool(m[7])
            if not (a or b or c or direct):continue
            if x in ('to','by') and j+1<len(t) and (role[j+1]in ('birth','convert','go','verb','stay','gone')or t[j+1].endswith('ing')):continue
            # No location is inferred from the product of a transformation.
            if j and x in ('into','to') and t[j-1]in self.w['transfer']:continue
            k=j+1
            while k<len(t) and (role[k]in ('article','adj') or t[k] in ('each','very','our')):k+=1
            if k>=len(t) or role[k]in ('stay','go','source','pro','birth','and','gone','verb') or t[k]in self.stops:continue
            if t[k].endswith(('ly','ing')) or t[k].isdigit():continue
            end=k+1
            while end<min(len(t),k+3) and role[end]=='plain' and t[end]not in self.stops and not t[end].endswith(('ly','ing','ed')):end+=1
            v=' '.join(t[k:end-1]+(sg[end-1],))
            if v in self.exclude:continue
            loc.append((j,k,end,v,0 if a else 2 if c else 1))
        return t,sg,role,rv,loc
    @lru_cache(maxsize=8192)
    def extract(self,paragraph,noun):
        names=aliases(noun)
        flat={' '.join(z)for z in names}
        result=[]
        recent=False
        seen=False
        for tick,s in enumerate(paragraph):
            t,sg,role,rv,loc=self.sentence(s)
            hits=[(j,j+len(a))for j in range(len(t)) for a in names if sg[j:j+len(a)]==a]
            proxy=False
            if not hits and recent and len(t) and any(m[6] for m in rv[:3]):
                j=first(j for j,m in enumerate(rv) if m[6])
                hits=[(j,j+1)];proxy=True
            recent=False
            if not hits:result.append(None);continue
            l,r=hits[0]
            recent=l<=3
            after=role[r:r+6]
            before=role[max(0,l-4):l]
            cause=any(m[5]for m in rv[max(0,l-4):l]) or any(m[5] for m in rv[r:r+3])
            transform=any(z in self.w['transfer'] for z in t[r:r+6])
            removed=any(m[3] for m in rv[r:r+3]) or any(t[j] in ('destroy','destroyed','destroys','consumed','consumes','removes') for j in range(max(0,l-2),l))
            conv=any(m[4] for m in rv[r:r+4]) and (transform or any(z in ('evaporates','burns','melts','freezes','dissolves','condenses','decays')for z in t[r:r+4]))
            if transform and 'into'not in t[r:r+7]and not set(t[r:r+5])&{'becomes','became','become','becoming'}:conv=False
            # Score end locations by adjacency, explicit role and clausal position.
            options=[]
            source=None
            for j,k,e,v,mode in loc:
                if v in flat or l<e and k<r:continue
                if mode==2:
                    if source is None and j>=r and j-r<6:source=v
                    continue
                if j<l and (l-e>6 or not cause and l>4):continue
                if j>=r and j-r>10:continue
                score=5*(j>=r)+3*(mode==0)+2*(t[j]in ('into','onto','to'))-abs(j-r)
                if j>=r and set(t[r:j])&{'while','then',';',','}:score-=6
                if j>=r and 'go' in role[r:j]:score+=3
                options.append((score,-j,v,mode))
            best=max(options)if options else None
            place=best[2]if best else None
            alt=best[3]if best else False
            if place is None and source and not ('go'in after or 'go'in before):place=source;alt=True
            result.append((proxy,place,alt,removed,conv,source,cause,'go'in after,seen))
            seen=True
        return tuple(result)
    @lru_cache(maxsize=8192)
    def stream(self,paragraph,noun,retro=True):
        require(1<=len(paragraph)<230)
        seq=self.extract(paragraph,noun)
        symbols=['-','?']
        events=[]
        def word(s):
            if s not in symbols:symbols.append(s)
            return symbols.index(s)
        def put(op,d,value,guard=0,key=0):
            events.append((op,d,value,guard,key,len(events)+1))
        # Forecast before any observed event is the hand-set absence prior.
        # The optional reverse pass writes past cells only when explicitly enabled.
        put(INIT,1,0)
        if retro:
            for pos,z in enumerate(seq):
                if not z:continue
                proxy,v,other,end,conv,source,cause,moving,seen=z
                if not cause and not proxy:
                    origin=source or (v if not moving else None)
                    if origin:
                        for j in range(1,pos+2):put(HINT,j,word(origin))
                    elif end or conv or moving or pos==0:
                        for j in range(1,pos+2):put(HINT,j,1)
                break
        put(STORE,250,1)
        for step,z in enumerate(seq,2):
            put(CONTINUE,step,250,step,0)
            if z:
                proxy,v,other,end,conv,source,cause,moving,seen=z
                if proxy:
                    if v:put(PRONOUN,step,word(v))
                else:
                    put(WAKE,step,1,step,0)
                    if source and not moving:put(SOURCE,step,word(source),step,1)
                    if v:put(PARA if other else PLACE,step,word(v))
                    if end:put(CLEAR,step,0)
                    elif conv:put(CONVERT,step,0)
            put(STORE,250,step)
        require(len(symbols)<512 and len(events)<=4096)
        return tuple(events),tuple(symbols)

class Tracker:
    def __init__(self,parser,engine,w,retro=True,verify=False):
        self.parser=parser
        self.engine=engine
        self.coefs=bank(w['weights'])
        self.retro=retro
        self.verify=verify
    def track(self,paragraph,noun):
        src,values=self.parser.stream(tuple(paragraph),noun,self.retro)
        y=self.engine.step(src,self.coefs,self.verify)
        return [values[y[3*k]]for k in range(1,2+len(paragraph))]
    def predict(self,row):
        return [self.track(row['sentence_texts'],s)for s in row['participants']]
