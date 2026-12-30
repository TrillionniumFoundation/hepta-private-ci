from mq_increment_input import *

def kernel(base,rows,k):
    # Irrelevant row if all affected keys either force this row's own
    # color or have a nonneighbor with a superset of all relevant demands.
    G,_=b.graph(rows)
    groups,must,avoid=encode(base,rows)
    live=(1<<len(rows))-1;removed=[];offset=0
    while True:
        was=live
        for i in sorted(b.bits(live),key=lambda i:(must[i].bit_count(),(G[i]&live).bit_count(),i)):
            nbr=G[i]&live;selfbit=1<<i
            others=(live^selfbit)&~nbr
            needed=[key for key in b.bits(must[i]) if groups[key]&others]
            fixed=must[i].bit_count()-len(needed)
            if not needed and nbr.bit_count()<k:
                live^=selfbit;removed.append((i,None));offset+=fixed;continue
            if nbr:
                pivot=min(b.bits(nbr),key=lambda j:(G[j]&live).bit_count())
                others&=G[pivot]
            for key in needed:others&=groups[key]
            for j in b.bits(others):
                if not nbr&~G[j]:
                    live^=selfbit;removed.append((i,j));offset+=fixed;break
        if was==live:break
    return list(b.bits(live)),removed,offset

def expand(rows,live,removed,colors,k):
    G,_=b.graph(rows)
    result=[-1]*len(rows)
    for i,c in zip(live,colors,strict=True):result[i]=c
    for i,j in reversed(removed):
        if j is None:
            busy={result[v] for v in b.bits(G[i])}
            result[i]=next(c for c in range(k) if c not in busy)
        else:result[i]=result[j]
    b.merge_groups(rows,result)
    return result

def clique(G,mask):
    # Maximum clique by elementary color pruning.
    best=0
    def visit(core,candidates):
        nonlocal best
        if core.bit_count()>best.bit_count():best=core
        if core.bit_count()+candidates.bit_count()<=best.bit_count():return
        order=[];remaining=candidates;c=0
        while remaining:
            c+=1;possible=remaining
            while possible:
                x=possible&-possible;i=x.bit_length()-1
                remaining^=x;possible&=~(x|G[i])
                order.append((x,i,c))
        for x,i,count in reversed(order):
            if core.bit_count()+count<=best.bit_count():return
            visit(core|x,candidates&G[i])
            candidates^=x
    visit(0,mask)
    return best

class Floors:
    def __init__(self,base,rows):
        self.G,_=b.graph(rows)
        self.slots=sorted(encode(base,rows)[0])
        self.cache={}
    def weight(self,mask):
        if mask not in self.cache:
            self.cache[mask]=clique(self.G,mask)
        return self.cache[mask].bit_count()
    def gain(self,x,y):
        a=self.slots[x];v=self.slots[y];u=a&v
        if u in (0,a,v):return 0
        return self.weight(a|v)+self.weight(u)-self.weight(a)-self.weight(v)
