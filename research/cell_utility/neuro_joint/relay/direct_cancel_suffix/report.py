from .run import HERE
from .envelope import PRICES
import json

data = json.loads((HERE/"results.json").read_bytes())
for name,d in data["results"].items():
    print(name,"max price",d["low"]/1e12,d["high"]/1e12)
    for p in PRICES:
        row = d["totals"][str(p)]
        print(str(p),*(round(row[k]/1e12,7) for k in ("all","quarter","single","upper","static","upper_vs_static")),
              row["profitable_single"],row["possible"],row["positive"])
