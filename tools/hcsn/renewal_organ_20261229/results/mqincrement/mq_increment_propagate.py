from mq_increment_core import *

def conditions(F,k):
    a=F.G
    pools=[(j,x,F.cache[x]) for j,x in enumerate(F.slots) if F.weight(x)<x.bit_count()]
    global_clique=clique(a,(1<<len(a))-1)
    if global_clique.bit_count()==k:pools.append((-1,(1<<len(a))-1,global_clique))
    return pools

def close(a,pools,omit=frozenset()):
    n=len(a)
    owner=list(range(n));members=[1<<i for i in range(n)];adj=a.copy()
    reasons=[set() for _ in a];links=0
    while True:
        before=links
        for j,group,witness in pools:
            if j in omit:continue
            anchors=tuple(b.bits(witness))
            for v in b.bits(group^witness):
                x=owner[v]
                if members[x]&witness:continue
                options=[owner[y] for y in anchors if not adj[x]&members[owner[y]]]
                if len(options)>1:continue
                why=set(reasons[x]);why.add(j)
                for y in anchors:
                    if adj[x]&members[owner[y]]:why|=reasons[owner[y]]
                why.discard(-1)
                if not options:
                    return why,owner,links
                z=options[0]
                for i in b.bits(members[z]):owner[i]=x
                members[x]|=members[z];members[z]=0;adj[x]|=adj[z]
                reasons[x]|=why|reasons[z]
                links+=1
        if links==before:return None,owner,links

def reduced_case(name,base,rows):
    k={'all':12,'line0':9,'line1':6,'line2':4}[name]
    live,removed,offset=kernel(base,rows,k)
    small=[rows[i] for i in live]
    F=Floors(base,small)
    pools=conditions(F,k)
    return F,k,offset,pools
