"""Length-only lower bound with one unobserved content class per two fixed leaves."""
from fractions import Fraction as F
from itertools import combinations,permutations
import json
import zlib

from ..student_teacher_coldtree import exclude as e

w,live,check=e.w,e.t.live,e.check
MATCH=(((0,1),(2,3)),((0,2),(1,3)),((0,3),(1,2)))


def one(i):
    check(1<=i<w.N)
    return w.pack_stats([([(0,1),(i,1)],1)])


def charge(base,A,B):
    leafA=live.fee(A)
    leafB=live.fee(B)
    check(leafA==leafB)
    T=[A,B]
    def value(lab,group):
        x,y=(T[lab[k]] for k in group)
        return live.fee(w.add(base,w.add(x,y)))
    records=[]
    for kind in sorted(set(permutations((0,0,1,1)))):
        records.append([3*(4*leafA+sum(value(kind,pair) for pair in cut)) for cut in MATCH])
    best=min(records[0])
    regret=[[v-best for v in row] for row in records]
    check(len(records)==6 and all(min(row)==best and sorted(row)==sorted(records[0]) for row in records))
    fixed={max(row[j] for row in regret) for j in range(3)}
    rows={F(sum(row),3) for row in regret}
    columns={F(sum(col),6) for col in zip(*regret,strict=True)}
    check(len(fixed)==1 and len(rows)==1 and rows==columns)
    return dict(branch_costs=records,fee_per_leaf=3*leafA,
                deterministic=fixed.pop(),randomized=str(rows.pop()))


def witness():
    # Logical 7,8 are siblings, both have exactly two children.
    check(w.parent(7)==w.parent(8) and w.children(7)==[15,16] and w.children(8)==[17,18])
    fees={i:live.fee(one(i)) for i in range(1,25)}
    for i,j in combinations(fees,2):
        if fees[i]!=fees[j]:
            continue
        for k in fees:
            if k in (i,j):
                continue
            item=charge(one(k),one(i),one(j))
            if item["deterministic"]:
                return dict(indices=[i,j,k],zlib=zlib.ZLIB_RUNTIME_VERSION,**item)
    raise ArithmeticError("no witness for this compressor")


if __name__=="__main__":
    print(json.dumps(witness(),sort_keys=True,indent=2))
