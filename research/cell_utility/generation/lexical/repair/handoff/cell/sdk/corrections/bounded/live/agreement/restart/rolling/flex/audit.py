"""Exhaustive independent schedule check performed only after the action trace is closed."""
from collections import Counter
import json
import sys

from prefix import encoded
from stream_owner import require
from .market import inventory, cases, synthetic


def reference(root):
    if root == "--synthetic":
        return synthetic
    options = {}
    for row in inventory(root).values():
        for day,d in row["dates"].items():
            if d["status"] != "available":
                continue
            key = row["origin"],row["destination"],day
            qualifies = d["prices"]["economy"] <= 250 and d["available_seats"]["economy"] > 0
            options[key] = options.get(key,False) or qualifies
    return lambda q: "E" if q not in options else ("Y" if options[q] else "P")


def inspect(root,side,episodes):
    tasks = cases(side,root=="--synthetic")
    true = reference(root)
    outcomes = [tuple(true(q) for q in case) for case in tasks]
    possible = Counter()
    subtotal = {}
    for log in outcomes:
        if log[0] == "Y":
            possible.update(first=1)
        else:
            possible.update({log[0]+("S" if log[1]=="Y" else "-")+("D" if log[2]=="Y" else "-"):1})
    for name,rows in episodes.items():
        count = Counter()
        for truth,(order,log) in zip(outcomes,rows,strict=True):
            if truth[0] == "Y":
                require(order == "-" and log == "Y","unnecessary followup")
            else:
                require(order in ("S","D"),"tail")
                expected = "".join(truth[j] for j in ((0,1,2) if order=="S" else (0,2,1)))
                end = expected.find("Y")+1 or 3
                require(log == expected[:end], "incorrect status or extra probe")
                if name in ("SS","SD","DS","DD"):
                    require(order == name["EP".index(log[0])], "wrong deterministic action")
            require(("Y" in log) == ("Y" in truth),"wrong answer")
            count.update(valid=1,found=int("Y" in truth),early=int("Y" in log[:2]),
                         unavailable=int("Y" not in log),calls=len(log))
        subtotal[name] = count
    return dict(all_options=3*len(tasks), opportunities=possible, checked=subtotal)


if __name__ == "__main__":
    result = inspect(sys.argv[1],int(sys.argv[2]),json.load(sys.stdin))
    sys.stdout.buffer.write(encoded(result))
