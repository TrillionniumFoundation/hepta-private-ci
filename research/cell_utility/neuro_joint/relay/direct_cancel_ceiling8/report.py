import json
from fractions import Fraction as F
from .run import HERE
from .limit import prices,BYTE,READ
from .analysis import QUOTAS


for name,scenarios in json.loads((HERE/"results.json").read_bytes())["scenarios"].items():
    for quota in QUOTAS:
        row = scenarios[str(quota)]
        A,W = row["calls"],row["wire"]
        for view,group in row["views"].items():
            for law,v in group.items():
                fixed,local,sync = [F(*v[k]) for k in ("fixed","local","sync")]
                print(name,quota,view,law,
                      "synchronized net",float(sync-W*BYTE-A*READ),
                      "increment over local",float(sync-local-W*BYTE),
                      "increment over informed",float(sync-fixed-W*BYTE-A*READ),
                      "break-even",prices(v,A,W),v["tests"])
