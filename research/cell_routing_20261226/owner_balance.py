"""Orient replicas independently of the bucket sizes. No evaluation data in placement."""
from pathlib import Path
import sys

from byte_trial import ROOT
from massive_data import checked
from massive_panel import body,require
from owner_route import Deployment,N
from owner_trial import run

OLD="2158ad1fe12bff64fb947759d86a5196e9ba06e8cf12b9c033f7dab5a1806a2d"


def assign(pairs,demand):
    primary=[0]*N
    result={}
    classes={}
    for key in sorted(pairs,key=lambda k:(-demand[k],k)):
        options=tuple(sorted(pairs[key]))
        a,b=sorted(options,key=lambda i:(primary[i],i))
        result[key]=(a,b)
        primary[a]+=demand[key]
        classes[options]=max(classes.get(options,0),demand[key])
    # At each step a non-negative job goes to the less loaded of two partners.
    # This difference bound holds within a pair when partners never mix.
    if sum(map(len,classes))==len(set(i for pair in classes for i in pair)):
        require(all(abs(primary[i]-primary[j])<=bound for (i,j),bound in classes.items()),
                "primary imbalance")
    return result


def balanced(path):
    old=checked(ROOT/"owner_report.json",OLD)
    current=run(path,lambda table:Deployment(table,assign))
    require(old["storage"]==current["storage"] and old["placement_weights"]==current["placement_weights"]
            and old["source_bytes"]==current["source_bytes"] and old["tests"]==current["tests"],
            "same storage")
    for k,panels in current["scenarios"].items():
        for group,numbers in panels.items():
            before=old["scenarios"][k][group]
            require(all(n==before[name] for name,n in numbers.items()
                        if name not in ("loads","peak_share")),"same calls, cost, rates")
    return dict(previous=OLD,comparison=current,meets=all(current["decision"].values()))


if __name__=="__main__":
    sys.stdout.buffer.write(body(balanced(Path(sys.argv[1])))+b"\n")
