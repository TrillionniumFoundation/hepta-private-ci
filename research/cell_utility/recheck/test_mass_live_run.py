"""Standalone controls for a full run. Run as a module with the data directory."""
import json
import sys
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
from .mass_inputs import need,code
from .mass_live_check import evaluate

HERE = Path(__file__).parent


def validate(root):
    receipt = (HERE/"mass_live.json").read_bytes()
    need(sha256(receipt).hexdigest()=="308db300b9d480d1ea9c0d866c477f69e254e2384a31621e09355daaf00f1c31","run pin")
    raw = json.loads(receipt)
    report = evaluate(root,raw,False)
    need(code(report)+"\n"==(HERE/"mass_live_check.json").read_text(),"report")
    need(sum(sum(r["forwards"][:2]) for r in report["runs"])==4038,"calls")
    q = deepcopy(report)
    q["cached"] = True
    for r in q["runs"]:
        r["forwards"] = [0,0,0]
    need(q==json.loads((HERE/"mass_live_cached_check.json").read_bytes()),"control")
    errors = []
    def reject(item,label):
        try:
            evaluate(root,item,False)
        except ValueError as ex:
            need(str(ex)==label,"unexpected "+str(ex))
            errors.append(label)
            return
        raise ValueError("accepted "+label)
    d = deepcopy(raw)
    d["control"] = "cached_actions"
    reject(d,"receipt type")
    for j in range(3):
        d = deepcopy(raw)
        d["results"][j]["forwards"] = [0,0,0]
        reject(d,"forward count")
    d = deepcopy(raw)
    d["results"][2]["events"] = d["results"][1]["events"]
    reject(d,"prequential transcript")
    d = deepcopy(raw)
    d["results"][2]["edits"][1] += 1
    reject(d,"admission")
    d = deepcopy(raw)
    d["revoked"][1],d["revoked"][2] = d["revoked"][2],d["revoked"][1]
    reject(d,"withdrawal")
    d = deepcopy(raw)
    d["revoked"][2][1][1][1] -= 1
    reject(d,"deleted")
    return dict(rejected=errors,calls=4038,control_agrees=True)


if __name__=="__main__":
    print(code(validate(sys.argv[1])))
