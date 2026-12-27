from .run import HERE
import json


data = json.loads((HERE/"results.json").read_bytes())
for name,arm in data["learned"].items():
    print(name,arm["indices"],{k:sum(v.values()) for k,v in arm["costs"].items()})
for tag,row in data["evaluation"]["panels"].items():
    b = row["bounds"]
    print(tag,"timely, expected minimum, minimum expectation, hindsight",
          row["timely"],b["expected_worst"],b["fixed"]["worst"],b["oracle"])
    for rule in ("shape","volume","static","dynamic"):
        m = row["arms"][rule]
        print(rule,m["absolute"]["worst"],m["absolute"]["mean"],m["contrast"]["shape"]["worst"],
              m["contrast"]["shape"]["difference_of_minima"])