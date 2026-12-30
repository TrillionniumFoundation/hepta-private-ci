"""Query-local signed reachability on the retained evidence. No label is an input."""
from pathlib import Path
from collections import Counter
import sys
HERE=Path(__file__).resolve().parent
P=HERE.parent/'step_field'
sys.path.insert(0,str(P))
from trial import tied
from field import compile_field,edge,describe
from lex import N,W,label,query,translate,vocab
from source import need

LABELS=tuple(k for row in W['labels'] for k in row)
BITS={k:1<<i for i,k in enumerate(LABELS)}
LIMIT=4096
ARMS=('strict','exact','unanimous','shortest','majority','geometric','first_path')


def proposals(sentences,roles):
    return [x for s in sentences if (x:=translate(tied(s),roles)) is not None]


def paths(edges,q):
    """All simple labelled paths, bounded by edge attempts. Parallel equal facts collapse."""
    a,b=q
    g=[set() for _ in range(N)]
    for e in edges:
        u,v,x,y=edge(e)
        g[u].add((v,x,y))
        g[v].add((u,-x,-y))
    g=[sorted(v) for v in g]
    stack=[(a,1<<a,0,0,0)]
    visits=0
    found=[]
    while stack:
        i,used,x,y,length=stack.pop()
        if i==b:
            found.append((x,y,length))
            continue
        for j,h,k in g[i]:
            visits+=1
            if visits>LIMIT:return None,visits
            if used>>j&1:continue
            stack.append((j,used|1<<j,x+h,y+k,length+1))
    return found,visits


def choose(counter):
    items=counter.most_common(2)
    if not items or (len(items)>1 and items[0][1]==items[1][1]):return 'conflict'
    return items[0][0]


def trial(edges,q):
    w=compile_field(edges)
    strict=w.predict(q)
    result={arm:strict for arm in ARMS}
    record=dict(budget=False,mask=0,walks=0,attempts=0)
    if strict!='conflict':return result,record
    support,cost=paths(edges,tuple(sorted(q)))
    if support is not None and q[0]>q[1]:
        support=[(-x,-y,t) for x,y,t in support]
    record['attempts']=cost
    if support is None:
        record['budget']=True
        return result,record
    need(support)
    record['walks']=len(support)
    shortest=min(t for x,y,t in support)
    full=set()
    count=Counter()
    weight=Counter()
    short=set()
    for x,y,t in support:
        full.add((x,y))
        name=label(x,y)
        count[name]+=1
        weight[name]+=1<<((N-1)-t)
        record['mask']|=BITS[name]
        if t==shortest:short.add(name)
    mask=record['mask']
    if len(full)==1:result['exact']=describe(next(iter(full)))
    if not mask&(mask-1):result['unanimous']=LABELS[mask.bit_length()-1]
    if len(short)==1:result['shortest']=next(iter(short))
    result['majority']=choose(count)
    result['geometric']=choose(weight)
    result['first_path']=describe(support[0][:2])
    need(result['exact']=='conflict' or result['exact']==result['unanimous'])
    need(len(count)>1 or all(result[z]==result['unanimous'] for z in ARMS[2:]))
    return result,record


class Local:
    """Materialize certified answers for conflicting components only. Replace on each edit."""
    def __init__(self,edges):
        self.matrix=bytearray(N*N)
        self.edges=tuple(edges)
        self.body=compile_field(self.edges)

    def ask(self,q):
        a,b=q
        old=self.body.predict(q)
        if old!='conflict':return old
        if not self.matrix[N*a+b]:
            candidate,_=trial(self.edges,q)
            answer=candidate['unanimous']
            if answer not in BITS:return 'conflict'
            code=LABELS.index(answer)
            self.matrix[N*a+b]=code+1
            self.matrix[N*b+a]=9-code
        return LABELS[self.matrix[N*a+b]-1]
