import json
from .run import HERE
from .tree import STYLES

data = json.loads((HERE/"results.json").read_bytes())
old = json.loads((HERE.parent/"direct_cancel_graph/results.json").read_bytes())
for name,panel in data["training"]["panels"].items():
    for style in STYLES:
        print(name,style,[x[style]["weight"] for x in panel["selected"]])
for name,panel in data["evaluation"]["panels"].items():
    print(name,panel["comparisons"],panel["oracle"])
    for rule,v in panel["metrics"].items():
        print(rule,v["loss"]/1e12,v["macro"]/1e12,v["hits"],v["false"],v["pairs"]["raw/0"])
    for rule in ("ring","learned","large","central"):
        v = old["evaluation"]["panels"][name]["metrics"][rule]
        print(rule,v["loss"]/1e12,v["macro"]/1e12)
