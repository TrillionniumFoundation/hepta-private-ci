"""One-dimensional covering and untied-bias obstruction with exact finite comparisons."""
from source import *
from math import isqrt
from itertools import combinations
from functools import lru_cache

T=1<<48
CAP=F(isqrt(25*T*T//192),T)
TOL=F(1,1<<35)
MARGIN=F(GAP)

def clauses(task,tol=TOL):
    # Nominal E6 scores are measured dyadics. Row entries are integer differences.
    public={}
    for a,allowed,h,q,z in task.states:
        assert {4,5}<=set(allowed)
        for j in allowed:
            if j==a:
                continue
            key=tuple(int(a==i)-int(j==i) for i in (1,2,3))
            y=F(float(q[j]))-F(float(q[a]))+MARGIN-tol
            public[key]=max(public.get(key,y),y)
    return sorted(public.items())

def segment(task):
    a,b=F(0),CAP+TOL
    for row,d in clauses(task):
        sign=-sum(row)
        if not sign and d>0:
            return None,'fixed'
        if sign==1:
            a=max(a,d)
        elif sign==-1:
            b=min(b,-d)
    if a>b:
        return None,'radius' if a>CAP+TOL and b>=CAP else 'collision'
    return (a,b),'allowed'

def pierce(intervals):
    pending=sorted(intervals,key=lambda v:(v[1],v[0],v[2]))
    result=[]
    while pending:
        u,v,root=pending[0]
        pack=[(x,y,j) for x,y,j in pending if x<=v]
        pending=[(x,y,j) for x,y,j in pending if x>v]
        a=max(x for x,y,j in pack)
        b=min(y for x,y,j in pack)
        assert a<=b
        result.append((root,(a+b)/2,[j for x,y,j in pack]))
    return result

def rank_gap(t,actor,d):
    worst=F(0)
    states=check(t.p,t.tree)[0]
    for h,s in states.items():
        q=actor.predict(t.p,s)['q']
        p=BASE.predict(t.p,s)['q']
        for i in range(6):
            diff=F(q[i])-F(p[i])+(d if 1<=i<=3 else 0)
            worst=max(worst,abs(diff))
    return worst

@lru_cache(maxsize=None)
def inverse(rows):
    n=len(rows)
    a=[[F(sum(x*y for x,y in zip(r,s,strict=True))) for s in rows]+[F(i==j) for j in range(n)]
       for i,r in enumerate(rows)]
    for i in range(n):
        key=next((k for k in range(i,n) if a[k][i]),None)
        if key is None:
            return None
        a[i],a[key]=a[key],a[i]
        a[i]=[x/a[i][i] for x in a[i]]
        for k in range(n):
            if k!=i and a[k][i]:
                a[k]=[x-a[k][i]*y for x,y in zip(a[k],a[i],strict=True)]
    return [r[n:] for r in a]

def closest(task):
    rows=clauses(task)
    if any(not any(v) and b>0 for v,b in rows):
        return None
    rows=[(v,b) for v,b in rows if any(v)]
    for n in range(4):
        for selected in combinations(rows,n):
            labels=tuple(r for r,b in selected)
            inv=inverse(labels)
            if inv is None:
                continue
            multipliers=[sum(x*b for x,(r,b) in zip(u,selected,strict=True)) for u in inv]
            if any(x<0 for x in multipliers):
                continue
            y=tuple(sum((x*r[k] for x,r in zip(multipliers,labels,strict=True)),F(0)) for k in range(3))
            if all(sum(x*r[k] for k,x in enumerate(y))>=b for r,b in rows):
                return y
    return None

def study(tasks):
    tally=Counter()
    intervals=[]
    untied=Counter()
    for i,t in enumerate(tasks):
        row,status=segment(t)
        tally[status]+=1
        if row is not None:
            intervals.append((*row,i))
        y=closest(t)
        label='no_bias' if y is None else 'norm' if sum(x*x for x in y)>F(25,64) else 'possible'
        untied[label]+=1
        if row is not None:
            assert label=='possible'
    hits=pierce(intervals)
    witnesses=[]
    for root,x,ids in hits:
        d=F(float(x))
        actor,info=reload_actor(common(d))
        bad=[]
        gaps=[]
        mismatch=F(0)
        for j in ids:
            t=tasks[j]
            score=physical(t.p,actor,t.tree)
            mismatch=max(mismatch,rank_gap(t,actor,d))
            if score is None:
                bad.append(j)
            else:
                gaps.append(score)
        assert 2*mismatch<=TOL and d<=CAP and 3*d*d<=F(25,64)
        witnesses.append(dict(root=root,d=str(d),size=len(ids),rejected=bad,
                minimum=min(gaps) if gaps else None,deviation=str(mismatch),archive=info['archive']))
    return dict(count=len(tasks),tally=tally,untied=untied,hits=witnesses,
                disjoint=[[j,str(segment(tasks[j])[0][0]),str(segment(tasks[j])[0][1])] for j,d,a in hits])

if __name__=='__main__':
    tasks,_=data()
    d=study(tasks)
    print(d['tally'],d['untied'],len(d['hits']),[(z['size'],z['rejected']) for z in d['hits']],flush=True)
    print(record('intervals.json',d,sys.argv[1]))
