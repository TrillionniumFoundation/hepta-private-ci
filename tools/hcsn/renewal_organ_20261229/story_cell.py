"""Sparse event interpreter and dual-state field for controlled English scenes."""
from pathlib import Path
import json,sys
from functools import lru_cache
from collections import deque
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from eventfield_native import digest,require,bank
from story_weights import IDS,TOKENS,OBJECTS,WANTS,ROOMS,GROUPS
PIN='986c9bf637086e18ab026f9b6bd8d1ffffe1009050397a8ba29caa85281d3d13'
def weights(path):
    b=path.read_bytes()
    require(digest(b)==PIN)
    return json.loads(b)
def ident(w):return IDS.get(w,0)
OB=[ident(w)for w in OBJECTS]
LOC=[ident(w)for w in ROOMS]
KIND=[ident(w)for w in GROUPS]
OWN,ALT,TYPE,PROP,FAMILY,FEAR,MOOD=32,64,96,128,160,208,264
FROM,TO,PAIR=320,340,360
def text(s):return ' '.join(s.lower().strip(' .?').split())
def strip(s):return s.removeprefix('the ')
def first(seq):return next(iter(seq),0)
class Cell:
    def __init__(self,table,engine):
        self.eng=engine
        self.w=table
        self.live=table['scalar']
        self.codes={w:j for j,w in enumerate(table['events'])}
        self.input={word:tuple(row)for word,row in zip(table['lexemes'],table['affine'],strict=True)}
        self.field=bank(table['weights'])
        require(table['features']==TOKENS)
    def action(self,t):
        rows=[self.input[k]for k in set(t)|{' '.join(t[i:i+2])for i in range(len(t)-1)} if k in self.input]
        if not rows:return ''
        score=[sum(col)for col in zip(*rows)]
        return self.w['actions'][score.index(max(score))]if max(score)>0 else ''
    def direction(self,q):
        for phrase,d in self.w['directions'].items():
            k=' '+phrase+' '
            if k in q:
                a,b=q.split(k,1)
                return strip(a),strip(b),self.w['axes'].index(d)
        return None
    @lru_cache(maxsize=32768)
    def parse(self,raw):
        s=text(raw)
        t=s.split()
        moment=first(self.w['time'][x]for x in t if x in self.w['time'])
        act=self.action(t)
        if act=='relative':return moment,act,self.direction(s[4:].replace(' is ',' ',1))
        if act=='type_fear':
            if not all(z in self.w['plural']for z in (t[0],t[-1])):return moment,'',()
            return moment,act,tuple(ident(self.w['plural'][x])for x in (t[0],t[-1]))
        names=[ident(x)for x in t if ident(x)]
        if not names:return moment,'',()
        if act in ('move','unknown','negative'):
            sign=first(x for x in t if x in ('she','he','they'))
            actor=tuple(n for n in names if n<22)
            if not self.live['conjunction']:actor=actor[:1]
            rooms=tuple(n for n in names if n in LOC)
            return (moment,act,(actor,rooms,sign)) if rooms else (moment,'',())
        if len(names)!=(3 if act=='give'else 2)or names[0]>=22:return moment,'',()
        if act in ('take','leave','give')and names[1]not in OB:return moment,'',()
        if act=='give' and names[2]>=22:return moment,'',()
        return moment,act,tuple(names)
    def encode(self,story,q):
        query=text(q)
        refer=[ident(w)for w in query.split()if ident(w)]
        a0=first(refer)
        boundary=refer[-1] if query.startswith('where was ')and len(refer)==2 else 0
        list_owner=a0 if query.endswith(' carrying')else 0
        entries=[self.parse(line)for line in story]
        if self.live['chronological'] and any(e[0]for e in entries):
            entries.sort(key=lambda x:x[0])
        events=[]
        ids={}
        last=()
        active=set()
        def write(op,d,x,g=0,k=0):
            events.append((self.codes[op],d,x,g,k,tick))
        def node(name):
            if name not in ids:ids[name]=len(ids)
            require(len(ids)<=10)
            return ids[name]
        for tick,(_,act,p) in enumerate(entries,1):
            if not p:continue
            if act in ('move','unknown','negative'):
                persons,rooms,pro=p
                if pro and self.live['pronoun']:persons=last
                if persons:last=persons
                for a in persons:
                    y=0 if act=='negative'else rooms[0]
                    write('negate' if act=='negative'else'move',a,y)
                    write('uncertain',ALT+a,rooms[-1] if len(rooms)>1 else 0)
                    for obj in sorted(active):write('body',obj,a,OWN+obj,a)
            elif act=='take':
                a,x=p
                write('set',OWN+x,a)
                write('acquire',x,a)
                if list_owner:write('relation',488+OB.index(x),1,OWN+x,list_owner)
                active.add(x)
            elif act=='leave':
                a,x=p
                write('copy',x,a)
                write('detach',OWN+x,0)
                active.discard(x)
            elif act=='give':
                a,x,b=p
                j=x-OB[0]
                u,v=node(str(a)),node(str(b))
                require(max(u,v)<8)
                write('give',OWN+x,b)
                write('give',FROM+j,a)
                write('give',TO+j,b)
                active.add(x)
                write('pair',424+4*v+j,a)
                write('pair',456+4*u+j,b)
                write('pair',PAIR+8*u+v,x)
            elif act=='kind':
                write('class_of',TYPE+p[0],p[1])
                write('inherit',288+p[0],FAMILY+p[1])
            elif act=='color':
                a,v=p
                write('quality',PROP+a,v)
                for c in KIND:write('share',FAMILY+c,PROP+a,TYPE+a,c)
            elif act=='type_fear':write('fear',FEAR+p[0],p[1])
            elif act=='mood':write('purpose',MOOD+p[0],p[1])
            elif act=='relative':
                a,b,d=p
                u,v=node(a),node(b)
                write('edge',PAIR+10*v+u,d)
                write('edge',PAIR+10*u+v,self.w['opposite'][d])
            if boundary:
                write('follow',482,481,a0,boundary)
                for room in LOC:
                    if room!=boundary:write('past',481,room,a0,room)
        return events,ids
    def spatial(self,q,ids,get):
        answer=''
        axes=self.w['axes']
        opp=self.w['opposite']
        def edge(a,b):
            if a not in ids or b not in ids:return 0
            return get(PAIR+10*ids[a]+ids[b])
        def follow(u,v):
            pending=deque([(u,())])
            seen={u}
            while pending:
                a,path=pending.popleft()
                if a==v:return path
                if path and not self.live['multihop']:continue
                for b in ids:
                    step=edge(a,b)
                    if step and b not in seen:
                        if path and (step>=5 or path[0]>=5)and step!=path[0]:continue
                        pending.append((b,path+(step,)))
                        seen.add(b)
            return ()
        if q.startswith('how do you go'):
            u,v=q.split('from the ')[-1].split(' to the ')
            return ','.join(axes[d]for d in follow(u,v))
        if q.startswith('what is '):
            part=q[8:]
            for token,d in self.w['directions'].items():
                j=axes.index(d)
                if part.startswith(token+' '):source,target=strip(part[len(token)+1:]),j
                elif part.endswith(' '+token):source,target=strip(part[:-len(token)-1]),opp[j]
                else:continue
                return next((n for n in ids if edge(source,n)==target),'')
            return ''
        if q.startswith(('is ','does ')):
            lookup=self.direction(q.split(' ',1)[1])
            if not lookup:return ''
            a,b,d=lookup
            path=follow(b,a)
            if d>=5:
                if not path:return ''
                return 'yes'if all(j==d for j in path)else'no'
            if not path:return ''
            x,y=self.w['vector'][d]
            score=sum(x*u+y*v for u,v in (self.w['vector'][j]for j in path))
            return 'yes' if score>0 else 'no'
        return answer
    def decode(self,question,state,ids):
        q=text(question)
        t=q.split()
        def get(k,offset=0):
            if not 0<k<512:return 0
            if offset==1 and not self.live['second']:return 0
            return int(state[3*k+offset])
        def value(k,offset=0):
            v=get(k,offset)
            return TOKENS[v]if v<len(TOKENS)else''
        p=[ident(x)for x in t if ident(x)]
        a=first(p)
        if q.startswith('where was '):
            if self.live['second']and get(482):return value(482)
            if len(p)<2 or get(a)!=p[-1]:return ''
            return value(a,1)
        if q.startswith('where is '):return value(a)
        if q.startswith('is ')and ' in 'in q:
            if len(p)<2:return ''
            pos=get(a)
            alt=get(ALT+a)
            if alt and p[-1]in (pos,alt):return 'maybe'
            return 'yes'if pos==p[-1]else'no'
        if q.endswith(' carrying'):
            cargo=[x for x in OB if get(OWN+x)==a]
            if q.startswith('how many'):return self.w['count'][len(cargo)]
            return ','.join(TOKENS[x]for x in sorted(cargo,key=lambda x:get(488+OB.index(x),2) or get(OWN+x,2)))or'nothing'
        if q.startswith(('who ','what did ')):
            def index(x):return ids.get(str(x),-1)
            if q.startswith('what did '):
                if len(p)!=2 or min(map(index,p))<0:return ''
                return value(PAIR+index(a)*8+index(p[-1]))
            obj=first(x for x in p if x in OB)
            if not obj:return ''
            j=obj-OB[0]
            if q.startswith('who received'):return value(TO+j)
            if q.startswith('who did '):return value(456+4*index(a)+j)if index(a)>=0 else ''
            if len(p)==1:return value(FROM+j)
            return value(424+4*index(p[-1])+j)if index(p[-1])>=0 else ''
        if q.startswith('what color '):
            return value(PROP+a) or ((value(288+a) or value(FAMILY+get(TYPE+a)))if self.live['multihop']else'')
        if q.endswith(' afraid of'):
            return value(FEAR+get(TYPE+a))if self.live['multihop']else''
        if q.startswith('where will '):
            want=value(MOOD+a)
            if want not in WANTS:return ''
            row=self.w['motive'][WANTS.index(want)]
            return ROOMS[row.index(1)]if any(row)else''
        if q.startswith('why did '):return value(MOOD+a)
        return self.spatial(q,ids,get)
    def infer(self,story,q,cross=False):
        events,ids=self.encode(story,q)
        if not events:return ''
        return self.decode(q,self.eng.step(events,self.field,cross),ids)
