"""Independent count and certificate checks, standard library only."""
import hashlib
from itertools import permutations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(condition, label):
    if not condition:
        raise ValueError(label)


def popdiff(left, right):
    return (left ^ right).bit_count()


def verify_probes(n,k,receipts,allowed):
    possible = [b for b in range(1<<n) if b.bit_count()==k and b in allowed]
    for m,r in receipts:
        check(type(m)==int and 0 <= m < (1<<n) and -1<=r<=1,"action/reward")
        if len(possible)==1:
            check(m==possible[0] and r==1,"no-probe shortcut")
        possible = [b for b in possible if (n-2*popdiff(b,m))/n==r]
    check(len(possible)==1,"non-identification")
    return possible[0]


def compatible(q,L,reps,exclusions):
    # Exhaustively construct injective assignments under the PREVIOUS table.
    def leader(i):
        return reps[i] if i < len(reps) else i
    left,right = list(map(leader,q)),list(map(leader,L))
    check(len(set(left))==len(left) and len(set(right))==len(right),"ambiguous class")
    result = set()
    for idx in permutations(range(len(L)),len(q)):
        chosen = [right[j] for j in idx]
        if any((x,y) in exclusions or (x!=y and (x in right or y in left))
               for x,y in zip(left,chosen)):
            continue
        result.add(sum(1<<i for i in idx))
    return result


def positive_closure(samples, n):
    # Work with explicit partitions rather than the production union routine.
    blocks = [{i} for i in range(n)]
    while True:
        rep = {x:min(b) for b in blocks for x in b}
        neg = set()
        problems = []
        for q,L,answer in samples:
            Q = {rep[x] for x in q}
            Y = {rep[x] for i,x in enumerate(L) if (answer>>i)&1}
            C = {rep[x] for x in L}
            check(len(Q)==len(Y)==len(q) and len(C)==len(L),"class collision")
            for s in (Q,C):
                neg.update((x,y) for x in s for y in s if x!=y)
            for x in Q:
                for y in C-Y:
                    check(x!=y,"contradiction")
                    neg.update([(x,y),(y,x)])
            problems.append((sorted(Q-Y),sorted(Y-Q)))
        merges = set()
        for A,B in problems:
            matches = [set(zip(A,p)) for p in permutations(B) if not any(t in neg for t in zip(A,p))]
            check(bool(matches),"no assignment")
            merges.update(set.intersection(*matches))
        if not merges:
            return [rep[i] for i in range(n)],neg
        for x,y in sorted(merges):
            subset = [b for b in blocks if x in b or y in b]
            if len(subset)>1:
                blocks = [b for b in blocks if x not in b and y not in b]
                blocks.append(set.union(*subset))


def verify():
    data = json.loads((HERE/"alias_results.json").read_bytes())
    check(data["freeze"]==hashlib.sha256((HERE/"ALIAS_FROZEN.sha256").read_bytes()).hexdigest(),"wrong freeze")
    last = data["initial"]
    seen=[]; archive=[]; reps=[]; neg=set()
    runs = clicks = 0
    generations=data["training"]
    check(len(generations)==4,"generations")
    for step,g in enumerate(generations):
        names=g["weights"]["vocabulary"]
        check(names[:len(seen)]==seen and len(names)==len(set(names))==g["names"],"name changes")
        seen=names
        check(len(g["records"])==48 and g["exchange"]["restored"]==last,"rollback")
        previous=runs
        for j,(seed,q,L,trace) in enumerate(g["records"]):
            check(seed==4313170+48*step+j,"practice seed")
            check(all(0<=i<len(names) for i in q+L),"dictionary")
            truth=verify_probes(len(L),len(q),trace,compatible(q,L,reps,neg))
            archive.append((q,L,truth))
            runs+=len(trace)
            clicks+=sum(1+m.bit_count() for m,_ in trace)
        check(g["queries"]["both"]==runs-previous,"actual vs predicted probes")
        prior=reps+list(range(len(reps),len(names)))
        reps,neg=positive_closure(archive,len(names))
        check(reps==g["weights"]["row_ids"] and len(set(reps))==g["classes"],"closure")
        check(sum(x!=y for x,y in zip(prior,reps))==g["exchange"]["changed_rows"],"delta")
        complete=reps+list(range(len(names),256))
        # Reconstruct the published binary readout and signed eligibility tables.
        expected=bytes(x==y for x in complete for y in complete)
        signed=bytes(255 if (x,y) in neg else 0 for x in complete for y in complete)
        check(hashlib.sha256(expected).hexdigest()==g["exchange"]["table_sha256"],"hit map")
        check(hashlib.sha256(signed).hexdigest()==g["weights"]["editor_i8"],"exclusions")
        last=g["exchange"]["full_sha256"]
    check(runs==data["counts"]["train_episodes"] and clicks==data["counts"]["train_hia_calls"],"train")
    h=data["held"]
    check(len(h["trials"])==h["total"]==96,"held count")
    stats={k:[0,0,0] for k in h["stats"]}
    for i,(seed,pred,scores,trace) in enumerate(h["trials"]):
        check(seed==5260770+i and set(pred)==set(scores)==set(stats),"held identity")
        check(pred["static_graph"]==pred["g4"],"equality control")
        # n and k were not written in held receipts. Recover *all* possible
        # (n, Y) pairs compatible with the probes AND every score.
        observations = list(trace)+[(p,scores[k]) for k,p in pred.items()]
        possible=[(n,y) for n in range(2,7) for y in range(1,(1<<n)-1)
                  if all(0<=m<(1<<n) and (n-2*popdiff(m,y))/n==r for m,r in observations)]
        check(possible, "impossible joint rewards")
        runs+=len(observations)
        clicks+=sum(m.bit_count()+1 for m,_ in observations)
        for k,m in pred.items():
            stats[k][0]+=int(scores[k]==1)
            stats[k][1]+=m.bit_count()+1
            stats[k][2]+=int(scores[k]<1)
    for k,(ok,steps,fail) in stats.items():
        check(ok+fail==96 and ok==h["stats"][k]["perfect"] and steps==h["stats"][k]["clicks"],k)
    check(runs==data["counts"]["episodes"] and clicks==data["counts"]["hia_calls"],"test")
    return dict(episodes=runs,actions=clicks,archive=len(archive),held=96,words=len(seen),
                inferred_groups=len(set(reps)),versions=1+len(generations))


if __name__=="__main__":
    print(json.dumps(verify(), sort_keys=True))
