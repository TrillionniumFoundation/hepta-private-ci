"""Check separability and the train/query interaction in the memory rotation."""
from itertools import product
import json
from pathlib import Path

from meter_source import HERE,check

ARMS = ["00","10","01","11"]


def read(key):
    return json.loads((HERE/(key+".json")).read_bytes())


def evaluate():
    summary = {a+b:dict(reset=[0,0],later=[0,0],all=[0,0],groups=0,joint=0,waves=0)
               for a,b in product(ARMS,repeat=2)}
    for i in range(4):
        result = read(f"memory_factor{i}")
        dev = read(f"memory_dev{i}")["totals"]
        check(result["wave"]==i,"phase")
        table = result["delta"]
        check(set(table)==set(summary),"arms")
        for k,v in table.items():
            for j,field in enumerate(("loss","hits")):
                x = v[field]
                check(len(x)==5 and x[0]==table[k[:3]+"0"][field][0],"first")
                check(x[1:]==table[k[:2]+"0"+k[3]][field][1:],"later")
                if k=="0000":
                    check(not any(x),"reference")
                if k=="1111":
                    check(sum(x)==dev["wrong_day"][field]-dev["median"][field],"comparison")
                summary[k]["reset"][j] += x[0]
                summary[k]["later"][j] += sum(x[1:])
                summary[k]["all"][j] += sum(x)
            check(0<=v["joint"]<=v["wins"]<=10,"groups")
            summary[k]["groups"] += v["wins"]
            summary[k]["joint"] += v["joint"]
            summary[k]["waves"] += int(sum(v["loss"])<0)
    def contrast(pos,neg):
        return [sum(summary[k]["all"][i] for k in pos)-sum(summary[k]["all"][i] for k in neg)
                for i in (0,1)]
    return dict(layout="train reset/later + use reset/later; [loss,hits] vs 0000",
                diagonal_interaction=contrast(["1111","0000"],["1010","0101"]),
                rotation_interaction=contrast(["1111","0000"],["1100","0011"]),
                summary=summary)


if __name__=="__main__":
    print(json.dumps(evaluate(),sort_keys=True,indent=2))
