import json
from .run import HERE
from .bounds import UNIT,WEIGHT


for label,case in json.loads((HERE/"results.json").read_bytes())["reports"].items():
    s = case["best"]
    witness = case["supports"][s]
    mix = dict(zip(case["names"],witness["mixture"],strict=True))
    print(label,s,case["lower"]/UNIT,case["upper"]/UNIT,
          [x/WEIGHT for x in witness["weights"]],
          {k:v/WEIGHT for k,v in mix.items() if v})
