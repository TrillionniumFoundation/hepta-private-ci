import json
from .run import HERE
from ..direct_cancel_suffix.envelope import PRICES


data = json.loads((HERE/"results.json").read_bytes())
for name,report in data["results"].items():
    print(name)
    for p in PRICES:
        row = report["prices"][str(p)]
        print(str(p),*(round(row[tag]/1e12,9) for tag in ("single","greedy","lower","upper","old","static",
                                                         "low_margin","high_margin","largest_interval")),
              row["improved"],row["exact"])
