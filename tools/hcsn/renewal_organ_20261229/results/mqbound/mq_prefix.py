"""Finite open-action certificates. No corpus access or label inputs."""
from collections import Counter,defaultdict
from math import prod

def check(ok,message):
    if not ok:raise ValueError(message)

def action_key(edits,word):
    """Restriction of an overlay to the listed relation names."""
    use=set(word)
    return tuple(sorted((k,v) for k,v in edits.items() if k[1] in use))

def language(gaps):
    """gaps contains triples (first absent key, residual ordered relations, overlay)."""
    nodes=set();ctx=set();ends=Counter()
    for k,tail,edits in gaps:
        check(k not in edits,'first key must be unclaimed')
        for i in range(len(tail)+1):
            prefix=tail[:i]
            node=(k,prefix)
            nodes.add(node)
            ctx.add((node,action_key(edits,prefix[:-1])))
        ends[k,tail]+=1
    return nodes,ctx,ends

def combine(a,b):
    """Max-plus convolution, index = budget, value = best additional count."""
    d=[0]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):
            if x+y>d[i+j]:d[i+j]=x+y
    for i in range(1,len(d)):
        if d[i-1]>d[i]:d[i]=d[i-1]
    return d

def frontier(gaps,available=None):
    """Return the exact minimax answer curve only under the stated hypotheses.
    Distinct-key calls cost 1. No graph completion is constructed here.
    """
    nodes,ctx,ends=language(gaps)
    children=defaultdict(list);roots=[]
    for k,z in nodes:
        if z:children[k,z[:-1]].append((k,z))
        else:roots.append((k,z))
    def solve(node):
        best=[ends[node]]
        for child in children[node]:best=combine(best,solve(child))
        return [0]+best
    curve=[0]
    for root in roots:curve=combine(curve,solve(root))
    n=len(nodes);r=len(ends)
    check(len(curve)==n+1 and curve[-1]==len(gaps),'forest')
    out=dict(first_keys=len(roots),prefixes=n,context_bound=len(ctx),
             distinct_ends=r,known_budget_curve=curve)
    if available is not None:
        check(available>n,'insufficient simultaneously fresh states')
        # Assign inner-only nodes first. Terminals may also be intermediate nodes.
        left=available-(n-r)
        cardinality=prod(left-j for j in range(r))
        out.update(answer_bits_lower=(cardinality-1).bit_length(),
                   curve_exact=(len(ctx)==n))
    return out

def agenda(gaps,budget):
    """One optimal subset based only on path descriptions, never on the answers."""
    nodes,context,ends=language(gaps)
    check(budget>=0 and len(nodes)==len(context),'need homogeneous preceding actions')
    children=defaultdict(list);roots=[]
    for k,z in sorted(nodes):
        if z:children[k,z[:-1]].append((k,z))
        else:roots.append((k,z))
    def merge(left,right):
        out={}
        for i,(a,v) in left.items():
            for j,(b,w) in right.items():
                if i+j>budget:continue
                if i+j not in out or out[i+j][0]<a+b:
                    out[i+j]=(a+b,v|w)
        return out
    def solve(node):
        d={1:(ends[node],frozenset([node]))} if budget else {}
        for c in children[node]:d=merge(d,solve(c))
        d[0]=(0,frozenset())
        return d
    out={0:(0,frozenset())}
    for r in roots:out=merge(out,solve(r))
    k=min(out,key=lambda j:(-out[j][0],j))
    selected=out[k][1]
    return tuple(i for i,(u,t,_) in enumerate(gaps) if (u,t) in selected)

def execute(gaps,chosen,known,ask):
    """Offline in-memory interface. ask((state,relation)) must supply one *true*
    shared immutable total transition. A None response is not a certified answer.
    Returns resolved endpoints, refused request indices and paid key count.
    """
    seen={};out={};abstain=[]
    for i in chosen:
        k,z,edits=gaps[i]
        x=k[0]
        for p in (k[1],)+z:
            key=x,p
            if key in edits:x=edits[key]
            elif key in known:x=known[key]
            else:
                if key not in seen:seen[key]=ask(key)
                x=seen[key]
            if x is None:break
        if x is None:abstain.append(i)
        else:out[i]=x
    return out,tuple(abstain),len(seen)

def observed_curve(requirements):
    """Maximal gain from an actual finite list of pre-existing background facts.
    No arbitrary targets or endpoint correctness labels are used.
    """
    weight=Counter(frozenset(t) for t in requirements)
    vertices=set().union(*weight.keys())
    involved={u:set() for u in vertices}
    for e in weight:
        check(len(e)>0,'empty requirement')
        for k in e:involved[k].update(e)
    unseen=set(vertices);sizes=Counter();dp=[0]
    while unseen:
        seed=unseen.pop()
        todo=[seed];block={seed}
        while todo:
            nbr=involved[todo.pop()]&unseen
            unseen-=nbr;block|=nbr;todo.extend(nbr)
        sizes[len(block)]+=1
        check(len(block)<=18,'component budget')
        order=list(block)
        best=[0]*(len(block)+1)
        terms=[(e,w) for e,w in weight.items() if e<=block]
        for mask in range(1<<len(block)):
            chosen={v for j,v in enumerate(order) if (mask>>j)&1}
            value=sum(w for e,w in terms if e<=chosen)
            best[len(chosen)]=max(best[len(chosen)],value)
        dp=combine(dp,best)
    check(dp[-1]==len(requirements) and len(dp)==len(vertices)+1,'subset')
    return dict(support=len(vertices),component_sizes=dict(sizes),coverage=dp)

def existential(known,gaps):
    """Certify if exactly one added fact per distinct first missing key COULD
    structurally suffice for some completion. Never emits or inserts a value.
    """
    blocks=defaultdict(list);domains=defaultdict(set)
    for x,p in known:domains[p].add(x)
    for k,t,e in gaps:blocks[k].append((t,e))
    def criterion(y,items,terminal_allowed):
        for word,c in items:
            x=y
            for idx,p in enumerate(word):
                k=x,p
                x=c.get(k,known.get(k))
                if x is None:
                    if idx+1==len(word) and k in terminal_allowed:break
                    return False
        return True
    easy=set();unproven=set();direct_count=Counter()
    for k,items in blocks.items():
        tails=[(t,e) for t,e in items if t]
        if not tails:
            direct_count['no_tail']+=1;easy.add(k);continue
        u,c=tails[0]
        possible=domains[u[0]]|{x for x,p in c if p==u[0]}
        witnesses=sum(criterion(y,tails,set()) for y in possible)
        direct_count[str(min(witnesses,2))]+=1
        if witnesses:easy.add(k)
        else:unproven.add(k)
    anchored=0
    for k in unproven:
        a,c=next((t,e) for t,e in blocks[k] if t)
        possible=domains[a[0]]|{x for x,p in c if p==a[0]}|{x for x,p in easy if p==a[0]}
        anchored+=int(any(criterion(y,blocks[k],easy) for y in possible))
    return dict(lower=len(blocks),direct=dict(direct_count),reuse_last_key=anchored,
                existential_tight=len(easy)+anchored==len(blocks))
