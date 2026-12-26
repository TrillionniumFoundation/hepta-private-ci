from fractions import Fraction as F
import json
from .run import HERE,MODES


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    print("wire",data["wire"],"sunk",data["sunk"])
    for role in ("original","exchanged"):
        print(role,data[role])
    for key in ("time.json","time_repeat.json"):
        clock = json.loads((HERE/key).read_bytes())
        print(clock["labels"])
        for mode in (*MODES,"different","missing"):
            row = clock[mode]
            print(key,mode,"medians",row["time"]["median"],"reads",row["reads"]["sum"])
    selection = data["exchanged"]["fresh"]["permit"]
    cap = selection["net"]["name"]
    print("same provisioning vs appendix",F(32,cap+16*data["sunk"]))


if __name__=="__main__":
    report()
