"""Validate all secondary order statistics and first-panel contributions from committed aggregates."""
from pathlib import Path
from hashlib import sha256
import json
import math
from transfer_sensitivity import gates, mean
from transfer_input import NAMES, check
from transfer_score import score, digest


def read(root):
    p = json.loads((root/"sensitivity_report.json").read_bytes())
    p["orders"] = json.loads((root/"sensitivity_orders.json").read_bytes())
    actual = sha256((json.dumps({**p,"orders":{int(i):v for i,v in p["orders"].items()}},allow_nan=False,sort_keys=True,separators=(",",":"))+"\n").encode())
    check(actual.hexdigest()=="f7f3394d587d32a6e8ca2f44f97a3e2bec637d7ea7196f11d9a2bab44d768467", "raw result")
    check(digest(root/"transfer_sensitivity.py")==p["code"],"code")
    origin = score(root)
    check(origin["run"]==p["root"] and not origin["all_pass"],"parent")
    check(not p["independent_tasks"] and p["reanalysis"] and not p["consumers"] and not p["settlement"],
          "scope")
    check(set(p["orders"])=={str(i) for i in range(24)},"orders")
    for teacher in NAMES:
        x = p["original"][teacher]
        for j,expected in enumerate(origin["panels"][teacher]["gains"]):
            check(abs(math.fsum(v[j+1] for v in x["slices"].values())-expected)<2e-12,"slices")
            check(abs(x["means"]["primary"]["full"][j]-expected)<2e-12,"replay")
        check(sum(y[0] for y in x["slices"].values())==origin["panels"][teacher]["positions"],"positions")
    for rule,s in p["summary"].items():
        n = 0
        for order in p["orders"].values():
            check(set(order)==set(NAMES),"teachers")
            n += all(gates(order[t][rule]) for t in NAMES)
        check(n==s["pass_all"],"conjunction")
        for teacher in NAMES:
            deltas = [order[teacher][rule] for order in p["orders"].values()]
            a = s["panels"][teacher]
            check(a["avg"]==mean(deltas) and a["pass_count"]==sum(map(gates,deltas))
                  and a["worst"]==min(v[0] for v in deltas), "summary")
    return {rule:s["pass_all"] for rule,s in p["summary"].items()}


if __name__=="__main__":
    print(read(Path(__file__).resolve().parent))
