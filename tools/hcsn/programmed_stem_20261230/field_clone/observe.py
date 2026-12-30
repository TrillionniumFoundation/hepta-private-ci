"""Answer-free inspection of existing CF outputs and alternate evidence paths."""
from pathlib import Path
import sys
from collections import defaultdict
from functools import lru_cache
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'field_fusion'))
import experiment as X
import deploy
from panel import readarray,verify_file
sys.path.insert(0,str(D.parent/'fact_decision'))
from features import LEAVES, Dictionary, words, manual, CUES, coverage
from scope import Demand
from worlds import Weights
import json

# The original group trace computation with pure integer operations, no native compilation.
class Logic:
    def edge(self,a,r,u,v,b):return b if (a,r)==(u,v) else 0
    def intersect(self,masks,demand,n):
        for mask in masks:demand&=mask
        return demand

def lexicon():
    v=defaultdict(set)
    for r,pairs in CUES.items():
        for phrase,w in pairs:v[phrase].add(r)
    # Prefer the previous typed obligations for multiply matched phrases.
    for phrase,types in LEAVES.items():v[phrase]=set(types)
    return {p:frozenset(s) for p,s in v.items()}
VOC=lexicon()
SPAN=max(map(len,VOC))
FUNCTION=set('who whose which when where how why what is was are were be been being do does did has have had can could you tell me give name i of the an a by in on to from with as that this and for at s it its he she his her their there also or'.split())
LINK=set('of s whose that which who by from in to for with'.split())
def parse(w,anchors):
    mask={u for j,h,_ in anchors for u in range(j,h)}
    rest=[v for i,v in enumerate(w) if i not in mask]
    free=links=0
    positions=[]
    i=0
    while i<len(w):
        if i in mask:
            i+=1
            continue
        for n in range(min(SPAN,len(w)-i),0,-1):
            phrase=w[i:i+n]
            if phrase in VOC and not mask.intersection(range(i,i+n)):
                positions.append(VOC[phrase])
                i+=n
                break
        else:
            free+=w[i] not in FUNCTION
            links+=w[i] in LINK
            i+=1
    return tuple(positions),free,links,len(rest)

def relations(t):return tuple(e[1] for e in t)
def covered(demand,rels):
    return coverage([[1<<j for j,r in enumerate(rels) if r in term] for term in demand])
def put(out,key,flags):
    for i,f in enumerate(flags):out.append((key+'.'+str(i),int(bool(f))))
def levels(k,cut):return [k>=x for x in cut]
def classic(out,obs):
    a,h,t,s,g=obs
    put(out,'old.addr',[(a>>j)&1 for j in range(11)])
    put(out,'old.hint',[(h>>j)&1 for j in range(15)])
    put(out,'old.events',[any(x>>j&1 for x in t) for j in range(20)])
    put(out,'old.span',levels(len(s)-len(t),[0,1,2])+levels(sum(g),[4,7,10])+levels(max(g),[4,7]))
def views(out,c,w):
    p,d=c['bound']
    for v in ['mixed','atoms']:
        q,u=c[v]
        candidate=tuple(map(tuple,u['winner'] or ()))
        put(out,'view.'+v,[q['field'] is not None,q['flat'] is not None,q['agree'] is not None,
            bool(q['field'] and q['flat'] and q['field']!=q['flat']),
            q['flat']==p['agree'],q['field']==p['agree'],candidate==w,
            bool(candidate and candidate[0]==w[0]),bool(candidate and candidate[-1]==w[-1]),
            bool(candidate and relations(candidate)==relations(w))]+
            [u[k]>d[k] for k in ('eligible','terminals','winning','groups')]+
            [u[k]>0 for k in ('eligible','terminals')]+[u['eligible']>u['terminals']])
    q,u=c['mixed']
    v,z=c['atoms']
    put(out,'view.cross',[q[k]!=v[k] for k in ('agree','field','flat')]+
           [u[k]>z[k] for k in ('eligible','terminals','winning','groups')])

