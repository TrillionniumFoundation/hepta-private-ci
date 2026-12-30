"""Finite witnesses and checks for the single-flip minimax proof in BIJECTION_ZH.md."""
from hashlib import sha256
from itertools import combinations,permutations
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import bijection as b
from bijection_eval import PIN,need

UNIVERSE=list(permutations(range(7)))


def distance(p,trace):
    return sum((p[i]==j)!=bool(v) for i,j,v in trace)


def rivals(history,limit):
    return [p for p in UNIVERSE if distance(p,history)<=limit]


def pair(t,i,j):
    a=list(t)
    a[i],a[j]=a[j],a[i]
    return tuple(a)


def lower_cost():
    caps={}
    for mask in range(128):
        marked=[(mask>>j)&1 for j in range(7)]
        k=sum(marked)
        forced=sum(1 for i,j in combinations(range(7),2) if not marked[i] and not marked[j])
        count=21+k+forced
        need(count==21+k+(7-k)*(6-k)//2,'cover count')
        caps[k]=count
    need(min(caps.values())==27,'protected lower bound')
    return dict(pairs=21,subsets=128,required_by_covered_rows=caps,
          truthful_robust_prefix=min(caps.values()),adversarial_lower_bound=1+min(caps.values()))


def adversary(lies):
    # Give a negative answer whenever at least one exact candidate allows it.
    candidates=list(UNIVERSE)
    s=b.Learner(lies)
    length=26 if lies else 20
    sizes=[]
    for step in range(length):
        i,j=s.next_query()
        allow_no=[p for p in candidates if p[i]!=j]
        value=not allow_no
        if allow_no:candidates=allow_no
        s.observe(value)
        sizes.append(s.counts())
        need(len(candidates)==s.counts()[0],'clean candidates')
        need(tuple(rivals(s.history,lies))==s.candidates(),'independent hamming replay')
        check=b.Learner.restore(json.loads(json.dumps(s.snapshot())))
        need(check.next_query()==s.next_query() and check.history==s.history and
             check.hia_rows()==s.hia_rows() and check.edits==s.edits,'snapshot replay')
    p=candidates[0]
    near=[pair(p,i,j) for i,j in combinations(range(7),2)
          if distance(pair(p,i,j),s.history)<=lies]
    need(near and distance(p,s.history)==0,'transposition witness')
    q=near[0]
    before=s.snapshot()
    prefix=s.history[:]
    # With one remaining query in a putative 27-query tree, answer for the rival.
    if lies:
        i,j=s.next_query()
        s.observe(q[i]==j)
    ambiguous=s.history[:]
    admissible=rivals(ambiguous,lies)
    need(p in admissible and q in admissible and s.next_query() is not None,'ambiguity')
    endings=[]
    for actual in (p,q):
        branch=b.Learner.restore(s.snapshot())
        i,j=branch.next_query()
        branch.observe(actual[i]==j)
        need(branch.mapping()==actual and branch.calls==(28 if lies else 21),'one more answer')
        endings.append(dict(query=[i,j],answer=int(actual[i]==j),mapping=actual,
            errors=[index for index,(row,col,a) in enumerate(branch.history,1) if (actual[row]==col)!=a]))
    return dict(truthful_prefix=prefix,counts=sizes,after=len(ambiguous),first=p,second=q,
        extra=ambiguous[len(prefix):],compatible=len(admissible),needs_next=endings,
        snapshots=len(before['history']))


def counter():
    # Flip both comparisons of the final two choices. No contradiction is visible.
    actual=(6,5,4,3,2,0,1)
    s=b.Learner(1)
    while s.next_query() is not None:
        i,j=s.next_query()
        s.observe((actual[i]==j)^(s.calls in (25,26)))
    need(s.mapping()!=actual and distance(actual,s.history)==2,'two-flip example')
    need(distance(s.mapping(),s.history)==0 and s.syndrome is None,'plausible alternative')
    return dict(target=actual,wrong_at=[26,27],trace=s.history,reported=s.mapping(),
                reported_distance=distance(s.mapping(),s.history),detected_syndrome=s.syndrome)


def checks():
    failures=0
    s=b.Learner()
    for item in (2,-1,0.0,'1',None):
        try:s.observe(item)
        except ValueError:failures+=1
    need(s.calls==0 and s.next_query()==(0,0),'reject invalid input')
    for broken in [dict(version=1,lies=1,history=[[0,1,1]]),dict(version=1,lies=1,history=[[1,0,1]]),
                   dict(version=0,lies=1,history=[]),dict(version=1,lies=1,history=[[0,0,0]]*29)]:
        try:b.Learner.restore(broken)
        except ValueError:failures+=1
    try:s.mapping()
    except RuntimeError:failures+=1
    need(failures==10,'defensive checks')
    return failures


def main():
    need(sha256((ROOT/'bijection.py').read_bytes()).hexdigest()==PIN,'model')
    return dict(learner=PIN,script=sha256(Path(__file__).read_bytes()).hexdigest(),
        lower_cost=lower_cost(),no_lie=adversary(0),one_lie=adversary(1),
        double_flip_failure=counter(),invalid_uses_rejected=checks(),service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
