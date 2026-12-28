"""Recheck the complete paired runs and the eight catalog scenarios."""
from pathlib import Path
from fractions import Fraction as F
from lineage_source import check,digest,wire
from reg86_review import interpret
from reg76_launch import ORDER
import json,sys


def load(k):
    return json.loads(Path("reg90_"+k+".json").read_bytes())


def verify():
    src=load("trial")
    pin=load("build")
    names=load("names")
    check(src["names"]==digest(names) and len(set(names))==len(names)==131)
    check(pin["pool"]["deps"]==pin["one"]["deps"] and pin["pool"]["source"]!=pin["one"]["source"])
    check(pin["pool"]["fixture"]==pin["one"]["fixture"])
    check(len(src["rounds"])==10)
    ratios={}
    for key,x in src["cpu_ns"].items():
        check(x==sum(b[key] for b in src["rounds"]))
        ratios[key]=str(F(x,src["cpu_ns"]["original"]))
    check([a[:2] for a in src["validated"]]==[[s,v] for s in
          ("base","same_name","missing","wrong_class") for v in (0,1)])
    same=[a[2] for a in src["validated"]]
    check(same[0]==same[1]==same[2] and same[2]!=same[3] and len(set(same[2:]))==6)
    runs={tag:interpret(load(tag),pin,order) for tag,order in (("pilot",ORDER[:2]),("full",ORDER))}
    return dict(trial=digest(src),ratios=ratios,**runs)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(verify()))
