"""All ordered two-request portfolios, odd totals and 16-bit boundaries."""

import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path

import executable as ex
import menu
import native_capacity as cap
import native_heads


def test(folder):
    coverage=Counter()
    gates={k:cap.Gate(folder,k) for k in (0,1,2,3,4,5,2**32-1)}
    independent=(0,1,1,2,1,2,2,1,2,2,2)+(1,)+(2,)*35+(1,)+(2,)*35
    if independent!=menu.COST:
        raise ValueError("inconsistent prices")

    def compare(raw,b,rank,counts,k,expected,category):
        val=gates[k].admit(raw,b,rank,counts)
        if val!=expected:
            raise ArithmeticError((b,rank,counts,k,expected,val))
        coverage[category]+=1
        coverage["rejected" if val==ex.BAD else "accepted"]+=1

    # All pairs include the exact and one-over boundaries at all three budgets.
    for i,j in product(range(83),repeat=2):
        table=[[0]*83 for _ in range(4)]
        table[1][i]=table[3][j]=1
        raw=native_heads.pack(table)
        rows=[0,1,0,1]
        for k in (2,3,4):
            valid=independent[i]+independent[j]<=k
            for b,id_ in [(1,i),(3,j)]:
                code=(256*independent[id_]+id_) if valid else ex.BAD
                compare(raw,b,0,rows,k,code,"pair")
        compare(raw,1,0,[1,1,0,1],4,ex.BAD,"wrong_peer")
        compare(raw,3,1,rows,4,ex.BAD,"bad_rank")

    for j in range(83):
        table=[[0]*83 for _ in range(4)]
        table[2][j]=1
        compare(native_heads.pack(table),2,0,[0,0,1,0],4,ex.BAD,"unpaired")
        table[2][j]=65535
        table[0][j]=65535
        raw=native_heads.pack(table)
        rows=[65535,0,65535,0]
        for k in gates:
            ok=k in (2,3,4) and 2*independent[j]<=k
            code=256*independent[j]+j if ok else ex.BAD
            compare(raw,2,65534,rows,k,code,"wide")
        for b,index in ((2,65535),(1,0),(4,0),(2**32-1,0),(0,2**32-1)):
            compare(raw,b,index,rows,4,ex.BAD,"bad_index")

    # A row that fills every cell tests offsets, within-row rank, and ordering.
    for b in range(4):
        table=[[0]*83 for _ in range(4)]
        table[b]=[2]*83
        raw=native_heads.pack(table)
        rows=[sum(r) for r in table]
        for k in (2,3,4):
            for r in range(166):
                j=r//2
                code=256*independent[j]+j if 2*sum(independent)<=83*k else ex.BAD
                compare(raw,b,r,rows,k,code,"offset")
    return dict(
        entries=len(independent),ordered_pairs=83**2,coverage=dict(coverage),
        calls=coverage["accepted"]+coverage["rejected"],lock=ex.sha(cap.LOCK),
        source=ex.sha(Path(__file__)),
    )


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    print(json.dumps(test(**vars(p.parse_args())),sort_keys=True))
