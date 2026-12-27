from .run import HERE
from .weights import RULES
import json


result = json.loads((HERE/"results.json").read_bytes())
for name,data in result["evaluation"]["panels"].items():
    print(name,data["bytes"],data["rounding"])
    for key,methods in data["supports"].items():
        print(name,key,methods["bytes"],
              [(rule,round(methods["rules"][rule]["best_priced"]/1e12,7)) for rule in RULES])
