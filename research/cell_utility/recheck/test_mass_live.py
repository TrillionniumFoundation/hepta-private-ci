"""Controls for receipt binding. This tests consistency, not proof of execution."""
import copy
import json
import sys
from pathlib import Path
from .mass_live_check import evaluate
from .mass_inputs import code,need


def controls(root,cached):
    def reject(name,doc,mode=True):
        try:
            evaluate(root,doc,mode)
        except ValueError as ex:
            need(str(ex)==name,"unexpected "+str(ex))
            return
        raise ValueError("accepted "+name)
    reject("receipt type",cached,False)
    mock = copy.deepcopy(cached)
    mock.pop("control")
    reject("forward count",mock,False)
    target = ["round","prequential transcript","admission","support identity","deleted","teacher"]
    for i,label in enumerate(target):
        d = copy.deepcopy(cached)
        one = d["results"][0]
        if i==0:
            one["order"][4] = one["order"][0]
        if i==1:
            one["order"][:2] = one["order"][:2][::-1]
        if i==2:
            one["edits"][1] += 1
        if i==3:
            d["states"].reverse()
        if i==4:
            d["revoked"][0][1][0][0] += 1
        if i==5:
            one["peak"] = 3
        reject(label,d)
    return ["receipt type","forward count",*target]


if __name__=="__main__":
    print(code(controls(sys.argv[1],json.loads(Path(sys.argv[2]).read_bytes()))))
