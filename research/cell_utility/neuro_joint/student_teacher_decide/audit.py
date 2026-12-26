"""Standard library verification of deployed true-law intervals and universal upper bounds."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE=Path(__file__).parent
TOTAL=(1728*(1<<48))**48
N=20825
GRID=10**15
EPS=Q(48*3*33,2<<48)
KINDS=("hidden","one","independent","sizes")


def check(value):
    if not value:
        raise ValueError("decision bounds mismatch")


def ceiling(value):
    return -(int((-value.numerator*GRID)//value.denominator))


def upper(column,first,second,level,record):
    k,Q0=record["pivot"],Q(record["weight"])
    check(0<=Q0<=1 and 0<=k<N)
    # Lagrange multipliers with shared integer denominator.
    x=Q0.numerator*column[k]
    y=(Q0.denominator-Q0.numerator)*column[k]
    d=Q0.numerator*first[k]+(Q0.denominator-Q0.numerator)*second[k]
    check(x>=0 and y>=0 and d>0)
    slack=0
    for target,left,right in zip(column,first,second,strict=True):
        profit=target*d-x*left-y*right
        if profit>0:
            slack+=profit
    value=Q(slack,d*TOTAL)+(level+EPS)*Q(x+y,d)+EPS
    return min(GRID,ceiling(value))


def rates(rows,table,level):
    data=bytes.fromhex(table["bits"])
    check(len(data)==2604 and data[-1]<2 and sha256(data).hexdigest()==table["digest"])
    elements=[j for j in range(N) if data[j>>3]&(1<<(j&7))]
    check(len(elements)==table["active"])
    for kind,row in zip(KINDS,rows,strict=True):
        value=Q(sum(row[j] for j in elements),TOTAL)
        low=max(0,-ceiling(EPS-value))
        high=min(GRID,ceiling(value+EPS))
        check(table["rates"][kind]==[low,high])
        if kind in ("independent","sizes"):
            check(value+EPS<=level)


def run(data):
    raw=json.loads((HERE/"laws.json").read_bytes())
    report=json.loads((HERE/"selection.json").read_bytes())
    check(sha256(data).hexdigest()==raw["mass"] and len(data)==4*N*360)
    check(Q(raw["variation"])==EPS)
    check(report["scale"]==GRID and report["main"]==5)
    for path,digest in report["files"].items():
        check(sha256((HERE/path).read_bytes()).hexdigest()==digest)
    raw_rows=[int.from_bytes(data[i:i+360],"little") for i in range(0,len(data),360)]
    rows=[raw_rows[j:j+N] for j in range(0,len(raw_rows),N)]
    check(all(sum(row)==TOTAL and min(row)>0 for row in rows))
    sizes=(1,5,10,25,50)
    check(set(map(int,report["levels"]))==set(sizes))
    results={}
    for size in sizes:
        level=Q(size,100)
        item=report["levels"][str(size)]
        check(set(item["tables"])=={"hidden","one","equal","strict"})
        for table in item["tables"].values():
            rates(rows,table,level)
        checks={}
        for i,kind in enumerate(("hidden","one")):
            record=item["limits"][kind]
            ceiling_=upper(rows[i],rows[2],rows[3],level,record)
            floor=item["tables"][kind]["rates"][kind][0]
            check(ceiling_==record["upper"] and ceiling_-floor==record["gap"])
            checks[kind]=[floor,ceiling_]
        results[size]=checks
    return dict(grid=GRID,limits=results)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).read_bytes()),sort_keys=True))
