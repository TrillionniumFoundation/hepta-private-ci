"""Test the branch at zero and recount every pair for that single split."""
from itertools import product
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from route_margin import (OPTIONS,compare,compute,workload,reference,check,digest,
                          TemporaryDirectory,subprocess,np,HERE,json)

PIN = "5fdf0ac94acc3ad5225a5ed2b2c8f2b04cdae60be22a6779599fba4f8ad0286e"
PAIR = (112281,99404)
BAD = 2**64-1


class Switch:
    def __init__(self,folder):
        self.files = []
        self.api = mapped(folder,PIN,"routing",self.files)

    def close(self):
        while self.files:
            os.close(self.files.pop())

    def score(self,signal):
        return self.api["routing_score"](*(x+127 for x in signal))

    def __call__(self,signal,gap):
        value = self.api["routing_decide"](self.score(signal),gap)
        check(value in (0,1))
        return value


def plain(s,mode=0):
    option = PAIR[int(s[0]>=mode)]
    return sum(a*b for a,b in zip(OPTIONS[option],s,strict=True))


def controls(f):
    total = 0
    for args in product((-127,-1,0,1,127),repeat=6):
        y = plain(args)
        check(f.score(args)==3048+y)
        for p in (0,max(0,y-1),max(0,y),max(0,y+1),8000000):
            check(f(args,p)==int(y>p))
            total += 1
    left = f.api["routing_score"]
    right = f.api["routing_decide"]
    wrong = 0
    for fn,n,limits in ((left,6,[254]*6),(right,2,[6096,8000000])):
        for i,cap in enumerate(limits):
            for value in (cap+1,BAD):
                vals = [0]*n
                vals[i] = value
                check(fn(*vals)==BAD)
                wrong += 1
    check(right(6096,3047)==1 and right(6096,3048)==0)
    return dict(scores=5**6,decisions=total,extra=2,invalid=wrong)


def tally(data,groups,c,actions):
    result = np.zeros((23,2),dtype=np.int64)
    np.add.at(result,groups,data[:,7:]*np.asarray(actions)[:,None])
    diff = result[None,10:,:]-c
    return dict(prior=result[:10].tolist(),now=diff.sum(1).tolist(),wins=(diff[:,:,0]>0).sum(1).tolist(),
                switches=sum(actions),bits=digest(bytes(actions)))


def replay(root,january,hour,table,native):
    # Keep the route descriptor live until the hour work has finished.
    # Never reuse the same loader pathname for two different libraries.
    f = Switch(native)
    try:
        data,group,blob = workload(root,january,hour)
        total,c = reference(january,hour,table)
        synthetic = controls(f)
        actual = [f(r[:6],r[6]) for r in data.tolist()]
    finally:
        f.close()
    # Independent closed forms for four policies evaluated with the same weights.
    methods = {}
    for name,threshold in (("conditional",0),("tie_to_left",1),("left",128),("right",-128)):
        actions = [int(plain(r[:6],threshold)>r[6]) for r in data.tolist()]
        if name=="conditional":
            check(actions==actual)
        methods[name] = tally(data,group,c,actions)
    floor = np.tile([1,0],11)
    floor[20:] += c.sum(1).max(0)
    high = compute(data,group,data[:,0]>=0)
    with TemporaryDirectory() as folder:
        exe = Path(folder)/"scan"
        subprocess.run(["g++","-std=c++17","-O3","-Wall","-Wextra","-Werror",
                        HERE/"route_margin.cpp","-o",exe],check=True)
        counts = compare(exe,total-high,high,floor,c[:,:,0])
    check(counts["pass_count"]==1 and counts["top"]["indices"]==list(PAIR))
    point = (total-high)[PAIR[0]]+high[PAIR[1]]
    row = methods["conditional"]
    check(row["prior"]==point[:20].reshape(10,2).tolist())
    check(row["now"]==(point[20:22]-c.sum(1)).tolist())
    check(row["wins"]==counts["top"]["wins"])
    changed = [i for i,r in enumerate(data.tolist()) if actual[i]!=int(plain(r[:6],1)>r[6])]
    check(all(data[i,0]==0 for i in changed))
    return dict(synthetic=synthetic,methods=methods,counts=counts,input=digest(blob),
                thresholds=dict(zero=int((data[:,0]==0).sum()),actions_changed=len(changed),
                                january_changed=sum(int(group[i]>=10) for i in changed)),
                positions=len(data),prior_search=[-64,-32,-16,-8,-4,-2,-1],
                ids=PAIR,parameters=[OPTIONS[i] for i in PAIR],registered=False)


if __name__=="__main__":
    print(json.dumps(replay(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
