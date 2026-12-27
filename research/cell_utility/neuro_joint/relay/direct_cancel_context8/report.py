from .run import HERE
from .ledger import UNIT,decode
import json


for label,v in json.loads((HERE/"results.json").read_bytes())["reports"].items():
    print(label,round(v["optimum"]/UNIT,9),v["strict"],v["tied"],decode(v["table"]),
          [round(z/UNIT,9) for z in v["margins"]])
