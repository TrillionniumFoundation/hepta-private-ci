from datetime import date,timedelta
import json
from pathlib import Path
import sys
from deferred_check import wire
from fremont_reference import recorded
from grow_apply import main,send
from grow_release import grade
from scale_audit import check
from settle_split_check import digest


def exercise(folder,work,native,learn,gepa):
    work.mkdir(mode=0o700)
    tab = recorded("grow_stage0.json")["prior"]
    inputs,errors = {},{}
    for k,tag in enumerate(sorted(tab)):
        start = date(int(tag[-4:]),9,8)
        items = [[f"{start+timedelta(days=j)}T{h:02}",(h**2+j*19+k*11)%101]
                 for j in range(28) for h in range(24) if (h+j+7*k)%17>0]
        inputs[tag] = items
        errors[tag] = [abs(v-((i*13+k*19)%87)) for i,(_,v) in enumerate(items)]
    request = dict(requests=inputs,index=0)
    send(work/"visible.json",request)
    send(work/"outcomes.json",dict(index=0,missing={},roster=digest(wire(request)),answer=errors))
    key = main("0",folder,work/"visible.json",native,learn,work/"actions.json",work/"cost.json")
    result,times = grade(0,work,gepa)
    check(key==result["actions"])
    for v in result["records"].values():
        s = v["scores"]
        check(s["H0"]==s["E0"]==s["B0"]==s["A16"]==s["parent"]==s["local_E"])
        check(s["same_X"][2]==s["old"][2]==s["same_A16"][2])
    check(result["selection"]["H"]==result["selection"]["E"]==result["selection"]["B"])
    return dict(synthetic=True,hours=sum(map(len,inputs.values())),check=digest(wire(result)),
                actions=key,native=result["native"])


if __name__=="__main__":
    print(json.dumps(exercise(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
