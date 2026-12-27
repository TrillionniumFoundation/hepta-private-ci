"""Independent coarse-support certificate. Do not use the support solver or its parser."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys

from prefix import root
from . import amended as relay

check,h,HERE = relay.check,relay.h,relay.HERE


def run(repo):
    tic = h.now()
    bounds = (HERE/"support.json").read_bytes()
    details = json.loads(bounds)
    check(details["source"]==sha256((HERE/"results.json").read_bytes()).hexdigest())
    digest,times,heads,table,sizes = relay.a.rebuild(repo)
    # Use the original H histograms with source counts, including mixed positive/negative keys.
    positive = set()
    for broad,entries in heads:
        for k,vec in entries.items():
            if vec[2]:
                positive.add(k)
    check(len(heads)==936)
    out = {}
    for teacher in relay.src.TEACHERS:
        tasks,_ = relay.src.read(repo,teacher)
        out[teacher] = {}
        for mode in ("lookup","service_lookup"):
            truth = Counter()
            for sessions in tasks.values():
                for messages in sessions.values():
                    tape = relay.adapt(messages,mode.startswith("service"),Counter())
                    for k,y in relay.src.stream(tape,"lookup",lambda code,_:code,Counter()):
                        if y in (2,3):
                            truth[k,y]+=1
            shared = {k for k,y in truth if k in positive}
            target = [sum(v for (k,y),v in truth.items() if y==label) for label in (2,3)]
            covered = [sum(v for (k,y),v in truth.items() if y==label and k in shared)
                       for label in (2,3)]
            exact = [F(sum(covered),sum(target)),F(covered[0],target[0]),F(covered[1],target[1])]
            cell = details["studies"][teacher][mode]
            for variant in ("H/positive","H_R/positive"):
                check([F(q) for q in cell[variant]["union"][1:]]==exact)
            if teacher!="o4":
                check(not shared)
                for k,record in cell.items():
                    if k=="base":
                        check(F(record["peak"][0])==0)
                    elif not k.endswith("/any"):
                        check(not record["recall_possible"] and not record["positive"])
            out[teacher][mode] = dict(positive_keys=len({k for k,y in truth}),matches=len(shared),
                    source_hits=covered,total=target,signature=root(sorted({k for k,y in truth})))
    return dict(bound=sha256(bounds).hexdigest(),keys=len(positive),
                training=root(sorted(positive)),records=out),dict(total=h.elapsed(tic))


if __name__=="__main__":
    check(len(sys.argv)==3)
    relay.a.fit.t.deliver(*run(Path(sys.argv[2])))
