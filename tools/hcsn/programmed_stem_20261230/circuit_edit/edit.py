"""Closed-loop lexical recruitment and finite route-preservation conditions."""
import sys,re,json
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from prepare import sha,pack,TEXT
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parent/'clock_transfer'))
from model import neural,direct
from hia_theta import ThetaMemory

Q=65536
THRESHOLD=32768
SEEDS={'boston','denver','washington'}
MANUAL=set('boston|denver|washington|washington dc|dallas|houston|seattle|san francisco|san diego|los angeles|new york|new york city|philadelphia|baltimore|toronto|montreal|vancouver|chicago|detroit|pittsburgh|miami|las vegas|orlando|charlotte|atlanta|portland|san jose|cleveland|phoenix|minneapolis|st louis|newark|salt lake city|kansas city|indianapolis|milwaukee|oakland|cincinnati'.split('|'))
STOP=set('a the in of to from between and on at for with or under over by as than morning afternoon evening late early before after about around into out next that which through via leaving departing arriving going flight flights please first last one two three four five six seven eight nine ten pm am today tomorrow tonight daily non stop nonstop monday tuesday wednesday thursday friday saturday sunday does is are i can what where when how all me show find available round trip class airline airlines airport airports citywide'.split())
def norm(words):return tuple(w.casefold() for w in words)
def phrases(p,i):
    v=[]
    for j in range(i+1,min(len(p),i+4)):
        w=p[j]
        if w in STOP or not re.fullmatch(r"[a-z][a-z.'-]*",w):break
        v.append(' '.join(p[i+1:j+1]))
    return tuple(v)

def sensor(p):
    if p.count('from')!=1 or p.count('to')!=1:return None
    i,j=p.index('from'),p.index('to')
    a,b=phrases(p,i),phrases(p,j)
    if not a or not b:return None
    return i,j,a,b

def gate(mask):return sum(1<<(4*i) for i in range(3) if mask>>i&1)
def winning(x,y):
    # Two independent role diagonals and a compatibility relation over candidate lengths.
    z=neural(neural(gate(x),511),gate(y))
    candidates=[(a+b,a,b) for a in range(1,4) for b in range(1,4) if z>>(3*(a-1)+b-1)&1]
    return None if not candidates else max(candidates)[1:]
WIN=tuple(tuple(winning(x,y) for y in range(8)) for x in range(8))
def decode(f,w,unrestricted=False,control=False):
    if not f:return None
    i,j,a,b=f
    possible=[[u+1 for u,s in enumerate(items) if unrestricted or w.get((role,s),0)>=THRESHOLD]
              for role,items in enumerate((a,b))]
    x,y=possible
    if control:
        lengths=(max(x),max(y)) if x and y else None
    else:
        lengths=WIN[sum(1<<(u-1) for u in x)][sum(1<<(v-1) for v in y)]
    if lengths is None:return None
    m,n=lengths
    return (i+1,i+1+m,j+1,j+1+n)

def arc(f,y):return (f[2][y[1]-y[0]-1],f[3][y[3]-y[2]-1]) if y else None

def product(rows,arcs):
    labels=defaultdict(set)
    for k,(a,b) in arcs.items():
        labels[a].add(b)
    return {u:frozenset(z for v in vs for z in labels.get(v,())) for u,vs in labels.items()
           if any(labels.get(v) for v in vs)}

def passive_pairs(forms,values):
    return {i:arc(forms[i],y) for i,y in enumerate(values) if y}

def relation_graph(forms,values):
    return product(forms,passive_pairs(forms,values))

def direct_graph(forms,values):
    arcs=set(arc(f,y) for f,y in zip(forms,values,strict=True) if y)
    out=defaultdict(set)
    for p,q in arcs:
        for a,b in arcs:
            if q==a:out[p].add(b)
    return dict(out)

def cap(m):return min(2,m)
def levels():
    native=ThetaMemory(backend='hia')
    a=native.step(np.array([0.,.5,1.]),dt=.27)
    ref=ThetaMemory(backend='q24').step(np.array([0.,.5,1.]),dt=.27)
    assert np.array_equal(a,ref)
    k=np.rint(65536*np.minimum(1.,2*a)).astype(int).tolist()
    assert k[1]<THRESHOLD<=k[2]
    return k,native.native_calls

def seed(names=SEEDS):return {(r,s):Q for s in names for r in [0,1]}
def token(x):return sha(pack(x))
def version(w):return token(sorted((r,s,v) for (r,s),v in w.items()))

class Field:
    def __init__(self,data):
        raw=(data/'train.json').read_bytes()
        assert sha(raw)==TEXT
        seen={}
        for t in json.loads(raw):
            p=norm(t)
            if p not in seen:seen[p]=sensor(p)
        self.all=set(seen)
        self.forms=[f for f in seen.values() if f]
        self.post=defaultdict(set)
        self.ev=Counter()
        self.freq=Counter()
        self.ticks,self.calls=levels()
        for index,f in enumerate(self.forms):
            for r in (0,1):
                for phrase in f[2+r]:self.post[(r,phrase)].add(index)
            a,b=f[2][-1],f[3][-1]
            self.ev[(a,b)]+=1
            self.freq.update({a,b})
        # Explicit directed, typed links. Role sharing is implemented at write time.
        self.graph=defaultdict(set)
        for (a,b),v in self.ev.items():
            if self.ticks[cap(v)]>=THRESHOLD:
                self.graph[(0,a)].add((1,b))
                self.graph[(1,b)].add((0,a))
    def proposals(self,w,shared):
        reach=set()
        for key in w:reach.update(self.graph.get(key,()))
        if shared:return [tuple((r,s) for r in (0,1) if (r,s) not in w)
            for s in sorted(set(s for r,s in reach if (r,s) not in w))]
        return [(key,) for key in sorted(reach-set(w))]
    def read(self,w):return [decode(f,w) for f in self.forms]

