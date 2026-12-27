"""Check suffix interval inclusions and exact dual signs using raw prefix cut points."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from ..student_teacher_crosssuffix import audit as raw

base,check,HERE = raw.base,raw.check,Path(__file__).parent


def cuts(repo):
    stops = {}
    def register(history):
        before = [0]
        for x,_ in history:
            prefix = x[2]
            marker = tuple(before)
            check(stops.setdefault(prefix,marker)==marker)
            before.append(len(prefix))
    for group in base.groups(repo)[0].values():
        for sequence in group:
            register(sequence)
    for _,_,episodes in base.old.material(repo,"retail",False):
        for episode in episodes:
            register(base.history("retail",episode))
    return stops


def verify(repo):
    raw_bytes = (HERE/"intervals.json").read_bytes()
    obj = json.loads(raw_bytes)
    check(obj["scopes"]==["foreign","two_0","two_1","two_2","two_3"])
    check(obj["source"]==sha256((raw.HERE/"support.json").read_bytes()).hexdigest())
    check(not obj["nonzero"])
    enrolled = raw.fresh(repo)
    uses = [(owner,keys,y) for items in enrolled.values() for owner,keys,y in items]
    testing = raw.raw(repo,"retail")
    examples = [keys for _,keys,y in uses]
    examples.extend(keys for rows in testing.values() for keys,y in rows)
    stops = cuts(repo)
    last = max(len(stops[keys[-1]]) for keys in examples)
    check(last==obj["last"] and 0<last)
    def tag(x,d):
        if d==0:
            return x[0]
        prefix = x[-1]
        points = stops[prefix]
        offset = 0 if d>=len(points) else points[-d]
        return (x[0],int(len(points)>d),prefix[offset:])
    for k in examples:
        check([tag(k,d) for d in (1,2,4,8)]==k[1:5])
        check(tag(k,last)==tag(k,last+1)==(k[0],0,k[-1]))

    records = []
    covered = []
    for part in obj["proof"]:
        a,b = part["lower"],part["upper"]
        check(0<=a<=b<=last)
        covered.extend(range(a,b+1))
        fine = {}
        for keys in examples:
            subkeys = tuple(tag(keys,i) for i in range(a,b+1))
            check(fine.setdefault(subkeys[-1],subkeys)==subkeys)
        eligible = {tag(x,a) for (d,_),x,y in uses if d=="airline"}
        support = defaultdict(set)
        for owner,x,y in uses:
            if y in (2,3):
                support[tag(x,a)].add(owner)
        eligible.update(k for k,owners in support.items() if len(owners)>1)
        for d in range(a,b+1):
            back = {}
            for tags in fine.values():
                check(back.setdefault(tags[d-a],tags[0])==tags[0])
            seen = defaultdict(set)
            for user,x,y in uses:
                k = tag(x,d)
                if y>=2:
                    seen[k].add(user)
                if user[0]=="airline" or len(seen[k])>1:
                    check(back[k] in eligible)
        columns = sorted({tag(x,b) for rows in testing.values() for x,y in rows
                          if tag(x,a) in eligible})
        matrix = []
        for rows in testing.values():
            positive,counts = Counter(),Counter()
            for x,y in rows:
                k = tag(x,b)
                positive[k] += int(y>=2)
                counts[k] += 1
            matrix.append([F(5*positive[k]-counts[k],len(rows)) for k in columns])
        matrix.sort()
        claim = part["relaxation"]
        check(base.sign(matrix)==claim["proof"] and len(columns)==claim["columns"])
        check(F(claim["mean"])==0 and claim["primal"]==[])
        costs = [F(1,len(matrix)) for row in matrix]
        for i,q in claim["dual"]:
            check(0<=i<len(matrix) and F(q)>0)
            costs[i]+=F(q)
        amounts = [sum(v*w for v,w in zip(col,costs,strict=True))
                   for col in zip(*matrix,strict=True)]
        check(all(q<=0 for q in amounts))
        records.append([a,b,len(columns),len(fine),sum(q==0 for q in amounts)])
    check(covered==list(range(last+1)))
    return dict(source=sha256(raw_bytes).hexdigest(),users=len(testing),
                checks=records,lengths=len(covered),circumstances=len(obj["scopes"]))


if __name__=="__main__":
    check(len(sys.argv)==3)
    started = process_time_ns(),perf_counter_ns()
    result = verify(Path(sys.argv[2]))
    timing = dict(total=[process_time_ns()-started[0],perf_counter_ns()-started[1]])
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(timing,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
