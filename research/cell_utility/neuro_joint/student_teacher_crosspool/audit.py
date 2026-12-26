"""Independent enumerator via multinomial counts and a second-degree likelihood polynomial."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from math import comb,factorial,prod
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

HERE=Path(__file__).parent
TAGS=("gpt","claude","o4","mix0","mix1","mix2")
SCALE=4*8**9


def check(v):
    if not v:
        raise ValueError("calibration identity failed")


@lru_cache(None)
def one(n):
    votes=Counter()
    for k in range(n+1):
        for positive in range(k+1):
            votes[2*positive-k]+=comb(n,k)*comb(k,positive)*3**positive*2**(n-k)
    check(sum(votes.values())==6**n)
    if n:
        votes[99]=8**n-6**n
    return votes


def composition(k,l):
    if l==1:
        yield (k,)
        return
    for i in range(k+1):
        for tail in composition(k-i,l-1):
            yield (i,*tail)


def histories(k,single):
    counts=Counter()
    for partition in composition(k,4):
        if single and sum(int(x>0) for x in partition)>1:
            continue
        ways=factorial(k)//prod(factorial(i) for i in partition)
        parts=[one(i).items() for i in partition]
        for terms in product(*parts):
            row,multiplicity=zip(*terms,strict=True)
            counts[row]+=ways*prod(multiplicity)
    expected=(4*8**k if k else 1) if single else 32**k
    check(sum(counts.values())==expected)
    return counts


def length(k,single):
    # Each coordinate has two possible signs for each exact weak amount, plus two certain signs.
    if single:
        return 1 if k==0 else 1+8*(k+1)
    return sum(prod(1 if not r else 4 if r==1 else 2 for r in a[:4]) for a in composition(k,5))


def relative(x):
    if abs(x)==99:
        return int(x>0),int(x<0)
    return 3**max(0,x),3**max(0,-x)


def odds(row):
    # Relative-to-truth evidence mapped back to (++--), without enumerating the six assignments.
    z,w,c,d=row
    (a,A),(b,B),(e,E),(f,G)=map(relative,(z,w,-c,-d))
    return dict(same=(a,A),none=(1,1),known_partition=(a*b*E*G,A*B*e*f),
                balanced=(a*(b*E*G+B*e*G+B*E*f),A*(B*e*f+b*E*f+b*e*G)))


def pending():
    table=Counter()
    for n in (0,3,6,9):
        for s,c in one(n).items():
            if s!=99:
                table[s]+=c*8**(9-n)
    return table


def sig(x):
    return int(x>0)-int(x<0)


@lru_cache(None)
def loss(a,b):
    return sum(m*(1-sig(a*3**max(s,0)-b*3**max(-s,0))) for s,m in pending().items())


def evaluate(states):
    weak=pending()
    common=Counter()
    extra=Counter()
    n=sum(states.values())
    for row,weight in states.items():
        for name,(a,b) in odds(row).items():
            check(a or b)
            common[name,0]+=weight*loss(a,b)
            common[name,1]+=weight*loss(b,a)
        if abs(row[0])<=9:
            signs=tuple(map(sig,row[1:]))
            extra[signs,0]+=weight*weak[-row[0]]
            extra[signs,1]-=weight*weak[row[0]]
    base={tag:[5*SCALE*n-common[tag,d] for d in (0,1)]
          for tag in ("none","same","known_partition","balanced","oracle")}
    @lru_cache(None)
    def adjust(triple,index):
        return base["same"][index]+sum(value*sig(sum(x*y for x,y in zip(triple,signs,strict=True)))
            for (signs,d),value in extra.items() if d==index)
    unit=8*SCALE*n
    base["opposite"]=[adjust((-1,1,1),index) for index in (0,1)]
    return {tag:list(str(F(x,unit)) for x in entries) for tag,entries in base.items()},adjust,unit


def verify(row,states,teacher,n,single):
    data=row["panel"]
    check(data["states"]==len(states) and data["weight"]==sum(states.values()))
    size=length(n,single)
    check(size==row["wire"]["vectors"] and row["wire"]["bytes"]==((size-1).bit_length()+7)//8)
    expected,adjust,unit=evaluate(states)
    check(data["symmetric"]==expected)
    for key,truth in data["per_mapping"].items():
        v=[1 if c=="+" else -1 for c in key]
        check(len(v)==4 and sum(v)==0)
        for tag in TAGS:
            assigned=[x*y for x,y in zip(teacher[tag],v,strict=True)]
            for j in (0,1):
                values=[]
                for slot in range(4):
                    relation=tuple(assigned[slot]*assigned[l] for l in range(4) if l!=slot)
                    values.append(adjust(relation,j))
                check(F(sum(values),4*unit)==F(truth[tag][j]))
        for j in (0,1):
            check(F(truth["mixed"][j])==sum(F(truth[k][j]) for k in TAGS[3:])/3)
    for label in ("stable","inverted"):
        j=int(label=="inverted")
        for k,row0 in data["expected"][label].items():
            points=([F(expected[k][j])]*6 if k in expected
                    else [F(values[k][j]) for values in data["per_mapping"].values()])
            check(F(row0["mean"])==sum(points)/6 and F(row0["minimum"])==min(points)
                  and F(row0["maximum"])==max(points))
            ref=expected[k][j] if k in expected else data["per_mapping"]["++--"][k][j]
            check(row0["main"]==ref)
    for k,targets in row["charge"].items():
        for other,record in targets.items():
            x,y=[12*(F(data["expected"][mode][k]["main"])-F(data["expected"][mode][other]["main"]))
                 for mode in ("stable","inverted")]
            check(x==F(record["gain"]) and y==F(record["shifted"]))
            if x!=y:
                critical=F(record["crossing"])
                check(x*(1-critical)+critical*y==0)
            fee=F(2*n if other=="none" else 0,25)
            check(fee==F(record["acquisition_cost"]))
            first=record["first_profitable_frozen"]
            check(first is None if x<=0 else (first-1)*x<=fee<first*x)


def run():
    tick=process_time_ns(),perf_counter_ns()
    source=(HERE/"results.json").read_bytes()
    data=json.loads(source)
    for k,v in data["files"].items():
        check(sha256((HERE/k).read_bytes()).hexdigest()==v)
    checked=0
    for name,rows in data["panels"].items():
        single=name=="one_group"
        for key,row in rows.items():
            n=int(key)
            states=histories(n,single)
            verify(row,states,data["models"],n,single)
            checked+=len(states)
    return dict(sha256=sha256(source).hexdigest(),verified_states=checked,
                maps=6,modes=2,budgets=6),dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    out,time=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(time,indent=2,sort_keys=True),file=f)
    print(json.dumps(out,indent=2,sort_keys=True))
