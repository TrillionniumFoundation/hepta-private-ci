from .run import HERE
from .tree import FORMS,INTERVALS
import json


d = json.loads((HERE/"results.json").read_bytes())
for tag,row in d["evaluation"]["panels"].items():
    print(tag)
    for s in INTERVALS:
        values = row["metrics"]
        print(s,*(round(values[f"tree/{s}/{arm}"][0]/1e12,8)
              for arm in ("ok/partial","first7/strict","first7/partial","off7/partial")))
    for form in FORMS:
        print(form,*(round(row["metrics"][f"{form}/8/off{i}/partial"][0]/1e12,8) for i in range(1,8)))
