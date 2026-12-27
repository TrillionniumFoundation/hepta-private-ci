import json
from statistics import mean
from .observer import NAMES,SEEDS
from .run import HERE


r = json.loads((HERE/"results.json").read_bytes())
print(r["training"]["meta"])
for k,rows in r["evaluation"]["scores"].items():
    for mode in NAMES:
        entries = [rows[f"{seed}/{mode}"] for seed in SEEDS]
        gains = [v[3]/10**12 for v in entries]
        print(k,mode,entries[0][4],mean(v[4] for v in entries[1:]),
              *[round(x,7) for x in (gains[0],mean(gains[1:]),min(gains[1:]),max(gains[1:]))],
              sum(x>0 for x in gains[1:]),max(v[2] for v in entries))
