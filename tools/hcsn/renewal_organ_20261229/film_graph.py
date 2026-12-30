"""Directed, multivalued, bidirectional HIA weights. No question-specific bank."""
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_memory as mm
from mq_facts import digest,check
ORDER='ADWGYLTRV'
REL=dict(zip(('starred_actors','directed_by','written_by','has_genre','release_year',
              'in_language','has_tags','has_imdb_rating','has_imdb_votes'),ORDER,strict=True))
P={r:'P'+str(i+1) for i,r in enumerate(ORDER+ORDER.lower())}
EDGE='P90'
def slot(matrix,key,t):
    page,j=mm.address(key)
    check(0<t<mm.MAX,'capacity')
    v=matrix.lookup(page)
    check(not any(v[2*j:2*j+2]),'alias')
    matrix.pages[page]=mm.write(v,j,t)
def key(i):return 'Q'+str(i)
def number(s):return int(s[1:]) if s else 0

class Cinema:
    def __init__(self,lines,engine):
        edges=defaultdict(set)
        names=set()
        for line in lines:
            s,r,t=line.split('|')
            check(s and t and r in REL,'schema')
            code=REL[r]
            names.update((s,t))
            edges[s,code].add(t)
            edges[t,code.lower()].add(s)
        self.words=[None]+sorted(names)
        self.code={s:i for i,s in enumerate(self.words) if i}
        self.bank=mm.Parent({},engine)
        self.domain=defaultdict(set)
        cursor=1
        for (s,r),objects in sorted(edges.items()):
            idx=self.code[s]
            self.domain[idx].add(r)
            check(max(cursor,len(objects))<mm.Q,'count')
            slot(self.bank,(key(idx),P[r]),cursor*mm.Q+len(objects))
            for t in sorted(objects):
                slot(self.bank,(key(cursor),EDGE),self.code[t])
                cursor+=1
        self.start=self.bank.fingerprint()
        self.info=dict(entities=len(names),ranges=len(edges),directions=cursor-1,
              pages=len(self.bank.pages),weights=20*len(self.bank.pages),identity=self.start)
        self.end=cursor
        check(cursor-1==2*133582,'graph')
    @lru_cache(maxsize=None)
    def expand(self,i,r):
        start,length=divmod(number(self.bank.get((key(i),P[r]))),mm.Q)
        if start==0:
            check(length==0,'empty')
            return ()
        check(length>0 and start+length<=self.end,'valid')
        ids=tuple(number(self.bank.get((key(j),EDGE))) for j in range(start,start+length))
        check(list(ids)==sorted(set(ids)) and 0<ids[0]<=ids[-1]<len(self.words),'IDs')
        return ids
    def read(self,s,path):
        if not path or s not in self.code:return []
        root=self.code[s]
        frontier={root}
        for edge in path:
            frontier={y for i in frontier for y in self.expand(i,edge)}
            frontier.discard(root)
        return [self.words[i] for i in sorted(frontier)]