def violations(old,new):return sum(1 for k,v in old.items() if new.get(k,frozenset())!=v)
def closed(field,policy,shared=True,single=False):
    # Sequential commitments recheck the entire existing, nonempty downstream graph.
    current=seed()
    values=field.read(current)
    sub=relation_graph(field.forms,values)
    initial=(current.copy(),values.copy(),sub.copy())
    receipts=[]
    logs=[]
    while True:
        incoming=field.proposals(current,shared)
        if not incoming:break
        added=[]
        blocks=Counter()
        moved=Counter()
        for patch in incoming:
            proposed=current.copy()
            for key in patch:proposed[key]=field.ticks[2]
            hit=set.union(*(field.post.get(key,set()) for key in patch))
            fresh=values.copy()
            for i in hit:fresh[i]=decode(field.forms[i],proposed)
            # Lexical dependencies may include an unselected candidate in an already answered row.
            conflicts=sum(values[i] is not None and values[i]!=fresh[i] for i in hit)
            if policy in ('slot','both') and conflicts:
                blocks['slot']+=1
                continue
            new_graph=relation_graph(field.forms,fresh)
            impact=violations(sub,new_graph)
            if policy=='both' and impact:
                blocks['two_hop']+=1
                continue
            moved['old_pair_changes']+=conflicts
            moved['old_two_hop_changes']+=impact
            moved['new_pairs']+=sum(values[i] is None and fresh[i] is not None for i in hit)
            moved['new_heads']+=len(set(new_graph)-set(sub))
            logs.append((patch,tuple((i,values[i]) for i in sorted(hit) if fresh[i]!=values[i])))
            current,values,sub=proposed,fresh,new_graph
            added.extend(patch)
        assert values==field.read(current)
        assert sub==direct_graph(field.forms,values)
        receipts.append(dict(proposed=len(incoming),accepted=len(added),blocked=dict(blocks),
                delta=dict(moved),active=len(current),answers=sum(x is not None for x in values),
                heads=len(sub),version=version(current)))
        if not added or single:break
        assert len(receipts)<=len(field.post)+1
    final=current.copy()
    # Reverse each change in the working state in strict LIFO order.
    reverted=0
    for patch,old in reversed(logs):
        for k in patch:del current[k]
        for i,y in old:values[i]=y
        reverted+=1
        assert all(decode(field.forms[i],current)==y for i,y in old)
    assert current==initial[0] and values==initial[1] and relation_graph(field.forms,values)==initial[2]
    return final,dict(rounds=receipts,undo=reverted,restored=True)

def closure(g,seeds):
    seen=set(seeds)
    queue=list(seen)
    while queue:
        p=queue.pop()
        for q in g.get(p,set())-seen:
            queue.append(q)
            seen.add(q)
    return seen

def deauthorize(field,skip=None):
    # Strong-edge graph independent of the recurrent editor. No role separation.
    g=defaultdict(set)
    for (a,b),count in field.ev.items():
        if (a,b)!=skip and count>=2:g[a].add(b);g[b].add(a)
    return g

def local_deletion(field):
    graph=deauthorize(field)
    base=closure(graph,SEEDS)
    summary=Counter()
    parent={p:None for p in SEEDS}
    children=defaultdict(set)
    queue=sorted(SEEDS)
    for p in queue:
        for q in sorted(graph.get(p,set())):
            if q not in parent:
                parent[q]=p
                children[p].add(q)
                queue.append(q)
    assert set(parent)==base
    lostmax=0
    for edge in sorted(e for e,v in field.ev.items() if v>=2):
        ab=set(edge)
        if not ab&base:continue
        new=deauthorize(field,edge)
        # A downstream component can depend on a chain of activations, including cycles.
        orphan={q for q in ab if parent[q] in ab and q not in new.get(parent[q],set())}
        region=closure(children,orphan)
        roots=SEEDS&region
        roots.update(q for q in region if new.get(q,set())&(base-region))
        restricted={q:new.get(q,set())&region for q in region}
        restored=(base-region)|closure(restricted,roots)
        summary['region_total']+=len(region)
        summary['no_repair']+=int(not region)
        summary['full_vertices_total']+=len(base)
        exact=closure(new,SEEDS)
        assert restored==exact
        lost=len(base-exact)
        summary['edges_tested']+=1
        summary['lost_vertices_total']+=lost
        summary['nonzero']+=int(lost>0)
        lostmax=max(lostmax,lost)
    return dict(summary=summary,max_lost=lostmax)

def compile_models(path):
    field=Field(path)
    models=dict(frozen=seed(),manual=seed(MANUAL),
        frequency=seed({k for k,n in field.freq.items() if n>=2}|SEEDS),raw={})
    journal={}
    for arm,mode,shared,single in [('once','off',True,True),('isolated','off',False,False),
                  ('unguarded','off',True,False),('slot','slot',True,False),('full','both',True,False)]:
        models[arm],journal[arm]=closed(field,mode,shared,single)
    fixed=closure(deauthorize(field),SEEDS)
    assert set(models['unguarded'])==set(seed(fixed))
    models['static_closure']=seed(fixed)
    report=dict(training_n=len(json.loads((path/'train.json').read_bytes())),unique=len(field.all),
        sensor=len(field.forms),distinct_pairs=len(field.ev),eligible=sum(c>=2 for c in field.ev.values()),
        hia_calls=field.calls,levels=field.ticks,journal=journal,local=local_deletion(field),
        changed_roles={k:len(v) for k,v in models.items()},fingerprints={k:version(v) for k,v in models.items()})
    return field,models,report
