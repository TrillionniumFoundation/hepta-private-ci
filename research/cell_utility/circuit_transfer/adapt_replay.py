"""Expected utility in a public, teacher-forced, exogenous-history online replay."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import sys

import adapt_graph as r
import swap_data as data
from adapt_graph import FAST,SLOW,DEN,SCALE,V,J,G,check

HERE = Path(__file__).resolve().parent
METHODS = (("fast",FAST,1,False),("slow",SLOW,1,False),("leader",0,1,False),
           ("delay",FAST,4,False),("reverse",FAST,1,True))


def task(four):
    wire,shifted = r.feedback(four)
    scores = [[Q() for _ in J] for _ in V]
    hits = [[0 for _ in J] for _ in V]
    finished = []
    for i,ep in enumerate(four):
        ok = [[True for _ in J] for _ in V]
        counts = [[0 for _ in V] for _ in V]
        for v in ep:
            for j in r.OTHER[i]:
                counts[v&3][j] += r.hit(v,i,j)
        exposure = Counter(v&3 for v in ep)
        for k in V:
            for j,g in enumerate(G):
                n = counts[k][g[i]]
                scores[k][j] += Q(n,4*len(ep))
                hits[k][j] += n
                ok[k][j] = n==exposure[k]
        finished.append(ok)
    return wire,scores,hits,finished,shifted


def dot(p,vector):
    return sum((p[j]*vector[j] for j in J),Q())


def evidence(records):
    best = sum(max(sum(d[1][k][j] for d in records) for j in J) for k in V)
    norm = Q()
    for *_,row in records:
        for v in row:
            norm += Q(9*sum(n*n for n in v)-sum(v)**2,9*DEN**2)
    return best,norm


def replay(records,L,delay,back,oracle,norm,frames=None):
    router = r.Router(L,delay)
    score,hits,perfect = Q(),Q(),Q()
    nonzeros = 0
    steps = len(records)
    fingerprint = sha256()
    for j,trial in enumerate(reversed(records) if back else records):
        # No utility for task j is read until after the four policies have been set.
        p = router.forecast()
        if frames is not None and L:
            for sums in router.sums:
                frames.append((tuple(sums),L))
        wire,truth,success,whole,_ = trial
        for k in V:
            score += dot(p[k],truth[k])
            hits += dot(p[k],success[k])
            nonzeros += sum(x>0 for x in p[k])
        for ok in whole:
            perfect += prod(dot(p[k],ok[k]) for k in V)
        fingerprint.update(repr(p).encode("ascii"))
        router.commit(j,wire)
    result = dict(mean=str(score/steps),hits=str(hits),episodes=str(perfect),
                  active=nonzeros,forecast=fingerprint.hexdigest(),regret=str((oracle-score)/steps))
    if delay==1 and L:
        rate = Q(DEN,L)
        bound = Q(16,9)/rate + rate*norm/2 + Q(4*steps,SCALE)
        check(oracle-score<=bound)
        result["limit"] = str(bound/steps)
    return result


def one(episodes,pin,ceiling,frames=None):
    n = len(episodes)
    check(data.digest(episodes)==pin["source"] and n%4==0 and 4<=n<=256)
    records = [task(episodes[i:i+4]) for i in range(0,n,4)]
    oracle,norm = evidence(records)
    check(oracle/len(records)==Q(ceiling["levels"]["degree"]))
    result = {name:replay(records,L,delay,back,oracle,norm,frames) for name,L,delay,back in METHODS}
    static = {name:coeff[0] for name,coeff in pin["values"].items()}
    return dict(models=result,base=static,oracle=str(oracle/len(records)),norm=str(norm),
                tasks=len(records),events=sum(map(len,episodes)),
                bytes=sum(len(msg) for d in records for msg in d[0]))


def summary(rows):
    out = []
    for fold in range(6):
        group = [rows[str(fold)+code] for code in "abcd"]
        by_policy = {k:str(sum(Q(p["models"][k]["mean"]) for p in group)/4) for k,*_ in METHODS}
        comparisons = {k:str(sum(Q(p["base"][k]) for p in group)/4) for k in ("start","swap","full")}
        out.append(dict(online=by_policy,static=comparisons,
                        passed=all(Q(by_policy["fast"])>Q(t) for t in comparisons.values())))
    return out


def run(cache,frames=None):
    scores = json.loads((HERE/"swap_score.json").read_bytes())["test"]
    ceiling = json.loads((HERE/"swap_ceiling.json").read_bytes())["panels"]["test"]
    rows = {k:one(data.tape.read(cache/("block2"+k)),v,ceiling[k],frames) for k,v in scores.items()}
    groups = summary(rows)
    return dict(groups=groups,panels=rows,passed=all(v["passed"] for v in groups),production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
