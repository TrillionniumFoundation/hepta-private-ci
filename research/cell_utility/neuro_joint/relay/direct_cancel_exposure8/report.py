import json
from .run import HERE
from .ledger import UNIT,SCALE,INDICES,LOCAL,RING,PRIMARY_ID


j,l,h = map(INDICES.index,(PRIMARY_ID,LOCAL,RING))
for name,row in json.loads((HERE/"results.json").read_bytes())["scenarios"].items():
    v = row["observed"]
    print(name,[v[k][j]/UNIT for k in ("gross","charge","net")],
          v["paid"][l]/UNIT,v["paid"][h]/UNIT,v["free_calendar"]/UNIT)
    print({k:v[k][0]/v[k][1] if v[k] else None
           for k in ("byte_threshold","unit_threshold","gross_threshold")})
    for law,x in row["models"].items():
        print(law,*([a/SCALE for a in item] for item in
              (x["paid_min"],x["paid"][l],x["paid"][h],x["free_calendar"])),
              x["display_uncertainty"]/SCALE,x["signs"])
    advantage = v["free_calendar"]+v["charge"][j]
    print("calendar unit threshold",v["charge"][j]/advantage if advantage>0 else None)
