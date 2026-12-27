import json
from .run import HERE


rec = json.loads((HERE/"results.json").read_bytes())
for tag,r in rec["evaluation"]["panels"].items():
    if "dense" in tag:
        continue
    b = rec["choice"]["bills"][tag]
    print(tag,*(b.get(x,0) for x in ("rounds","compared","matches","positive","applied","repeated","changed","up","down","wire")),
          r["floor"]/1e12,r["gain"]/1e12,r["tasks"],r["receivers"],r["worst"]/1e12)
