import json
from fractions import Fraction as F
from .run import HERE
from .evaluate import UNIT,QUOTAS


for tag,scenario in json.loads((HERE/"results.json").read_bytes())["evaluation"]["scenarios"].items():
    for k in QUOTAS:
        row = scenario[str(k)]
        print(tag,k,row["counts"]["paid"],row["wire"],row["success"])
        for view in ("paid","all"):
            rec = row["views"][view]
            print(view,"fixed ceiling",float(F(*rec["constant_ceiling"])/UNIT),
                  "sync-local",rec["local_net"]/UNIT)
            for arm,b in rec["by_rule"].items():
                print(arm,{a:v/UNIT for a,v in b["net"].items()})
