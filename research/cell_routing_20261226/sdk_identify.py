"""Permutation checks and the precise ambiguity when only two joint sets are shown."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import sys

from sdk_student import (SERVICES,VOCAB,TESTS,body,demos,evaluate,models,need,observe,setup,tasks)


def restricted(rename):
    # Same two disjoint cue pairs under four noise conditions. No within-set order.
    return tuple((cues,tuple(sorted(goal))) for cues,goal in tasks("fit",rename)
                 if len(goal)==2 and (set(cues)&set(VOCAB) in (set(VOCAB[:2]),set(VOCAB[2:]))))


def ambiguity():
    groups = defaultdict(list)
    for mapping in permutations(SERVICES):
        groups[restricted(mapping)].append(mapping)
    need(len(groups)==6 and all(len(g)==4 for g in groups.values()),"pair grouping")
    counts = Counter()
    records = []
    for training,possible in groups.items():
        need(len(training)==8,"training")
        totals = Counter()
        for panel in TESTS:
            rows = [list(tasks(panel,m)) for m in possible]
            for block in zip(*rows,strict=True):
                need(len({x for x,y in block})==1,"same cues")
                options = Counter(tuple(sorted(goal)) for x,goal in block)
                frequency = max(options.values())
                counts[panel,len(options)] += 1
                totals[panel] += Fraction(frequency,len(block))
        # A fixed representative attains the average bound but can fail badly for one mapping.
        representative = [sorted(y) for panel in TESTS for _,y in tasks(panel,possible[0])]
        attempts = []
        for m in possible:
            expected = [sorted(y) for panel in TESTS for _,y in tasks(panel,m)]
            attempts.append(sum(a==b for a,b in zip(representative,expected,strict=True)))
        need(Fraction(sum(attempts),4)==sum(totals.values()),"sharp")
        records.append([sorted(attempts),[str(totals[k]) for k in TESTS]])
    need(all(r==records[0] for r in records),"exchangeability")
    return dict(choices=[[p,k,v] for (p,k),v in sorted(counts.items())],
                partitions=len(groups),size=4,scores=records[0][0],bound=records[0][1])


def replay(owner,prefix):
    result = []
    for rename in permutations(SERVICES):
        entries = demos([0,1],rename)
        total = observe(owner,entries)
        policies,diagnostics = models(owner,prefix,entries,total,rename)
        need(len(set(diagnostics["positions"]))==4 and None not in diagnostics["positions"],"matched")
        rows = evaluate(policies,rename)
        measures = {n:[rows[p][n][0][0] for p in TESTS] for n in policies}
        result.append(dict(mapping=[SERVICES.index(n) for n in rename],success=measures,
                           trace=sha256(body(rows)).hexdigest()))
    keys = sorted(result[0]["success"])
    summary = {k:[sum(v["success"][k][p] for v in result) for p in range(2)] for k in keys}
    return dict(mappings=result,success=summary,ambiguity=ambiguity())


if __name__=="__main__":
    print(body(replay(*setup(sys.argv[1]))).decode())
