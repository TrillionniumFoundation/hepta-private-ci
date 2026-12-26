"""Sharp common-marginal extremes. Exhaustive pathwise upper and lower certificates."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
from pathlib import Path
import json

HERE=Path(__file__).parent
G=10**15


def check(condition):
    if not condition:
        raise ArithmeticError("invalid marginal witness")


def event(policy,bits):
    count=0
    for i,row in enumerate(policy):
        if row[count] in "AL":
            return int(row[count]=="A"),i
        check(row[count]=="T" and i<len(bits))
        count+=bits[i]
    raise ArithmeticError("invalid tree")


def extrema(bits):
    a,b,c,d=(sum(bits[:v]) for v in (5,6,11,15))
    return int(a>=2 or (b>=1 and c>=2 and d>=3)),16*a+3*c+d,b+d


def witness(rows,hits,goal,policy):
    words=[]
    for row in rows:
        check(all(1<=v<=16 for v in row) and len(set(row))==len(row))
        word=[int(i in row) for i in range(1,17)]
        check(event(policy,word)[0]==goal)
        words.append(word)
    check(all(sum(column)==hits for column in zip(*words,strict=True)))
    return ["".join(map(str,word)) for word in words]


def cover(policy):
    upper=[[1,2],[2,3],[4,5]]
    heads=[i for i,n in enumerate((3,2,3,3,3,4),1) for _ in range(n)]
    tails=[[7+i%5,12+i%4] for i in range(16)]+[[8,9],[10,11]]
    upper.extend([[i]+row for i,row in zip(heads,tails,strict=True)])
    for row in upper[:4]:
        row.append(16)
    lower=[list(range(7,16))]
    tails=[list(range(12,16)) for _ in range(2)]+[[j] for j in [6]*3+list(range(7,12))*2]
    lower.extend([[1+i%5]+row for i,row in enumerate(tails)])
    for row in lower[:3]:
        row.append(16)
    check(len(upper)==21 and len(lower)==16)
    return dict(upper=witness(upper,4,1,policy),lower=witness(lower,3,0,policy))


def range_at(p):
    check(0<=p<=1)
    return max(Q(0),(16*p-3)/13),min(Q(1),21*p/4)


def control(h,i):
    check(0<i<=Q(1,20)<h<=1)
    rate=(Q(1,20)-i)/(1-i)
    J=max(Q(0),63*(h-i)-1)
    open_rate=h+(1-h)*rate
    check(i+(1-i)*rate==Q(1,20))
    return J,open_rate


def run():
    selection=(HERE/"selection.json").read_bytes()
    record=json.loads(selection)
    prior=json.loads((HERE/"../student_teacher_decide/selection.json").read_bytes())
    check(record["rates"]==prior["levels"]["5"]["tables"]["hidden"]["rates"])
    policy=record["adaptive"]["selected"]["policy"]
    count=latest=0
    for bits in product((0,1),repeat=16):
        accept,k=event(policy,bits)
        expected,x,y=extrema(bits)
        check(accept==expected and x<=24+104*accept and y>=4*accept)
        latest=max(latest,k)
        count+=1
    check(count==65536 and latest==15)
    intervals={name:[Q(i,G) for i in row] for name,row in record["rates"].items()}
    check(intervals["sizes"][1]<=intervals["independent"][0])
    outcomes={name:dict(minimum=[str(range_at(p)[0]) for p in values],
                        maximum=[str(range_at(p)[1]) for p in values]) for name,values in intervals.items()}
    controls=[control(h,i) for h,i in zip(intervals["hidden"],reversed(intervals["independent"]),strict=True)]
    return dict(selection=sha256(selection).hexdigest(),histories=count,maximum_pilot=latest,
                witnesses=cover(policy),extremes=outcomes,minimax=[str(row[0]) for row in controls],
                robust_open=[str(row[1]) for row in controls])


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
