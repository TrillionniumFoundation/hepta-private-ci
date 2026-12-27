"""Reconcile the three graph experiments and expose an unreachable action."""
from fractions import Fraction
from pathlib import Path
import json
from .desk_direction import Directed, parse, wire, play, build
from .desk_online import ORDERS
from .wide_peer import need
import sys

HERE = Path(__file__).resolve().parent


def run(args):
    old,dr,fill = [json.loads((HERE/("desk_"+p+".json")).read_bytes())
                   for p in ("cycles","direction","complement")]
    need(len(old)==450 and len(dr)==len(fill)==720,"coverage")
    repeated = 0
    for key,v in dr.items():
        if key in old:
            need(all(old[key][k]==v[k] for k in v),"repeat")
            repeated += 1
    plain = 0
    for key,row in fill.items():
        if key.endswith(".base"):
            other = dr[key[:-4]+"both"]
            need(all(row[k]==other[k] for k in row.keys()&other.keys()),"control")
            plain += 1
    need((repeated,plain)==(135,180),"arms")
    scores,g,stream = build(args)
    prediction = scores["7.distinct"]
    labels = {}
    for f,items in stream:
        for (c,l,r),a in items:
            j = (l,r)[c]
            need(labels.setdefault(j,(f,a))==(f,a),"identity")
    blocked = []
    for f,ids in enumerate(g):
        tools = [x for x in ids if labels[x][1]!=4]
        stop, = set(ids)-set(tools)
        fit = sum(max(range(5),key=lambda a:prediction[x][a]-a*1e-10)==labels[x][1]
                  for x in tools)
        if fit<3:
            blocked.append((f,stop,fit))
    need(blocked==[(10,17,2)],"unreachable")
    inspected = []
    def collect(nodes):
        for node in nodes:
            words = [i for i in range(60) if not node.group(i)]
            need(words==g[10],"exact group")
            inspected.append([[i,len([p for p,q in node.edges if q==i]),
                                len([q for p,q in node.edges if p==i])] for i in words])
    row = play(prediction,g,stream,"forward","both","ring",2,Directed,collect,wire,parse)
    need(row==dr["7.distinct.forward.2.ring.both"],"replayed")
    ledger = {}
    for o in ORDERS:
        for n in range(4):
            k = f"7.distinct.{o}.{n}."
            base,closed,partial,joint = [fill[k+"ring."+v] for v in ("base","fill","part","joint")]
            other = fill[k+"private.fill"]
            weak = dr[k+"ring.triangle"]
            need(base["missing"]==[17] and base["empirical"]==440,"trap")
            for x in (closed,partial,joint):
                need(not x["missing"] and not x["invalid"] and not x["partial_wrong"]
                     and x["empirical"]==sum(x["resolved"])==480,"repair")
            delta = closed["net"]-other["net"]
            ledger[f"{o}.{n}"] = dict(
                over_local=delta,over_weak=closed["net"]-weak["net"],
                raw_fee=str(Fraction(delta,closed["bytes"])),
                extra_bytes=closed["bytes"]-base["bytes"],
                first_partial=partial["first"],first_closed=closed["first"])
    return dict(controls=[repeated,plain],blocked=blocked,endpoint=inspected,ledger=ledger)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1:]),sort_keys=True,separators=(",",":")))
