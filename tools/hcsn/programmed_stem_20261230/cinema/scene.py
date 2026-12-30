"""Unordered multi-valued relation weights. No response text, hop labels, entity IDs or world ID as query hints."""
from pathlib import Path
from collections import defaultdict,Counter
import sys,json,re,struct,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from head import Head,h
from acquire import seal,raw
NAMES=['','starred_actors','directed_by','written_by','release_year','has_genre','in_language',
       'has_tags','has_imdb_rating','has_imdb_votes']
CUES=['',r'act|acts|acted|acting|actors?|appear[a-z]*|stars?|starring|starred|cast|perform[a-z]*',
      r'direct[a-z]*',r'screenwrit[a-z]*|writ[a-z]*|wrote|authors?|script|screenplay',
      r'releas[a-z]*|years?|dates?|when',r'genres?|types?|kinds?|sorts?',
      r'languages?|spoken|speak[a-z]*',r'tags?|describ[a-z]*|about|topics?|terms?|words?',
      r'ratings?|rate|rates|good|think|scores?',r'popularity|popular|famous|votes?']
SYN=[re.compile(r'^(?:'+s+r')$') for s in CUES]
WORD=re.compile(r'[^\W_]+')
def pack(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
def tok(s):return tuple(WORD.findall(s.casefold()))
def marked(q):
    m=re.fullmatch(r'([^\[]*)\[(.*)\]([^\]]*)',q)
    if not m:return None
    return m[2],m[1],m[3]
def plain(q):
    t=marked(q)
    return t[1]+t[0]+t[2] if t else q
def load(path,k):
    b=raw(path,k)
    records=[]
    for line in b.decode().splitlines():
        a,r,y=line.strip().split('|')
        assert r in NAMES and a and y and r
        records.append((a,NAMES.index(r),y))
    return records
class Vocab:
    def __init__(self,rows):
        self.labels=['']+sorted({s for a,r,b in rows for s in (a,b)})
        self.idx={x:i for i,x in enumerate(self.labels) if i}
        self.exact=defaultdict(list)
        self.by=defaultdict(list)
        for name,k in self.idx.items():
            self.exact[name.casefold()].append(k)
            w=tok(name)
            if w:self.by[w].append(k)
        self.width=max(map(len,self.by))
        self.id=h(pack(self.labels))
    def encode(self,rows):return set((self.idx[a],r,self.idx[b]) for a,r,b in rows)

class Graph:
    def __init__(self,v,weights):
        self.v=v
        self.weights=frozenset(weights)
        self.edge=defaultdict(set)
        self.movies=set(); self.people=set()
        self.tags=set()
        for a,r,b in sorted(self.weights):
            self.edge[a,r].add(b)
            self.movies.add(a)
            if r<=3:
                self.people.add(b)
                self.edge[b,r+10].add(a)
            if r==7:
                self.tags.add(b)
                self.edge[b,17].add(a)
        self.edge={k:frozenset(v) for k,v in self.edge.items()}
        self.pos=self.movies|self.people
        self.blob=b''.join(struct.pack('<IBI',*t) for t in sorted(self.weights))
        self.id=h(self.blob)
    def revise(self,new):
        remove=self.weights-new
        add=new-self.weights
        forward=self.weights.difference(remove).union(add)
        assert forward==new and forward.difference(add).union(remove)==self.weights
        g=Graph(self.v,forward)
        unchanged=0
        for key,t in list(g.edge.items()):
            if self.edge.get(key)==t:
                g.edge[key]=self.edge[key]
                unchanged+=1
        return g,dict(before=self.id,after=g.id,deleted=len(remove),added=len(add),shared=unchanged,
              rows=len(g.edge),bytes=len(g.blob),inverse=h(b''.join(struct.pack('<IBI',*t) for t in sorted(
              forward.difference(add).union(remove)))))
    def lookup(self,a,plan):
        if not plan:return ()
        active={a}
        for hop,p in enumerate(plan):
            active={y for x in active for y in self.edge.get((x,p),()) if y!=a}
            if not active:break
        return tuple(sorted(self.v.labels[k] for k in active))
    def locate(self,q,annotate):
        if annotate:
            segment=marked(q)
            if segment is None:return None
            text,before,after=segment
            ids=[a for a in self.v.exact.get(text.casefold(),()) if a in self.pos or a in self.tags]
            if not ids:return None
            if len(ids)>1:
                ids=[a for a in ids if self.v.labels[a]==text]
            return (ids[0],tok(before),tok(after)) if len(ids)==1 else None
        s=plain(q)
        matches=list(WORD.finditer(s))
        words=tuple(m[0].casefold() for m in matches)
        # Treat case and punctuation as evidence. For example a title ending in
        # a question mark cannot consume an unpunctuated interrogative word.
        possible_tag=bool({'about','described'} & set(words)) and bool({'movies','films'} & set(words))
        backup=None
        for n in range(min(self.v.width,len(words)),0,-1):
            options=[(a,i) for i in range(len(words)-n+1) for a in self.v.by.get(words[i:i+n],())
                     if a in self.pos or (possible_tag and a in self.tags)]
            if options:
                exact=[]
                for a,j in options:
                    name=self.v.labels[a]
                    start=matches[j].start()-WORD.search(name).start()
                    if start>=0 and s.startswith(name,start):
                        exact.append((a,j))
                if len(exact)==1:
                    a,j=exact[0]
                    return a,words[:j],words[j+n:]
                if backup is None:backup=options,n
        if backup and len(backup[0])==1:
            (a,j),=backup[0]
            return a,words[:j],words[j+backup[1]:]
        return None
    def observe(self,q,annotate):
        anchor=self.locate(q,annotate)
        if not anchor:return None,None
        a,pre,post=anchor
        words=pre+post
        signals=[]
        for t in words:
            for i,p in enumerate(SYN[1:],1):
                if p.fullmatch(t):
                    if i not in signals:signals.append(i)
                    break
        if 'opinion' in words:signals=[8]
        elif 9 in signals and 8 in signals:signals.remove(8)
        shared=bool(set(words)&{'together','also','same','co','share','shared','shares'})
        if not signals or len(signals)>2:return a,None
        if len(signals)==1:
            i=signals[0]
            other=0
        else:
            # Most questions ask for the outer value first. A subject-initial relative clause reverses order.
            if len(pre)>1 and pre[:2] in [('the','movies'),('the','films')]:
                i,other=signals
            else:other,i=signals
            if i>3 and other<=3:i,other=other,i
        person=a in self.people and a not in self.movies
        if a in self.people and a in self.movies:
            person=not shared and (other!=0 or bool(set(words)&{'did','does','films','movies'}))
        if i==7 and not other:
            person=a in self.tags and bool({'movies','films'} & set(words))
        # For two different cues, sharing is implied by the start type and requires no additional marker.
        j=other+16*person+32*(shared and not other)
        return a,(i,j)
    def read(self,q,head,annotate):
        anchor,event=self.observe(q,annotate)
        plan,reset=head.predict(event)
        return dict(value=self.lookup(anchor,plan),erased=self.lookup(anchor,reset),path=plan,
                    anchor=anchor is not None,selected=event)
def basic(rows,q,annotate):
    v=Vocab(rows)
    g=Graph(v,v.encode(rows))
    return g
