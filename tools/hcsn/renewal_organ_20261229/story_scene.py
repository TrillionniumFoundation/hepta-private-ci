"""Compositional layout over the original 512 x 3 HIA cells."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from story_cell import (ident,OB,LOC,KIND,OWN,ALT,TYPE,PROP,FAMILY,FEAR,MOOD,FROM,TO,PAIR,
                        require,first,text,strip,deque,TOKENS,WANTS,ROOMS)
from story_organ import PairCell
from story_weights import COLORS
# Unused gaps in the old table. Spatial vertices and people have distinct namespaces.
GRID=(*range(26,54),*range(150,195),*range(203,230))
WRITE,READ=492,493
def allocation():
    blocks=dict(entity=range(1,26),owner=range(54,58),alt=range(65,86),kind=range(97,118),
        attr=range(129,150),family=range(195,203),fear=range(243,251),mood=range(265,286),
        inherited=range(289,310),giver=range(320,324),receiver=range(340,344),pair=range(360,424),
        by_receiver=range(424,456),by_giver=range(456,488),order=range(488,492),history=(WRITE,READ),grid=GRID)
    all_cells=[r for rows in blocks.values()for r in rows]
    require(len(set(all_cells))==len(all_cells) and min(all_cells)>0 and max(all_cells)<512 and len(GRID)==100)
    return blocks
BLOCKS=allocation()
class Scene(PairCell):
    def __init__(self,table,engine,codebook,transfer=False):
        super().__init__(table,engine,codebook)
        self.transfer=transfer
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
        people={}
        last=()
        active=set()
        def write(op,d,x,g=0,k=0):
            events.append((self.codes[op],d,x,g,k,tick))
        def insert(name,ids,limit=10):
            if name not in ids:ids[name]=len(ids)
            require(len(ids)<=limit)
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
                u,v=insert(a,people,8),insert(b,people,8)
                require(max(u,v)<8)
                write('give',OWN+x,b)
                if self.transfer:
                    write('copy',x,b)
                    if list_owner:write('relation',488+j,1,OWN+x,list_owner)
                write('give',FROM+j,a)
                write('give',TO+j,b)
                active.add(x)
                write('pair',424+4*v+j,a)
                write('pair',456+4*u+j,b)
                write('pair',PAIR+8*u+v,x)
            elif act=='kind' and p[1] in KIND:
                write('class_of',TYPE+p[0],p[1])
                write('inherit',288+p[0],FAMILY+p[1])
            elif act=='color' and TOKENS[p[1]] in COLORS:
                a,v=p
                write('quality',PROP+a,v)
                for c in KIND:write('share',FAMILY+c,PROP+a,TYPE+a,c)
            elif act=='type_fear':write('fear',FEAR+p[0],p[1])
            elif act=='mood' and TOKENS[p[1]] in WANTS:write('purpose',MOOD+p[0],p[1])
            elif act=='relative':
                a,b,d=p
                u,v=insert(a,ids),insert(b,ids)
                write('edge',GRID[10*v+u],d)
                write('edge',GRID[10*u+v],self.w['opposite'][d])
            if boundary in LOC and 1<=a0<=25:
                write('follow',READ,WRITE,a0,boundary)
                for room in LOC:
                    if room!=boundary:write('past',WRITE,room,a0,room)
        return events,(ids,people)
    def spatial(self,q,ids,get):
        answer=''
        axes=self.w['axes']
        opp=self.w['opposite']
        def edge(a,b):
            if a not in ids or b not in ids:return 0
            return get(GRID[10*ids[a]+ids[b]])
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
    def decode(self,question,state,namespaces):
        ids,people=namespaces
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
        if q.startswith(('where is ','where was ')) and not 1<=a<=25:return ''
        if q.startswith(('what color ','where will ','why did ')) or q.endswith((' carrying',' afraid of')) or (q.startswith('is ') and ' in ' in q):
            if not 1<=a<=21:return ''
        if q.startswith('where was '):
            if self.live['second']and get(READ):return value(READ)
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
            def index(x):return people.get(x,-1)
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
            return value(PROP+a) or ((value(288+a) or (value(FAMILY+get(TYPE+a))if get(TYPE+a)in KIND else ''))if self.live['multihop']else'')
        if q.endswith(' afraid of'):
            return value(FEAR+get(TYPE+a))if self.live['multihop']and get(TYPE+a)in KIND else''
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
