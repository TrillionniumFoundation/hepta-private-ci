from .run import HERE
from .lottery import MODES,decode
import json


r = json.loads((HERE/"results.json").read_bytes())
for key,v in r["training"].items():
    for mode in MODES:
        arm = v[mode]
        print(key,mode,arm["tickets"],[float(n/arm["unit"]) for n in
              (arm["pure"],decode(arm["training"]["value"]),decode(arm["ticket_value"]))])
for tag,row in r["held"].items():
    b = row["deterministic"]
    print(tag,"det, mix, uniform fixed, uniform after",
          [float(x/10**12) for x in (b["oracle"],decode(row["mixed"]["value"]),
                                    b["fixed"]["worst"],b["expected_worst"])])
    for name,p in row["trained"].items():
        print(name,[float(decode(item[k])/10**12) for item in
              (p["absolute"],p["paired"]["shape"]) for k in ("fixed","after")])