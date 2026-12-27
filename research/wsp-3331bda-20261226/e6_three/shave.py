"""Tighten local obstructions by removing low-multiplier tasks and projecting again."""
from hit import *

def proposal(tab,ids):
    steps=relax(tab.B,ids,6)
    if steps is None:return None
    tab2=np.repeat(np.array(ids),tab.offset[list(ids)])
    weight=Counter()
    for line in steps:
        for i,w in line:
            weight[int(tab2[i%len(tab2)])]+=w
    rank=[t for t in sorted(ids[:-1],key=lambda q:(weight[q],q))]
    return steps,rank,sum(not weight[t] for t in rank)

def shaved(tab,k,j,removed):
    key=k,j,tuple(sorted(removed))
    init=tab.obstruction(k,j,removed)
    if init is None:return None
    keep=list(init[0])
    proof=None
    for _ in range(6):
        candidate=proposal(tab,keep+[j])
        if candidate is None:break
        steps,ranking,dropped=candidate
        if dropped>=1:
            keep=[a for a in keep if a not in ranking[:dropped]]
            continue
        v=confirm([tab.tasks[i] for i in keep+[j]],steps)
        if v is None:break
        proof=tuple(keep),steps,v
        if len(keep)<=4:break
        for pct in (.3,.15):
            q=max(int(len(keep)*pct),1)
            ids=[a for a in keep if a not in ranking[:q]]
            if proposal(tab,ids+[j]) is not None:
                keep=ids
                break
        else:break
    if proof is None:
        total=tuple(i for i in tab.core[k] if i not in removed)
        return total,init[1],init[2]
    return proof

def chain(tab,k,j,cap,rounds):
    edges=[]
    found=[]
    budget=0
    while budget<=cap and len(edges)<rounds:
        selected=transversal(edges,budget)
        if selected is None:
            budget+=1
            continue
        proof=shaved(tab,k,j,selected)
        if proof is None:
            return budget,found,selected
        ids,steps,v=proof
        edges.append(ids)
        found.append((ids,steps,v))
    return budget,found,None

if __name__=='__main__':
    tasks,_=data()
    tab=Locks(tasks,'escape')
    for j in map(int,sys.argv[3:]):
        for k in range(3):
            st=clock()
            b,e,a=chain(tab,k,j,int(sys.argv[1]),int(sys.argv[2]))
            print('shaved',j,k,b,len(e),min(len(u) for u,v,w in e),
                max(len(u) for u,v,w in e),a,(clock()-st)*1.e-9,flush=True)
