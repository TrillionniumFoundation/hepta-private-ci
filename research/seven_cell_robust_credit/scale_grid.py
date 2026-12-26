"""Recompute the action after every one-target correction on small histories."""
from itertools import product
import json
import os
from pathlib import Path
import sys

from cache_tasks import require
from quarter_bare import mapped

KERNEL = "bb748b3d96bffbcc1010988c7135651eaba253d99e4bad0c421b8d602fea9ec8"
BAD = 2**64-1


def fixed(rows,p):
    require(0<len(rows)<=64 and 1<=p<=10**6,"history width")
    require(all(0<=u<=10**6 for r in rows for u in r),"unit bounds")
    error = [abs(x-y) for x,y in rows]
    return [sum(error),sum(x+p for x,y in rows),max(error)]


def grid(folder):
    owned = []
    total = accepted = changes = invalid = 0
    try:
        fn = mapped(folder,KERNEL,"scale",owned)["scale_act"]
        for n in range(1,4):
            for rows in product(list(product(range(4),repeat=2)),repeat=n):
                for p in (1,2,3):
                    d,t,m = fixed(rows,p)
                    after = []
                    for i in range(n):
                        for y in range(4):
                            copy = list(rows)
                            copy[i] = (rows[i][0],y)
                            after.append(sum(abs(a-b) for a,b in copy))
                    require(min(after)==d-m,"attained worst total")
                    for v in range(8):
                        value = fn(v,p,d,t,m)
                        direct = [(v+p)*e>p*t for e in after]
                        require(value==int(all(direct)),"correction oracle")
                        total += 1
                        changes += len(direct)
                        accepted += value
        cap = 10**6
        for args in ((cap+1,1,0,1,0),(0,0,1,1,1),(1,cap+1,1,cap+1,1),
                     (0,1,1,1,cap+1),(0,1,0,1,1),(0,3,0,2,0),
                     (0,1,1,128*cap+1,1),(0,1,65,2,1),
                     (0,1,BAD,1,1),(BAD,BAD,BAD,BAD,BAD)):
            require(fn(*args)==BAD,"input bounds")
            invalid += 1
        for v,p,d,t,m in ((cap,cap,64*cap,128*cap,cap),(cap,1,64*cap,64,cap),
                          (0,1,2,2,1),(4,1,3,3,1),(1,1,2,2,1)):
            value = fn(v,p,d,t,m)
            require(value==int((v+p)*(d-m)>p*t),"integer boundary")
        return dict(kernel=KERNEL,grid=total,accepted=accepted,invalid=invalid,
                    integer_boundaries=5,corrections=changes,calls=total+invalid+5)
    finally:
        while owned:
            os.close(owned.pop())


if __name__=="__main__":
    print(json.dumps(grid(Path(sys.argv[1])),sort_keys=True,indent=2))
