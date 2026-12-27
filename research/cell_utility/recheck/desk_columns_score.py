"""Replay first decisions and cross-check total service work without enumerating paths."""
from math import perm
from pathlib import Path
import json
import sys
from .desk_columns import prepare
from .wide_peer import need
from .wide_archive import digest

HERE = Path(__file__).resolve().parent


def closed(a):
    k = sum(i==a[i] for i in range(4))
    e = a[:4].count(4)
    stop = int(a[4]==4)
    wins = work = 0
    for n in (3,4):
        wins += stop*perm(k,n)
        work += (1-stop)*perm(k,n)
        for j in range(min(k+1,n)):
            work += perm(k,j)*(4-j-e)*perm(3-j,n-j-1)
    return [8*wins,8*work]


def replay(table,events):
    y = list(map(int,table))
    groups = [[0,0] for _ in range(12)]
    expected = [[None]*5 for _ in range(12)]
    for f,path in events:
        for x,a in path:
            expected[f][a] = y[x]
            groups[f][1] += y[x]!=4
            if y[x]!=a:
                break
        else:
            groups[f][0] += 1
    # Include text never reached after a failure in the diagnostic count.
    for f,path in events:
        for x,a in path:
            need(expected[f][a] in (None,y[x]),"phrase")
            expected[f][a] = y[x]
    need(groups==[closed(r) for r in expected],"path counts")
    hits,calls = map(sum,zip(*groups))
    correct = sum(a==t for r in expected for t,a in enumerate(r))
    return [correct,hits,calls,100*hits-calls,[100*n-c for n,c in groups]]


def score(args):
    _,labels,_,g,r,events = prepare(args)
    lock = json.loads((HERE/"desk_columns_lock.json").read_bytes())
    need(lock["catalog"]==digest(g) and lock["scrambled"]==digest(r),"partitions")
    need(all(y.tolist()==lock["rows"][str(k)] for k,y in labels.items()),"supports")
    rows = {}
    for k,actions in lock["choices"].items():
        results = []
        for table in actions:
            if table not in rows:
                rows[table] = replay(table,events)
            results.append(rows[table])
        yield k,results


if __name__=="__main__":
    print(json.dumps(dict(score(sys.argv[1:])),separators=(",",":"),sort_keys=True))
