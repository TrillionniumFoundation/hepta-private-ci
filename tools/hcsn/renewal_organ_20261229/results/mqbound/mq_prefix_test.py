"""Independent, corpus-free checks including exhaustive decision trees."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_prefix import language,frontier,agenda,execute,observed_curve,existential,check
from itertools import product,combinations
from functools import lru_cache

def subsets(items):
    for j in range(len(items)+1):
        yield from combinations(items,j)

def truth(g,sources):
    outputs=[]
    for k,t,e in sources:
        x=k[0]
        for p in (k[1],)+t:
            key=(x,p)
            if key in e:x=e[key]
            elif key in g:x=g[key]
            else:x=None;break
        outputs.append(x)
    return tuple(outputs)

def minimax(n,known,queries,unknown):
    """Direct enumeration. Never constructs a trie or assumes that gaps must abstain."""
    worlds=list(product(range(n),repeat=len(unknown)))
    targets=[truth({**known,**dict(zip(unknown,w))},queries) for w in worlds]
    check(all(None not in y for y in targets),'not total')
    @lru_cache(None)
    def play(pool,budget):
        stable=sum(len({targets[i][j] for i in pool})==1 for j in range(len(queries)))
        if not budget or stable==len(queries):return stable
        best=stable
        for j in range(len(unknown)):
            groups={}
            for i in pool:groups.setdefault(worlds[i][j],[]).append(i)
            if len(groups)==1:continue
            outcome=min(play(tuple(group),budget-1) for group in groups.values())
            best=max(best,outcome)
            if best==len(queries):break
        return best
    entire=tuple(range(len(worlds)))
    curve=[]
    for k in range(len(unknown)+1):
        curve.append(play(entire,k))
        if curve[-1]==len(queries):break
    return curve,worlds,targets

def exhaustive_games():
    k=(0,'p')
    paths=[(k,(),{})]*2+[(k,('q',),{})]*3
    unknown=(k,)+tuple((x,'q') for x in range(4))
    curve,states,Y=minimax(4,{},paths,unknown)
    check(curve==[0,2,5]==frontier(paths)['known_budget_curve'],'repeated')
    count=0
    for b,guarantee in enumerate(curve):
        plan=agenda(paths,b)
        check(len(plan)==guarantee,'schedule')
        for state,y in zip(states,Y):
            out,no,cost=execute(paths,plan,{},dict(zip(unknown,state)).get)
            check(cost<=b and not no and out=={i:y[i] for i in plan},'execution')
            count+=1
    out,no,cost=execute(paths,range(len(paths)),{},lambda key:None)
    check(out=={} and cost==1 and no==tuple(range(len(paths))),'unavailable')
    c=[(k,('q','r'),{(1,'q'):0}),(k,('q','r'),{})]
    d={(0,'q'):0,(2,'q'):0,(1,'r'):0}
    unknown2=(k,(1,'q'),(0,'r'),(2,'r'))
    split,worlds,Y=minimax(3,d,c,unknown2)
    p=frontier(c)
    check(p['prefixes']==3 and p['context_bound']==4 and len(split)==5,'overlay counterexample')
    try:agenda(c,4)
    except ValueError:pass
    else:raise ValueError('unsafe context')
    collapsed,small,Y=minimax(2,{(0,'r'):0,(1,'r'):0},[(k,('r',),{})],(k,))
    check(collapsed==[1],'finite collapse')
    # One shared missing edge cannot ensure two incompatible immediate continuations.
    d={(0,'q'):0,(1,'r'):1}
    cases=[(k,('q',),{}),(k,('r',),{})]
    opts=(k,(0,'r'),(1,'q'))
    def sufficient(ss):
        return any(None not in truth({**d,**dict(zip(ss,v))},cases)
                   for v in product(range(2),repeat=len(ss)))
    possible=min(len(s) for s in subsets(opts) if sufficient(s))
    check(possible==2 and not existential(d,cases)['existential_tight'],'unattainable roots')
    return dict(repeated=dict(worlds=len(states),curve=curve,agenda_runs=count),
                divergent_overlay=dict(worlds=len(worlds),prefixes=3,context_bound=4,curve=split),
                finite_collapse=dict(worlds=len(small),curve=collapsed),
                incompatible=dict(first_keys=1,min_added_facts=possible),
                oracle_unavailable=dict(certified=0,refused=len(no),paid=cost))

def exhaustive_knapsacks():
    all_keys=(1,2,3)
    edges=list(subsets(all_keys))[1:]
    family_count=0;states=0
    for choices in subsets(edges):
        req=[set(h) for h in choices for _ in range(1+int(1 in h))]
        optimum=observed_curve(req)['coverage']
        direct=[0]*4
        for s in subsets(all_keys):
            cover=sum(e<=set(s) for e in req)
            for j in range(len(s),4):direct[j]=max(direct[j],cover)
            states+=1
        check(optimum==direct[:len(optimum)],'observed exact')
        family_count+=1
    k=(0,'p');k2=(1,'p')
    templates=[(k,()),(k,('a',)),(k,('a','b')),(k,('c',)),(k2,()),(k2,('a','b'))]
    forests=plans=0
    for selection in subsets(templates):
        g=[(u,s,{}) for u,s in selection for _ in range(1+int(len(s)%2==0))]
        tasks=[{(u,t[:i]) for i in range(len(t)+1)} for u,t,_ in g]
        possible=sorted(set().union(*tasks))
        exact=[0]*(len(possible)+1)
        for s in subsets(possible):
            attainable=sum(t<=set(s) for t in tasks)
            exact[len(s)]=max(exact[len(s)],attainable)
        check(exact==frontier(g)['known_budget_curve'],'forest exact')
        for b,v in enumerate(exact):
            chosen=agenda(g,b)
            check(len(chosen)==v and len(set().union(*(tasks[i] for i in chosen)))<=b,'plan')
            plans+=1
        forests+=1
    return dict(hypergraphs=family_count,candidate_subsets=states,forests=forests,plans=plans)

def main():
    return dict(games=exhaustive_games(),subsets=exhaustive_knapsacks())

if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True))
