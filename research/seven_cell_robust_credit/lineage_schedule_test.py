"""Compare synthetic full schedules to the pinned engine without using field traces."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
import sys

from fremont_daily import engine,optimize,NAMES
from lineage_schedule import schedule
from lineage_source import check,wire


def run(folder):
    external=engine(folder)
    support=Counter()
    visits=0
    digest=sha256()
    for index in range(256):
        rng=Random(index)
        seed=rng.randrange(1<<30)
        matrix=[[rng.randrange(1<<30) for b in range(10)] for h in NAMES]
        if index%4==1:
            for j,row in enumerate(matrix):
                row[:6]=[j,5-j,0,0,0,0]
        if index%4==2:
            for j,row in enumerate(matrix):
                row[6:]=[j,5-j,j,5-j]
        if index%4==3:
            for j,row in enumerate(matrix):
                row[:6]=[(1<<30)-1-j]*6
        def query(k,i):
            return matrix[NAMES.index(k)][i]
        actual=optimize(external,seed,NAMES[0],query,"E")
        partial=schedule(NAMES,query,seed)
        if wire(actual)!=wire(partial):
            raise ValueError((index,seed,actual,partial))
        digest.update(wire(partial))
        support[len(actual[1]["accepted"])]+=1
        visits+=sum(len(it) for _,it,_ in actual[1]["trace"])
    rejected=0
    for sample in (lambda k,i: 1<<30,lambda k,i: -1,lambda k,i: True,
                   lambda k,i: 8-NAMES.index(k) if i<6 else 0):
        try:
            schedule(NAMES,sample,0)
        except ValueError:
            rejected+=1
    check(rejected==4)
    return dict(coverage=support,calls=visits,rejected=rejected,trace=digest.hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
