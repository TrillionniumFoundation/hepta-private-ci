"""Station and month gates over the released integer sums."""
from collections import Counter
from collections import defaultdict
import sys

from lag_score import start,P,ARMS,PIN
from room_data import check,digest,encode
from site_data import HERE,read


def combine(values):
    b=start()
    for a in values:
        check(a[3][0]-a[3][3]==a[6]+a[7],"gap identity")
        check(0<=a[2]<=a[1]<=a[0] and 0<=a[6]<=P*P*a[1],"denominators")
        for i in range(7):
            check(a[4][0]-a[4][i]==a[8][i]-a[9][i] and 0<=a[4][i]<=a[1] and
                  0<=a[8][i]+a[9][i]<=a[1] and 0<=a[3][i]<=P*P*a[1] and 0<=a[5][i]<=a[0],"paired")
        for i,k in enumerate(a):
            if isinstance(k,list):
                b[i]=[x+y for x,y in zip(b[i],k,strict=True)]
            else:
                b[i]+=k
    return b


def better(a,j):
    return a[3][0]<a[3][j] and a[4][0]>a[4][j]


def summarize(a):
    n=a[1]
    return dict(starts=a[0],valid=n,high=a[2],unanswered=a[0]-n,
                square=a[6]/(P*P*n),cross=a[7]/(P*P*n),
                methods={name:dict(loss=a[3][j]/(P*P*n),hits=a[4][j],reads=2*a[0]-a[4][j],
                                   ties=a[5][j],gains=a[8][j],losses=a[9][j])
                         for j,name in enumerate(ARMS)})


def difference(a):
    check(a[1]>0,"valid")
    return [a[1],a[4][3]-a[4][0],(a[3][0]-a[3][3])/(P*P*a[1])]


def review():
    data=read(HERE/"lag_months.json")
    frozen=read(HERE/"lag_freeze.json")
    check(digest(encode(frozen))==data["freeze"]==PIN and
          set(data["records"])==set(frozen["records"]) and len(data["records"])==12,"coverage")
    total=Counter()
    monthly=defaultdict(list)
    by={}
    for name,station in data["records"].items():
        check(len(station)==14 and sum(v[0] for v in station.values())==10199,"station denominator")
        by[name]=combine(station.values())
        total.update(frozen["records"][name]["native"]["calls"])
        for m,v in station.items():
            monthly[m].append(v)
    check(len(monthly)==14 and all(len(v)==12 for v in monthly.values()),"months")
    all_rows=combine(by.values())
    check(all_rows==combine(combine(v) for v in monthly.values()),"regroup")
    sites={ARMS[j]:sum(better(v,j) for v in by.values()) for j in (1,2,3,5)}
    passed=sites["latest"]>=9 and all(better(all_rows,j) for j in (1,2,3,5))
    return dict(log=digest(encode(data)),totals=summarize(all_rows),calls=dict(total),both=sites,
                passed=passed,against_latest={k:difference(v) for k,v in by.items()},
                months={k:difference(combine(v)) for k,v in monthly.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(review()))
