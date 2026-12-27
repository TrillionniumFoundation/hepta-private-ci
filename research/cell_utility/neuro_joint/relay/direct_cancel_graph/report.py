import json
from .run import HERE

data = json.loads((HERE/"results.json").read_bytes())
for name,panel in data["training"]["panels"].items():
    print(name,panel["labels"],panel["overlap"],panel["costs"]["optional"])
    for label in ("learned","optional","large"):
        print(label,[row[label] for row in panel["picks"]],panel["edges"][label])
for name,panel in data["evaluation"]["panels"].items():
    print(name,"fixed oracle",panel["oracle"]/1e12,"receiver oracle",panel["receiver_oracle"]/1e12)
    print(panel["comparisons"])
    metrics = panel["metrics"]
    for label,row in metrics.items():
        print(label,*(round(row[k]/1e12,8) for k in ("loss","macro","hits","false")),row["paired"]["local"])
    if name in ("all","unseen"):
        for row in panel["receivers"]:
            if row["tasks"]:
                print(row["panel"],row["cell"],row["tasks"],row["pilot"],row["best"],
                      *(round(row["loss"][k]/1e12,6) for k in ("local","ring","learned","dense")))
