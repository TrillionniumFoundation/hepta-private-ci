"""Two fixed views of the same synthetic tasks, direct-only and randomized audits."""
from .owner import H,N,STAMPS,CASES,check

FAST=[-547508298,-5827758,788879,348252003]
CLOSE=[404880972,6912605,-876331,-679369426]
DIRECT=[-36673747,4878669]
EARLY=[367375068,-57693317]
CUT=10085809110
ALL=range(5)


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def start():
    return [[0,0] for _ in range(6)]


def advance(rows,prior):
    updated=[]
    for k,states in enumerate(prior):
        p=[sum(d[0][j] for i,d in enumerate(rows) if i!=k) for j in range(4)]
        a=[sum(d[1][j] for i,d in enumerate(rows) if i!=k) for j in range(2)]
        def one(old,u,v):
            if old:
                return old
            if max(dot(u,FAST),dot(v,DIRECT))>=CUT:
                return 1
            return -1 if max(dot(u,CLOSE),dot(v,EARLY))>=CUT else 0
        updated.append([one(states[0],p,a),one(states[1],p[::-1],a[::-1])])
    return updated


def settled(state):
    return all(x*y!=0 for x,y in state)


def choices(state):
    return [int(x==1)-int(y==1) for x,y in state]


def analyze(data,extra=None):
    check(len(data)==5 and all(set(d)==set(CASES) for d in data))
    check(extra is None or len(extra)==5)
    schedule=[{} for _ in ALL]
    report={}
    for name in CASES:
        series=[d[name] for d in data]
        for p,a,b in series:
            check(len(p)==4 and len(a)==2 and len(b)==len(STAMPS))
            check(all(type(x) is int and x>=0 for x in p+a+b))
            check(sum(p)<=N and sum(a)<=H and (sum(p)==N or sum(a)==H))
            check(0<=a[0]-p[0]<=p[1] and 0<=a[1]-p[3]<=p[2])
            for j,hits in enumerate(b):
                check(0<=hits-(b[j-1] if j else 0)<=STAMPS[j]-(STAMPS[j-1] if j else 0))
        blind=start()
        for j,n in enumerate(STAMPS):
            blind=advance([([0]*4,[n-b[j],b[j]]) for p,a,b in series],blind)
            if settled(blind):
                break
        first=advance(series,start())
        audits=sum(sum(a) for p,a,b in series)
        proxy=sum(sum(p) for p,a,b in series)
        due=not settled(first) and audits<5*H
        final=None if due else first
        if due:
            for i,(_,a,_) in enumerate(series):
                schedule[i][name]=H-sum(a)
            if extra is not None:
                updated=[]
                for i,(p,a,_) in enumerate(series):
                    v=extra[i][name]
                    check(len(v)==2 and all(type(x) is int and x>=0 for x in v)
                          and sum(v)==schedule[i][name])
                    updated.append((p,[a[j]+v[j] for j in range(2)]))
                final=advance(updated,first)
        report[name]=dict(direct=choices(blind),direct_reads=5*n,proxies=proxy,
                          audits=audits,paid=5*H if due else audits,first=first,
                          test=None if final is None else choices(final),
                          invalid=name=="bad_truth",additional=due)
    if extra is not None:
        check(len(extra)==5 and all(set(extra[i])==set(schedule[i]) for i in ALL))
    return dict(report=report,schedule=schedule,production=False,payment=False)
