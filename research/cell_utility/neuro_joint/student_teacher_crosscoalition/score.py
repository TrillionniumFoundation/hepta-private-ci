"""Decompose useful changes and sacrifices before averaging over a study."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import actions as a
from ..student_teacher_crossalerts.score import simplified

HERE,h,check = a.HERE,a.h,a.check
NODES = {"sources":("A","R","T"),"teachers":("gpt","claude","o4")}
STAGES = ("single","second","last","shapley")
N = 468
Z = F(0)
FIELDS = ("new_action","new_handoff","avoided_fp","lost_action","lost_handoff","new_fp",
          "saving","volume","wins","ties","losses","worst","best")


def flatten(items):
    return tuple(sum(col,Z)/len(items) for col in zip(*items,strict=True))


def margin(row):
    a,b,c,d,e,f = row
    return 4*(a+b-d-e)+c-f,a+b-d-e-c+f


def one(events,axis,width=N):
    values = [0]*8
    cost = [[0]*6 for _ in range(12)]
    steps = len(events)
    for both,y in events:
        masks = both[axis]
        check(len(masks)==8 and masks[0]==0)
        for u,bits in enumerate(masks):
            values[u] += bits.bit_count()*(4 if y>=2 else -1)
            for i in range(3):
                if u>>i&1:
                    continue
                other = masks[u|(1<<i)]
                more,less = (other&~bits).bit_count(),(bits&~other).bit_count()
                at = i*2**2+((u&((1<<i)-1))|((u>>(i+1))<<i))
                row = cost[at]
                if y<2:
                    row[2]+=less
                    row[5]+=more
                else:
                    row[y-2]+=more
                    row[y+1]+=less
    denom = steps*width
    value = tuple(F(k,denom) for k in values)
    change = []
    for i in range(3):
        transitions = []
        for j in range(4):
            u = (j&((1<<i)-1))|((j>>i)<<(i+1))
            w = tuple(F(v,denom) for v in cost[4*i+j][:6])
            gain,volume = margin(w)
            check(value[u|(1<<i)]-value[u]==gain)
            transitions.append((*w,gain,volume))
        steps_i = (transitions[0],flatten(transitions[1:3]),transitions[3])
        change.append((*steps_i,flatten(steps_i)))
    check(sum(items[3][6] for items in change)==value[7])
    return value,change


def summarize(data,axis):
    entries = list(data.values())
    amounts = flatten([item[0] for item in entries])
    nodes = {}
    for i,name in enumerate(NODES[axis]):
        nodes[name] = {}
        for j,when in enumerate(STAGES):
            events = [row[1][i][j] for row in entries]
            scores = [x[6] for x in events]
            metadata = (sum(x>0 for x in scores),scores.count(Z),sum(x<0 for x in scores),
                        min(scores),max(scores))
            nodes[name][when] = (*flatten(events),*metadata)
        check(nodes[name]["last"][6]==amounts[7]-amounts[7^(1<<i)])
        check(nodes[name]["single"][6]==amounts[1<<i])
    check(sum(node["shapley"][6] for node in nodes.values())==amounts[7])
    paper = [data[key] for key in sorted(data)]
    return dict(tasks=len(entries),values=amounts,parts=nodes,
                excess=amounts[7]-amounts[1]-amounts[2]-amounts[4],
                proof=signature(paper))


def signature(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()


def run(repo):
    original = (HERE/"actions.json").read_bytes()
    receipt,clock,samples = a.run(repo)
    check(original==(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode())
    tick = h.now()
    anchor = json.loads((a.fit.HERE/"results.json").read_bytes())["results"]
    studies = {}
    for mode in a.fit.MODES:
        table = {}
        pass_count = {ax:{name:Counter() for name in ids} for ax,ids in NODES.items()}
        for source,cases in samples.items():
            table[source] = {}
            for ix,ax in enumerate(a.AXES):
                episodes = {d:{key:one(events,ix) for key,events in rows.items()}
                            for d,rows in cases[mode].items()}
                episodes["all"] = {k:v for group in episodes.values() for k,v in group.items()}
                metrics = {d:summarize(rows,ax) for d,rows in episodes.items()}
                for intent,records in metrics.items():
                    compare = anchor[mode]["studies"][source][intent]["metrics"]
                    check(simplified(records["values"][7])==compare["ART/three/pure"][0])
                    if ax=="sources":
                        for subset,group in ((3,"AR"),(4,"T")):
                            check(simplified(records["values"][subset])==compare[group+"/three/pure"][0])
                    if intent!="all":
                        for name,part in records["parts"].items():
                            pass_count[ax][name].update(shapley=int(part["shapley"][6]>0),
                                                      last=int(part["last"][6]>0),
                                                      each=int(part["last"][10]==0))
                table[source][ax] = metrics
        studies[mode] = dict(studies=table,passes=pass_count)
    return dict(files=sha256(original).hexdigest(),fields=FIELDS,exact=signature(studies),
                results=simplified(studies)),dict(actions=clock,score=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,clock = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(clock,indent=2,sort_keys=True),file=stream)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
