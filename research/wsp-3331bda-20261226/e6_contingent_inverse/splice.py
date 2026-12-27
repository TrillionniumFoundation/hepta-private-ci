"""Exchange two subtrees at a reached history. Preserve the terminal-trace measure."""
from inverse import F,check,Counter

def exchange(p,left,right,h):
    def side(tree):
        k=[j for j,row in enumerate(tree) if row.path[:len(h)]==h]
        assert k and k==list(range(k[0],k[-1]+1))
        return tree[:k[0]],tree[k[0]:k[-1]+1],tree[k[-1]+1:]
    a,b,c=side(left)
    u,v,w=side(right)
    x=a+v+c
    y=u+b+w
    check(p,x)
    check(p,y)
    assert Counter(x+y)==Counter(left+right)
    return x,y

def shortlist(p,t,u):
    paths=set(check(p,t)[0])&set(check(p,u)[0])
    seen=set()
    for h in sorted(paths,key=lambda k:(len(k),k)):
        if not h:
            continue
        x,y=exchange(p,t,u,h)
        key=frozenset((x,y))
        if key==frozenset((t,u)) or key in seen:
            continue
        seen.add(key)
        yield h,x,y

def measure(plan):
    table=Counter()
    for w,t in plan:
        assert w>0
        for trace in t:
            table[trace]+=w
    return table

def repair(p,batch,ok,try_new):
    """One largest feasible donor per bad tree, up to three distinct pairs."""
    masses={t:w for w,t in batch}
    assert len(masses)==len(batch)
    pairs=[]
    for i,(amount,t) in enumerate(batch):
        if ok[t]:
            continue
        eligible=[u for u in masses if masses[u]>=amount and ok[u]]
        if not eligible:
            return None,pairs
        donor=max(eligible,key=masses.get)
        passed=False
        tried=0
        for h,x,y in shortlist(p,t,donor):
            if not (ok.get(x,False) or ok.get(y,False)):
                continue
            tried+=1
            for candidate in (x,y):
                if candidate not in ok:
                    ok[candidate]=try_new(candidate)
            if ok[x] and ok[y]:
                del masses[t]
                masses[donor]-=amount
                if not masses[donor]:
                    del masses[donor]
                for z in (x,y):
                    masses[z]=masses.get(z,F(0))+amount
                pairs.append(dict(slot=i,prefix=h,tried=tried))
                passed=True
                break
            if tried>=3:
                break
        if not passed:
            return None,pairs
    after=tuple((w,t) for t,w in masses.items())
    assert sum(w for w,t in after)==1 and len(after)<=len(batch)
    assert all(ok[t] for w,t in after) and measure(batch)==measure(after)
    return after,pairs
