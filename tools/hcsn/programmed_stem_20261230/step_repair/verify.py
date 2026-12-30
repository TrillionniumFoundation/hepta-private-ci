"""Independent semantic oracle: enumerate every inclusion-maximal consistent subgraph."""
from itertools import product,combinations
from model import trial,paths,Local,describe,need,BITS
from field import direct
import json


def oracle(edges,n):
    qs=list(product(range(n),repeat=2))
    def consistent(es):
        return all(direct(es,(i,i))!='conflict' for i in range(n))
    out={q:set() for q in qs}
    number=0
    for mask in range(1<<len(edges)):
        sub=[e for i,e in enumerate(edges) if mask>>i&1]
        if not consistent(sub):continue
        if any(not (mask>>i&1) and consistent(sub+[e]) for i,e in enumerate(edges)):continue
        for q in qs:out[q].add(direct(sub,q))
        number+=1
    return out,number


def verify(edges,n):
    candidates,count=oracle(edges,n)
    w=Local(edges)
    for q,all_offsets in candidates.items():
        support,_=paths(edges,q)
        computed={(x,y) for x,y,_ in support} or {'disconnected'}
        need(computed==all_offsets)
        names=set(map(describe,all_offsets))
        expected=next(iter(names)) if len(names)==1 else 'conflict'
        need(trial(edges,q)[0]['unanimous']==expected==w.ask(q))
    return count


def main():
    orders=reads=repairs=0
    def collect(e,n):
        nonlocal orders,reads,repairs
        repairs+=verify(e,n)
        orders+=1
        reads+=n*n
    for n,choices in [(3,[None,*product((-1,0,1),repeat=2)]),(4,[None,(-1,0),(1,0),(0,1)])]:
        pairs=list(combinations(range(n),2))
        for row in product(choices,repeat=len(pairs)):
            collect([(*e,*v) for e,v in zip(pairs,row,strict=True) if v is not None],n)
    for e in [[(0,1,0,0),(0,1,-1,0),(1,2,1,0)],[(0,0,1,0),(1,2,0,1)],
              [(0,1,0,1),(0,1,0,1),(0,1,1,1),(1,2,-1,0)]]:
        collect(e,3)
    base=[(0,1,1,0),(1,2,1,0),(0,2,1,0),(3,0,0,1)]
    answer,_=trial(base,(0,2))
    need(answer['exact']=='conflict' and answer['unanimous']=='right')
    need(trial(base,(3,0))[0]['exact']=='above')
    prior=Local(base)
    need(prior.ask((0,2))=='right' and prior.ask((2,0))=='left')
    after=Local(base+[(0,2,-1,0)])
    need(after.ask((0,2))=='conflict' and prior.ask((0,2))=='right')
    dense=[(i,j,1,0) for i,j in combinations(range(10),2)]
    prediction,m=trial(dense,(0,1))
    need(m['budget'] and set(prediction.values())=={'conflict'})
    return dict(graphs=orders,queries=reads,consistent_maximals=repairs,budget_stop=m,stale_refused=True)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
