import json
from .run import HERE
from .ledger import UNIT,SCHEDULES,BASES


for tag,case in json.loads((HERE/"results.json").read_bytes())["scenarios"].items():
    for base in BASES:
        for method in SCHEDULES:
            row = case["alternatives"][base][method]
            print(tag,base,method,row["extra"],row["harms"],
                  {k:row[k]/UNIT for k in ("total","topup","min_external","pooled","realized","safe")})
