"""Repack fixed models by reassigning tasks that contributed active rows."""
from source import *
from steer import concat,solve4,pack,system4,deficit
from native import nnls

def priority(B):
    norms=[]
    for j,p in enumerate(B):
        x,steps=solve4(p)
        norms.append((1. if x is None else np.linalg.norm(x),j))
    return [j for v,j in sorted(norms,reverse=True)]

def feasible(B,g):
    active=[]
    parts=concat(B,g)
    q,r=solve4(parts,conflict=active)
    if q is not None:
        return q,[]
    # return active tasks from the violated subsystem, most recent first
    tab=np.repeat(g,[len(B[t][0]) for t in g])
    seen=set()
    candidates=[]
    for i in active[::-1]:
        j=int(tab[i])
        if j not in seen and j!=g[-1]:
            seen.add(j)
            candidates.append(j)
    return None,candidates

def insert(B,g,j,fixed,rng,budget):
    q,choices=feasible(B,g+[j])
    if q is not None:
        return q,[]
    if not budget:
        return None,[]
    order=[k for k in choices if k not in fixed]
    if len(order)>4:
        tail=order[3:]
        rng.shuffle(tail)
        order=order[:3]+tail
    failures=[]
    best=None
    for a in order[:6]:
        ok,v=feasible(B,[t for t in g if t!=a]+[j])
        if ok is not None:
            val=float(ok@ok)
            if best is None or val<best[0]:
                best=val,a,ok
            if val<.325:
                break
        else:
            failures.append((a,v))
    if best is not None:
        return best[2],[best[1]]
    if budget<2:
        return None,[]
    for a,r in failures[:3]:
        for c in [t for t in r if t not in fixed][:3]:
            ok,_=feasible(B,[t for t in g if t!=a and t!=c]+[j])
            if ok is not None:
                return ok,[a,c]
    return None,[]

def discover(B,k,steps=80,seed=22):
    order=priority(B)
    sets,X,bad=pack(B,order,k)
    rng=np.random.default_rng(seed)
    stay={}
    previous={}
    best=len(bad)
    print(k,'start',best,flush=True)
    for i in range(steps):
        if not bad:
            return sets,X,i
        j=bad.pop(0)
        possible=[]
        for u,g in enumerate(sets):
            x=X[u]
            if max(deficit(x,B[j]))<0:
                possible.append((0,-1.,u,x,[]))
                break
            if previous.get(j)==u:
                continue
            fixed={a for a,n in stay.items() if n>=i}
            d,ids=insert(B,g,j,fixed,rng,1)
            if d is not None:
                possible.append((len(ids),float(d@d-x@x),u,d,ids))
                if not ids:
                    break
        if not possible:
            for u,g in enumerate(sets):
                if previous.get(j)==u:
                    continue
                fixed={a for a,n in stay.items() if n>=i}
                d,ids=insert(B,g,j,fixed,rng,2)
                if d is not None:
                    possible.append((len(ids),float(d@d-X[u]@X[u]),u,d,ids))
        if not possible:
            previous[j]=-1
            bad.append(j)
            continue
        _,_,w,y,pop=min(possible,key=lambda a:(a[0],a[1]))
        X[w]=y
        sets[w]=[n for n in sets[w] if n not in pop]+[j]
        stay[j]=i+k+2
        for a in pop:
            previous[a]=w
        bad+=pop
        if len(bad)<best or i%10==0:
            best=min(best,len(bad))
            print(k,i,'residual',len(bad),best,flush=True)
    if not bad:
        return sets,X,steps

def witness(tasks,groups,vectors=None):
    actor_list=[]
    for i,g in enumerate(groups):
        if vectors is None:
            x,detail=solve4(concat([system4(t) for t in tasks],g))
        else:
            x=vectors[i]
        actor,info=reload_actor(x.reshape(4,49))
        result=[physical(tasks[k].p,actor,tasks[k].tree) for k in g]
        assert None not in result
        actor_list.append(dict(ids=g,receipt=info,gap=min(result)))
    assert sorted(j for g in groups for j in g)==list(range(len(tasks)))
    return actor_list

if __name__=='__main__':
    tasks,_=data()
    B=[system4(t) for t in tasks]
    for k,steps in [(4,65),(3,100)]:
        start=clock()
        z=discover(B,k,steps)
        print('end',k,z is not None,(clock()-start)/1.e9,flush=True)
        if z is not None:
            groups,x,it=z
            direct=witness(tasks,groups,x)
            print(record('search_'+str(k)+'.json',dict(steps=it,pieces=direct),'run'),flush=True)
