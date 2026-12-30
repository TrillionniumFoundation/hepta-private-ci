"""Graph-only audit of the 49 frozen film programs. No question data."""
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
from hashlib import sha256

PINS=('9b4d3b3066266075ad1577b4beed68e6e112e76e1a29ed2cb00a2896d2b792af',
      '4c0a870b2239aac6156fb657871d4b09ac1b27c4edc99dff5d9ee7604abfd0f2',
      '3ab244abe8703c749407eaacc4a7885f3b04c07a336a1fa92cf62a9380495036')
REL=dict(zip(('starred_actors','directed_by','written_by','has_genre','release_year',
             'in_language','has_tags','has_imdb_rating','has_imdb_votes'),'ADWGYLTRV',strict=True))
def check(ok,reason):
    if not ok:raise ValueError(reason)

def load(kb,routes,source):
    raw=tuple(Path(p).read_bytes() for p in (kb,routes,source))
    check(tuple(sha256(d).hexdigest() for d in raw)==PINS,'frozen inputs')
    lines=raw[0].decode().splitlines()
    names=sorted({y for row in lines for y in row.split('|')[::2]})
    index={x:i for i,x in enumerate(names)}
    g=[{} for _ in names]
    for row in lines:
        x,r,y=row.split('|');a=index[x];c=index[y];q=REL[r]
        g[a].setdefault(q,set()).add(c);g[c].setdefault(q.lower(),set()).add(a)
    check(sum(len(v) for u in g for v in u.values())==2*133582,'edge count')
    rules=[]
    for line in raw[1].decode().splitlines():
        t,*items=line.split();check(int(t)==len(rules),'route numbering');rules.extend(items)
    words=sorted(set(rules));check(len(words)==49,'program count')
    return g,words,len(lines),len(rules)

def read(g,start,word):
    v={start}
    for r in word:
        v={y for x in v for y in g[x].get(r,())};v.discard(start)
    return frozenset(v)

def plan(words):
    prefixes=sorted({p[:i] for p in words for i in range(1,len(p)+1)})
    index={p:i for i,p in enumerate(['']+prefixes)}
    return [(index[p[:-1]],p[-1]) for p in prefixes],[index[w] for w in words]

def multi(g,start,compiled):
    steps,index=compiled;values=[(start,)]
    for j,r in steps:
        y=set()
        for x in values[j]:y.update(g[x].get(r,()))
        y.discard(start)
        values.append(frozenset(y))
    return [values[z] for z in index]


def edges(g):
    return [(i,r,y) for i,v in enumerate(g) for r,targets in sorted(v.items()) if r.isupper()
                         for y in sorted(targets)]

def graph_index(g,items):
    index=[defaultdict(list) for _ in g]
    for j,(i,r,y) in enumerate(items):
        index[i][r].append((y,j))
        index[y][r.lower()].append((i,j))
    return index

def evaluate(edge_index,root,compiled):
    steps,targets=compiled
    cache=[{root:frozenset()}]
    for p,r in steps:
        nex={}
        for x,prior in cache[p].items():
            for y,j in edge_index[x].get(r,()):
                if y==root:continue
                support=prior|{j}
                nex[y]=nex[y]&support if y in nex else support
        cache.append(nex)
    for node in targets:
        yield frozenset().union(*cache[node].values())

def matrix(g,words,items,modes=('root','call')):
    index=graph_index(g,items)
    compiled=plan(words);combined={};separate={}
    for x in range(len(g)):
        results=list(evaluate(index,x,compiled))
        if 'root' in modes:
            allseen=frozenset().union(*results)
            if allseen:combined[x]=tuple(sorted(allseen))
        if 'call' in modes:
            for j,row in enumerate(results):
                if row:separate[x*len(words)+j]=tuple(sorted(row))
    return {'root':combined,'call':separate}
