"""Check certificates directly by summing every four-bit ordered string."""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys

from lineage_source import check,digest,wire

T=207
W=T*(T-1)*(T-2)*(T-3)
CODES=["".join(w) for w in product("0123",repeat=4)]


def action(code,a,b,d):
    symbol=code[2*a+b]
    adopt=symbol=="1" or symbol==str(2+d)
    return (4*a if adopt else 3),int(symbol in "23")


def paths():
    for k in range(T+1):
        draws=[]
        for bits in product(range(2),repeat=4):
            n=[T-k,k]
            m=1
            for y in bits:
                m*=n[y]
                n[y]-=1
            check(m>=0)
            draws.append((bits,m))
        check(sum(m for _,m in draws)==W)
        by_rule={}
        for code in CODES:
            loss=units=0
            for (a,b,d,c),w in draws:
                p,t=action(code,a,b,d)
                loss+=w*(p-4*c)**2
                units+=w*t
            by_rule[code]=loss,units
        yield by_rule


def verify(table,cert,c):
    skip=c is None
    price=c or F(0)
    rules=[x for x in CODES if not skip or set(x)<=set("01")]
    denom=16*price.denominator*W
    line={}
    for k,block in enumerate(table):
        u={r:price.denominator*block[r][0]+price.numerator*16*block[r][1] for r in rules}
        best=min(u.values())
        line[k]={r:value-best for r,value in u.items()}
    p={i:F(x) for i,x in cert["primal"].items()}
    q={int(j):F(x) for j,x in cert["dual"].items()}
    v=F(cert["value"])*denom
    check(sum(p.values())==sum(q.values())==1 and all(x>0 for x in [*p.values(),*q.values()]))
    upper=[sum(w*line[k][r] for r,w in p.items()) for k in line]
    lower={r:sum(w*line[k][r] for k,w in q.items()) for r in rules}
    check(max(upper)==v==min(lower.values()))
    check(cert["active"]==[k for k,x in enumerate(upper) if x==v])
    check(cert["replies"]==[r for r,x in lower.items() if x==v])
    worst={r:max(x[r] for x in line.values()) for r in rules}
    check(min(worst.values())==worst["1000"]==denom//16)
    query=[sum(w*int(r[j] in "23") for r,w in p.items()) for j in range(4)]
    if c==0:
        check(min(max(line[k][r] for k in (34,125,207)) for r in rules)==denom//16)
        check([r for r in rules if worst[r]==denom//16]==["1000","2200"])
    return dict(value=cert["value"],risk_max=str(F(worst["1000"],denom)),
                read=list(map(str,query)),comparisons=[len(upper),len(lower)])


def run():
    cert=json.loads(Path(__file__).with_name("reg77_game.json").read_bytes())
    table=list(paths())
    result={"free":verify(table,cert["free_saddle"],F(0)),"skip":verify(table,cert["no_read"],None)}
    for c,entry in cert["paid"].items():
        result[c]=verify(table,entry,F(c))
    check(cert["digest"]==digest([[row[r][0]-min(x[0] for x in row.values()) for row in table] for r in CODES]))
    return dict(verified=result,paths=len(table)*16,policies=len(CODES),source=digest(cert))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
