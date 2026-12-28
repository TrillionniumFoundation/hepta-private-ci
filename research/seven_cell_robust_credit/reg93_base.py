"""Reproduce both archived arms and test identical Adam updates before changing the schedule."""
from lineage_source import check,wire
from reg93_plan import ORIGINAL
from reg93_memory import rows,fit,restore,mixed,score
import sys


def compare(seed):
    material=rows(seed)[:32]
    group=sorted(material[:24])+sorted(material[24:])
    parent=restore(fit(group[:24],seed))
    full=fit(sorted(group),seed,parent)
    recent=fit(material[24:],seed,parent,full.catalog)
    check(full.training_receipt["initial_parameters"]==recent.training_receipt["initial_parameters"])
    for c,seq in [(full,sorted(group)),(recent,material[24:])]:
        same=mixed(group,seed,parent,[[group.index(r) for r in seq]]*400)
        check(same.parameters_digest()==c.parameters_digest())
    return dict(seed=seed,initial=parent.parameters_digest(),recent=score(recent,group),full=score(full,group),
                identical_parameters=[v.parameters_digest() for v in (recent,full)])


if __name__=="__main__":
    results=[compare(seed) for seed in ORIGINAL]
    check([z["recent"][0] for z in results]==[23,24,24,21,19])
    check([z["full"][:4] for z in results]==[[24,8,24,8]]*5)
    sys.stdout.buffer.write(wire(results))
