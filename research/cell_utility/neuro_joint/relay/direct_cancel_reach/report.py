from .run import HERE
from ..direct_cancel_suffix.envelope import PRICES
import json

data = json.loads((HERE/"results.json").read_bytes())
for name,d in data["results"].items():
    print(name,d["changed"],d["low"]/1e12,d["high"]/1e12)
    for p in PRICES:
        r = d["prices"][str(p)]
        print(str(p),*(round(r[k]/1e12,8) for k in ("single","prior","weight","sharp","static","delta")))
