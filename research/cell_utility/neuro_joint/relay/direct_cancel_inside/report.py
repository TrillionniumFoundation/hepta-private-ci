from statistics import median
import json
from .bench import HERE,ARMS,PASSES,ROUNDS


time = json.loads((HERE/"timing.json").read_bytes())
audit = json.loads((HERE/"results.json").read_bytes())["audit"]
assert len(time)==3 and len({row["commitment"] for row in time})==1
for k in ("single","batch"):
    events = audit[k]["events"]*PASSES
    for unit,scale in (("wall",0),("cpu",1)):
        m = {arm:[pair[scale]/events for row in time for pair in row["costs"][k]["times"][arm]] for arm in ARMS}
        assert all(len(v)==ROUNDS*3 for v in m.values())
        print(k,unit,{a:round(median(v),3) for a,v in m.items()})
        for arch in ("hia","c"):
            diffs = [x-y for x,y in zip(m[arch+"/edit"],m[arch+"/gradient"],strict=True)]
            print(arch,"edit faster",sum(x<0 for x in diffs),"median difference",round(median(diffs),3))
