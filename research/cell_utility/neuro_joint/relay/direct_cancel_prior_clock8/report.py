import json
from fractions import Fraction as F
from .run import HERE
from .evaluate import UNIT,BYTE


for name,panel in json.loads((HERE/"results.json").read_bytes())["evaluation"]["scenarios"].items():
    for k,arm in panel["arms"].items():
        for v,view in arm["views"].items():
            threshold = view["cutoff"]["cold"]
            setup = arm["setup"]["cold"]*BYTE
            print(name,k,v,"bytes",arm["wire"]+arm["setup"]["cold"],
                  "break-even",None if threshold is None else float(F(*threshold)),
                  "actual local",(view["local"]-setup)/UNIT,
                  "actual default, informed, initial",[(x-setup)/UNIT for x in view["net"]])
