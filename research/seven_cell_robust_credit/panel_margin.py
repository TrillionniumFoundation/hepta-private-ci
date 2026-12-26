"""Compare a pinned HIA decision with relabelled tasks and all small vote totals."""
from itertools import product
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from sense_prepare import check

LOCK = "f5563b47abec34ebdfa7a678dc6ad2233e38a43450a502414c4a553fd2ab655b"
BAD = 2**64-1


def counts(decide):
    valid = accepted = rejected = bad = 0
    for n in range(3,17):
        for w,l,t in product(range(n+1),repeat=3):
            for r in range(n+1):
                out = decide(n,w,l,t,r)
                if w+l+t!=n:
                    check(out==BAD,"inconsistent vote counts")
                    bad += 1
                    continue
                # Relax the task to a vote. A chosen vote can take any new value.
                worst = min(
                    w-l-2*x-y
                    for x in range(min(w,r)+1)
                    for y in range(min(t,r-x)+1)
                )
                check(out==int(worst>0),"adversarial vote oracle")
                valid += 1
                accepted += out
                rejected += 1-out
        for slot in range(1,5):
            for excessive in (n+1,2**63,BAD):
                args = [n,n,0,0,0]
                args[slot] = excessive
                check(decide(*args)==BAD,"out-of-domain input")
                bad += 1
    for n in (0,1,2,17,2**63,BAD):
        check(decide(n,n,0,0,0)==BAD,"panel size")
        bad += 1
    return dict(valid=valid,accepted=accepted,retained=rejected,invalid=bad)


def labels(decide):
    fixed = variants = accepted = calls = mixed = 0
    for n in range(3,6):
        domain = range(1<<n)
        for a,b,y in product(domain,repeat=3):
            # Each bit is a binary task. Compare Hamming distances after
            # replacing labels, leaving each model's entire answer string fixed.
            fixed += 1
            mixed += int(0<(a^b).bit_count()<n)
            w = ((a^b)&(y^b)).bit_count()
            l = ((a^b)&(y^a)).bit_count()
            low = [n]*(n+1)
            for z in domain:
                radius = (y^z).bit_count()
                low[radius] = min(low[radius],(b^z).bit_count()-(a^z).bit_count())
                variants += 1
            for radius in range(n+1):
                value = decide(n,w,l,n-w-l,radius)
                check(value==int(min(low[:radius+1])>0),"label oracle")
                accepted += value
                calls += 1
    return dict(triples=fixed,mixed_agreement=mixed,labels_tested=variants,
                accepted=accepted,calls=calls)


def run(folder):
    fds = []
    try:
        decide = mapped(folder,LOCK,"panel",fds)["panel_accept"]
        grid = counts(decide)
        exact = labels(decide)
        paths = []
        for n,w in ((3,3),(3,2),(3,1),(4,2)):
            out = decide(n,w,n-w,0,1)
            check(out==int(w==3),"controlled paths")
            paths.append(dict(n=n,wins=w,losses=n-w,margin=2*w-n,
                              decision="Qualified" if out else "NoUpdate"))
        total = grid["valid"]+grid["invalid"]+exact["calls"]+len(paths)
        return dict(kernel=LOCK,votes=grid,binary=exact,planned=paths,hia_calls=total)
    finally:
        while fds:
            os.close(fds.pop())


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
