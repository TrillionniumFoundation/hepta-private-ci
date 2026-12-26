"""Stateless C policy process. Receives only clock, cached value and task ID."""
from hashlib import sha256
import json
import sys

from cache_tasks import ARCHIVE,HERE,PRICE,require

GATE = "b37000cecce867b6d4dbcde73f82dccfe9f4f379e653b7f4df53f73748194ce7"
ARMS = ["selected","always","never","train","validation","majority","loss","threshold"]


def frozen():
    raw = (HERE/"cache_gate.json").read_bytes()
    require(sha256(raw).hexdigest()==GATE,"frozen evaluation")
    data = json.loads(raw)
    require(data["source"]==ARCHIVE and data["price"]==PRICE,"rules")
    return data["cells"]


def act(cells,i,x):
    row = cells[i]
    options = dict(row["controls"],selected=row["selected"],threshold=int(x>row["threshold"]))
    require(sorted(options)==sorted(ARMS) and set(options.values())<={0,1},"control")
    return [options[name] for name in ARMS]


if __name__=="__main__":
    cells = frozen()
    for line in sys.stdin:
        i,x,ident = line.split()
        actions = act(cells,int(i),int(x))
        print(ident,*actions,flush=True)
