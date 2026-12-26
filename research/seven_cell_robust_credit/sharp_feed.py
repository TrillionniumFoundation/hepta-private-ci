"""Prepare whole-component two-iteration blocks and separate numeric evaluator input."""
from collections import defaultdict
import json
from pathlib import Path
import sys

from set_value_cases import split
from set_value_predict import read
from set_value_surface import load_rows
from sense_prepare import HERE,check,digest,dump,pin,put

PLAN = "c4a1a5451f280a11d1700d85ddb4299d2757071086d931a5429988bc0123c9e7"
ARMS = ("majority","single","old","joint")
PAIRS = [(i,3) for i in range(3)]+[(3,i) for i in range(3)]
SEQUENCE = (("B",0),("B",1),("C",0),("B",2),("B",3),("C",1),("C",2))


def blocks(group,count):
    buckets = [[] for _ in range(count)]
    components = defaultdict(list)
    for i,code in enumerate(group):
        components[code].append(i)
    for ids in sorted(components.values(),key=lambda x:(-len(x),x[0])):
        j = min(range(count),key=lambda n:len(buckets[n]))
        buckets[j].extend(ids)
    check(all(buckets) and sorted(sum(buckets,[]))==list(range(len(group))),"nonempty partition")
    return [sorted(v) for v in buckets]


def build(bf,repeat,analysis,out):
    check(digest(HERE/"SHARP_HOST_PLAN.md")==PLAN,"plan")
    _,_,groups,parts,_ = split(bf)
    out.mkdir(mode=0o700)
    coordinates,raw,actions,targets,notes = {},{},{},{},{}
    all_groups = set()
    for p,k in (("B",4),("C",3)):
        codes = [groups[j] for j in parts[p]]
        check(all_groups.isdisjoint(codes),"disjoint")
        all_groups.update(codes)
        partition = blocks(codes,8*k)
        coordinates[p] = [partition[i:i+k] for i in range(0,len(partition),k)]
        raw[p] = load_rows(analysis,p)
        logged = repeat/(p+".out")
        check(digest(logged)==read("set_value_forecast_"+p+".json")["output"],"forecast")
        preds = json.loads(logged.read_bytes())
        check(len(preds)==len(raw[p])==len(codes),"axis")
        actions[p] = [[obs["choices"][a] for a in ARMS] for obs in preds]
        targets[p] = [row[1] for row in raw[p]]
        check(all(0<=m<4096 for row in actions[p] for m in row),"support")
        notes[p] = dict(tasks=len(codes),groups=len(set(codes)),sizes=list(map(len,partition)),
                        allocation=pin(dump(partition)),targets=pin(dump(targets[p])),forecast=digest(logged))
    public = []
    hidden = []
    for i in range(8):
        ids = [(p,coordinates[p][i][j]) for p,j in SEQUENCE]
        public.append([[actions[p][t] for t in members] for p,members in ids])
        hidden.append([[targets[p][t] for t in members] for p,members in ids])
    check(sum(len(slot) for row in public for slot in row)==826,"once per mapping")
    put(out/"arms",dump(public))
    put(out/"gold",dump(hidden))
    return dict(phases=notes,windows=len(public),arms=ARMS,pairs=PAIRS,sequence=SEQUENCE,
                proposals=digest(out/"arms"),evaluation=digest(out/"gold"),plan=PLAN,
                source=digest(Path(__file__)),prior=digest(HERE/"set_value_path.json"))


if __name__=="__main__":
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