class Sensor:
    def __init__(self,groups):
        edges=sorted({tuple(t) for g in groups for t in g})
        self.lex=Dictionary([*manual(),*edges])
        self.prior,_=self.lex.encode(manual())
        self.world=Weights(self.lex,groups,Logic(),Logic())
        self.demand=Demand()
        self.writes=[]
        for g in groups:
            tab,_=self.lex.encode(g)
            self.writes.append({(*k,v[0]) for k,v in tab.items() if len(v)==1})
    def encode(self,obs,c,q):
        if obs is None:return None
        w=tuple(map(tuple,c['bound'][1]['winner']))
        assert w and len(w)==len(obs[2])
        tokens=words(q)
        anchors=self.lex.locate(tokens)
        all_paths={p:m for j,h,a in anchors for p,m in self.world.trace(a).items()}
        need=self.demand.see(q)
        eligible={p:m for p,m in all_paths.items() if need&~self.demand.support(p)==0}
        data=c['bound'][1]
        groups=0
        for m in eligible.values():groups|=m
        support=eligible[w]
        assert (len(eligible),groups.bit_count(),len({p[-1][-1] for p in eligible}),support.bit_count())==tuple(
            data[k] for k in ('eligible','groups','terminals','winning'))
        out=[]
        classic(out,obs)
        views(out,c,w)
        path=relations(w)
        n=len(path)
        other=[p for p in all_paths if p!=w]
        alternates=[p for p in other if p[-1][-1]!=w[-1][-1]]
        put(out,'graph.alternative',[bool(other),bool(alternates),len(all_paths)>len(eligible),
            any(p[0][0]!=w[0][0] for p in other),
            any(p in eligible for p in alternates),
            any(p in eligible and all_paths[p]&support for p in alternates),
            any(len(p)>n for p in other),any(len(p)<n for p in other),
            any(p[:n]==w for p in other),any(w[:len(p)]==p for p in other),
            any(p[0]==w[0] for p in alternates),any(p[-1]==w[-1] for p in other),
            any(len(p)==n and sum(x!=y for x,y in zip(p,w))==1 for p in other),
            any(relations(p)==path for p in alternates),
            any(len(p)==n and sum(x!=y for x,y in zip(relations(p),path))==1 for p in alternates),
            any(p[:n]==w and all_paths[p]&support for p in other),
            any(all_paths[p]&support for p in alternates),
            any(all_paths[p]&support==0 for p in alternates)])
        # Remove each winning edge in turn, then ask what alternatives would survive.
        for name,pool in [('all',alternates),('eligible',[p for p in alternates if p in eligible])]:
            survive=[any(e not in p for p in pool) for e in w]
            put(out,'graph.remove_'+name,[survive[0],survive[-1],all(survive),any(survive[1:-1])])
        histories=[]
        h=support
        while h:
            index=(h&-h).bit_length()-1
            h&=h-1
            row=self.writes[index]
            extra=row-set(w)
            histories.append((len(extra)>0,w[0] in row,w[-1] in row,
                any(e[0]==w[-1][-1] for e in extra),
                any(e[-1]==w[0][0] for e in extra),
                any(e[0] in {z[0] for z in w} for e in extra),
                sum(e in row for e in w)>=2,all(e in row for e in w)))
        put(out,'graph.writes',[fn(col) for col in zip(*histories) for fn in (any,all)])
        inherited=[self.prior.get(e[:2])==(e[2],) for e in w]
        put(out,'graph.prior',[inherited[0],inherited[-1],any(inherited),all(inherited),sum(inherited)>=2])
        terms,free,links,length=parse(tokens,anchors)
        target=covered(terms,path)
        gap=len(terms)-target
        uncovered=sum(not set(path).intersection(t) for t in terms)
        put(out,'language.load',levels(gap,[1,2])+levels(uncovered,[1,2])+levels(len(terms)-n,[0,1,2])+
             levels(free,[1,2,3,5])+levels(links,[2,3,4])+levels(links-n,[0,1])+
             levels(length-2*n,[1,3,5,7])+levels(free+len(terms)-n,[1,2,3]))
        put(out,'language.order',[bool(terms and path[0] in terms[-1]),bool(terms and path[-1] in terms[0]),
            target==n,target<max(1,n-1),need.bit_count()>n,len(anchors)>1,
            any(len(t)==1 and not set(path).intersection(t) for t in terms)])
        rivals=[(p,covered(terms,relations(p))) for p in alternates]
        put(out,'language.compete',[any(k>target for p,k in rivals),
            any(k>target and p in eligible for p,k in rivals),
            any(k>target and all_paths[p]&support for p,k in rivals),
            any(k>=target and len(p)<n for p,k in rivals),
            any(k==len(terms) for p,k in rivals),any(k==len(p) for p,k in rivals),
            any(k>=target and len(p)>n for p,k in rivals)])
        names,flags=zip(*out)
        return names,sum(v<<j for j,v in enumerate(flags))

def data(root,tag):
    obs=X.data(root,tag)
    group_file=root/'mq_world_input'/(tag+'_batch.json')
    expected=X.load('../fact_world/'+tag.upper()+'_SEAL.json')['requests']
    verify_file(group_file,expected,True)
    groups=json.loads(group_file.read_bytes())
    inspect=Sensor(groups)
    names=None
    extra=[]
    files=[root/'mq_world_blind'/(tag+'_answers.json'),root/'mq_world_input'/(tag+'_questions.json')]
    for c,q in zip(*(readarray(p) for p in files),strict=True):
        if not c['bound'][0]['agree']:continue
        item=obs[len(extra)]
        signals,flags=inspect.encode(item,c,q)
        if names is None:names=signals
        assert signals==names
        extra.append(flags)
    assert len(extra)==len(obs)
    return names,obs,extra
