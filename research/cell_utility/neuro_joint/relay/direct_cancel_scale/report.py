import json
from .run import HERE
from .counts import tag,ORDERS,CELLS,PREFIXES,ARMS


r = json.loads((HERE/"results.json").read_bytes())
e = r["evaluation"]["cases"]
for g in ("all","unseen","unseen0","unseen1"):
    for n in CELLS:
        row = e[tag(0,333,n)][g]["metrics"]
        print(g,333,n,[round(row[a][0]/1e12,7) for a in ARMS])
    for m in PREFIXES[:-1]:
        vals = [e[tag(o,m,8)][g]["metrics"]["dense"][0]/1e12 for o in ORDERS]
        print(g,m,8,[round(v,7) for v in vals])