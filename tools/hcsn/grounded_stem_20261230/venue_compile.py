"""Freeze integer profiles and independently check that 9 single assignments were realized physically."""
from pathlib import Path
import json
import venue_sensor as v
from booking_trial import pin,require
D=Path(__file__).resolve().parent


def load(k):
    return json.loads((D/k).read_bytes())


def construct():
    d=load("venue_edits2.json")
    physical=load("venue_physical.json")
    result=d["outcomes"]
    chosen=result["prior"]["path"]
    require(d["features"]==list(v.FEATURES) and d["cases"]==559 and len(chosen)==10,"support")
    require(physical["rollbacks"]==9 and physical["shape"]==[1017,960],"physical")
    require(physical["parent"]==load("booking_reg_physical.json")["read"]["full"],"parent")
    for physical_record,row in zip(physical["path"],chosen,strict=True):
        require(physical_record["read"]==row["w"] and 0<=physical_record["rounded_error"]<.25,"readback")
    for a,b,p in zip(chosen[:-1],chosen[1:],physical["coordinates_row_column_new_old"],strict=True):
        idx=v.FEATURES.index(a["edit"]["field"])
        require(p==[57,107+idx,b["w"][idx],a["w"][idx]] and b["objective"]>a["objective"],"edit")
    require(sum(c["lost"] for c in chosen[-1]["summary"].values())==0,"loss")
    weights={k:result[k]["path"][-1]["w"] for k in ("flat","transfer","reverse")}
    weights.update(seed=list(v.INITIAL),prior=physical["path"][-1]["read"])
    require(weights["flat"][-2:]==[0,0] and weights["seed"]==physical["path"][0]["read"],"control")
    return dict(weights=weights,feature_order=d["features"],model=physical["path"][-1]["full"],
                source=pin(D/"venue_edits2.json"),tests_seen=False,external_actions=0)


if __name__=="__main__":
    print(json.dumps(construct(),sort_keys=True))
