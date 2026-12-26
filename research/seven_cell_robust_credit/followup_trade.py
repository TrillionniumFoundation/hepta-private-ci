"""Reconcile three published aggregate objects. No live queries and no model selection."""
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys

SEARCH = "3266ce067822694da8c69f22722e51bd135b51fe"
STUDENT = "5a43e42e012bb56d34dec511e0685f23a6102bca"
LOCK = "research/cell_utility/neuro_joint/student_teacher_stopping/"
X,Y = "crossfit/transfer_first","step/transfer_first"


def check(b):
    if not b:
        raise ValueError("public summary")


def compare(table):
    n = table["cases"]
    points = {}
    for name,row in table["methods"].items():
        u,v = row["by_calls"],row["wrong_by_calls"]
        c,h = row["correct"],row["calls"]
        check(len(u)==len(v)==6 and all(0<=a<=b for a,b in zip(v,u)))
        check(sum(u)==n and c+sum(v)==n and sum(j*q for j,q in enumerate(u,1))==h)
        check(row["net"]==10*c-h)
        points[name] = c,h
    groups = {}
    for name,row in table["comparisons"].items():
        g = row["group_tenths"]
        check(len(g)==88 and sum(g)==row["gain"]==table["methods"][X]["net"]-table["methods"][name]["net"])
        groups[name] = [sum(t>0 for t in g),g.count(0),sum(t<0 for t in g)]
    # Each method is a line. Intersect all the half intervals where it wins or ties.
    intervals = {}
    for name,(c,h) in points.items():
        l,r = F(0),F(1)
        for a,b in points.values():
            if h>b:
                r = min(r,F(c-a,h-b))
            elif h<b:
                l = max(l,F(a-c,b-h))
            elif c<a:
                r = F(-1)
        if l<=r:
            for p in (l,(l+r)/2,r):
                check(c-h*p==max(a-b*p for a,b in points.values()))
            intervals[name] = [str(l),str(r)]
    a,b = points[X]
    c,d = points[Y]
    check(a>c and b>d)
    seen = F(0)
    for l,r in sorted((F(l),F(r)) for l,r in intervals.values()):
        check(l<=seen)
        seen = max(seen,r)
    check(seen==1)
    return dict(queries=n,methods=len(points),intervals=intervals,
                extra_correct=a-c,extra_calls=b-d,tie=str(F(a-c,b-d)),at_tenth=groups[Y],
                active=table["methods"][X]["net"],step=table["methods"][Y]["net"])


def replay(table):
    data = table["data"]
    n = table["users"]
    check(n==768 and table["events"]==512*n)
    total = 0
    for i,peers in table["pairs"].items():
        for j,r in peers.items():
            delta = F(data[i]["within"])-F(data[j]["within"])
            v = list(map(F,r["panel_deltas"]))
            check(len(v)==16 and sum(v)==16*delta and F(r["delta"])==delta)
            check(r["better"]+r["unchanged"]+r["worse"]==n)
            check(sum(z>0 for z in v)==r["panels_up"] and sum(z<0 for z in v)==r["panels_down"])
            total += 1
    names = list(table["pairs"])+["fixed_244","previous_fast_half"]
    return dict(comparisons=total,panels=16*total,means={k:data[k]["within"] for k in names})


def run(repository,archive):
    ids = {}
    def read(commit,name):
        def git(repo,*args):
            return subprocess.check_output(["git","-C",repo,"--no-lazy-fetch",*args])
        oid = git(repository,"rev-parse",commit+":"+name).strip()
        raw = git(archive,"cat-file","blob",oid)
        check(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest().encode()==oid)
        ids[name] = dict(oid=oid.decode(),sha256=sha256(raw).hexdigest(),n=len(raw))
        return json.loads(raw)
    a = read(SEARCH,"research/cell_utility/circuit_transfer/stop_score.json")
    b = read(STUDENT,LOCK+"results.json")
    read(STUDENT,LOCK+"selection.json")
    check(ids[LOCK+"selection.json"]["sha256"]==b["selection"])
    return dict(objects=ids,source=sha256(Path(__file__).read_bytes()).hexdigest(),
                search={k:compare(a[k]) for k in ("old","shifted")},
                teachers={k:replay(v) for k,v in b["classes"].items()},main=b["main"],peer=b["peer"])


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
