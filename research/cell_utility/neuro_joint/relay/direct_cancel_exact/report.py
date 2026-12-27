import json
from fractions import Fraction
from .run import HERE


o = json.loads((HERE/"results.json").read_bytes())
for key,value in o["evaluation"]["groups"].items():
    print(key,value["total"])
    print({k:float(Fraction(t)) for k,t in value["margin"].items()})
    for tag,v in value["widths"].items():
        print(tag,v)
