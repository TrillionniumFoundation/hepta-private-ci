from fractions import Fraction
from statistics import median
import json
from .run import HERE
from .codec import FORMATS


data = json.loads((HERE/"results.json").read_bytes())
timings = json.loads((HERE/"timing.json").read_bytes())
print("synthetic",data["sample_bits"])
for name,row in data["results"].items():
    print(name,"gain",float(Fraction(row["gain_rounded"])))
    for fmt in FORMATS:
        states = list(row["methods"][fmt].values())
        sizes = [r["bytes"] for r in states]
        caps = [float(Fraction(r["cap"])) for r in states if r["cap"]]
        exposed = [r["exposed"] for r in states]
        print(fmt,min(sizes),median(sizes),max(sizes),"keys",min(exposed),max(exposed),
              "cap",(min(caps),max(caps)) if caps else None)
for fmt in FORMATS:
    trials = [t["costs"][fmt] for t in timings]
    print(fmt,"median us per star",{k:round(median(x[k] for x in trials)/24000,2) for k in trials[0]})
