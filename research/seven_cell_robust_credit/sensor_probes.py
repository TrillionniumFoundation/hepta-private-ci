"""Cross the sampling partition with the acting partition. A and B only."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

from cache_gate import threshold
from cache_tasks import PRICE,ref,require,tasks
from quarter_bare import mapped
from sensor_owner import GATE,plan
from sensor_routes import LOCK,MODES,assign


def train(path,sensor):
    table = plan()
    tags = {ref(t):(i,t) for phase in "AB" for i,g in enumerate(tasks(path,phase)[0]) for t in g}
    sets = {}
    fds = []
    try:
        bit = mapped(sensor,LOCK,"sensor",fds)["sensor_bit"]
        for source,info in table.items():
            probes = [tags[h] for c in info["cells"] for h in c["a"]+c["b"]]
            require(len(probes)==len(set(probes))==64,"unique prompts")
            configs = {}
            for mode,d in table.items():
                sizes = Counter()
                gap = Counter()
                for i,t in probes:
                    j = assign(mode,d["cuts"],i,t.x,bit)
                    sizes[j] += 1
                    gap[j] += abs(t.y-t.x)-PRICE
                mask = [int(gap[j]>0) for j in range(8)]
                if mode==source:
                    require(mask==[c["controls"]["loss"] for c in info["cells"]],"cost rule")
                configs[mode] = dict(sizes=[sizes[j] for j in range(8)],mask=mask)
            sets[source] = dict(configs=configs,pooled=threshold([v for _,v in probes]))
    finally:
        while fds:
            os.close(fds.pop())
    return dict(plan=GATE,sets=sets)


if __name__=="__main__":
    print(json.dumps(train(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
