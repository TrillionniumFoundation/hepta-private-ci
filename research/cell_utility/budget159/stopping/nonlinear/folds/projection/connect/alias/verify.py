"""Reconstruct graphs from sets rather than pairwise bit masks. Never run the search."""
import json
from pathlib import Path
import sys
from collections import Counter,defaultdict
from panel import HERE,fingerprint,panels,sha
from exact import check
from conflicts import require


def verify(inputs,rec,plurality):
    trial = {}
    counts = defaultdict(Counter)
    require_set = defaultdict(lambda:defaultdict(set))
    for key,t,lab in zip(*inputs,strict=True):
        i = trial.setdefault(t,len(trial))
        counts[key][lab] += 1
        require_set[key][lab].add(i)
    n = len(trial)
    contradicted,forbidden = set(),set()
    most = {k:max(z.values()) for k,z in counts.items()}
    for key,actions in require_set.items():
        seen = set()
        for lab,users in actions.items():
            contradicted.update(seen&users)
            seen.update(users)
            if plurality and counts[key][lab]<most[key]:
                forbidden.update(users)
    good = set(range(n))-forbidden-contradicted
    conflicts = [set() for _ in range(n)]
    answer = {}
    kept = set(rec["kept"])
    for key,actions in require_set.items():
        for lab,users in actions.items():
            if kept&users:
                require(key not in answer)
                answer[key] = lab
            for other,neighbors in actions.items():
                if lab!=other:
                    for i in users&good:
                        conflicts[i].update(neighbors&good)
    edges = [sum(1<<j for j in neighbors) for neighbors in conflicts]
    check(sum(1<<i for i in good),edges,rec["kept"],rec["proof"])
    for k,c in counts.items():
        if k not in answer:
            answer[k] = max(c,key=c.get)
    failed = {trial[t] for k,t,a in zip(*inputs,strict=True) if answer[k]!=a}
    require(set(range(n))-failed==kept)
    hits = sum(c[answer[k]] for k,c in counts.items())
    require(not plurality or hits==sum(most.values()))
    row = dict(trials=n,rows=len(inputs[0]),expected=sum(most.values()),attained=hits,full=len(kept),
               excluded=n-len(good),self_inconsistent=len(contradicted),edges=sum(map(len,conflicts))//2,
               observations=len(counts),conflicts=sum(len(c)>1 for c in counts.values()),
               reply_tool=sum(len(c)>1 and 0 in c for c in counts.values()),
               ties=sum(sum(n==most[k] for n in c.values())>1 for k,c in counts.items()))
    require(row=={k:v for k,v in rec.items() if k not in ("kept","proof")})


def run(root,folder):
    doc = json.loads((HERE/"alias.json").read_bytes())
    require(all(sha(HERE/f)==v for f,v in doc["pins"].items()))
    counter = Counter()
    for case,(d,h,i,row) in zip(doc["cases"],panels(root,folder),strict=True):
        require((d,h,i)==(case["domain"],case["depth"],case["fold"]))
        require(list(map(fingerprint,row))==case["inputs"])
        for key in ("unrestricted","plurality"):
            record = case[key]
            verify(row,record,key=="plurality")
            counter.update(a[0] if a else "base" for _,a in record["proof"])
    print(dict(counter))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
