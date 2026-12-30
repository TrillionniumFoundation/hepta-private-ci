"""After-lock check of complete trajectories from independently measured character maps."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import re

HERE=Path(__file__).resolve().parent
R=json.loads((HERE/"RESULTS.json").read_bytes())
assert R["lock_sha256"]==hashlib.sha256((HERE/"FROZEN.json").read_bytes()).hexdigest()
GOALS=re.findall(r'"(\d{4})"',(HERE.parent/"pixel_cell"/"Lens.java").read_text())
assert len(GOALS)==8
IDENTITY=list(range(10))
SWAP=[1,0]+list(range(2,10))


def simulate(key,echo,goal):
    t=Counter(n=1,reset=1)
    if sorted(key)!=IDENTITY:
        t.update(empty=1,seen=1)
        return t
    actual=""
    for j,token in enumerate(goal):
        digit=key.index(int(token))
        actual+=str(digit)
        if echo[digit]!=int(token):
            t.update(taps=j+1,seen=j+2,residual=1)
            return t
    t.update(stores=1,taps=6,seen=7,clears=1,undo=1,empty=1,done=1)
    if actual==goal:
        t.update(good=1)
    else:
        t.update(wrong=1,falseDone=1)
    return t


def values(v):
    return dict(zip(R["schema"],v))


def match(counter,row,identity):
    observed=values(row)
    predicted={key:counter[key] for key in observed}
    assert observed==predicted,(identity,observed,predicted)


count=0
for font,arms in R["predictions"].items():
    for arm,evidence in arms.items():
        if arm=="RAW":
            continue
        for role in (1,2,3):
            keys=evidence.get("assigned",evidence["single"]) if role&1 else IDENTITY
            echo=evidence["single"] if role&2 else IDENTITY
            expected=Counter()
            for goal in GOALS:
                for _ in range(2):
                    expected+=simulate(keys,echo,goal)
                    count+=1
            match(expected,R["normal_by_style"][font][str(role)][arm],(font,arm,role))
assert count==3456
for arm in ("CAL","EXACT"):
    for role in (1,2,3):
        expected=Counter()
        for _ in range(4):
            for goal in GOALS:
                expected+=simulate(SWAP if role&1 else IDENTITY,
                                   SWAP if role&2 else IDENTITY,goal)
        match(expected,R["tasks"]["bad"][str(role)][arm],("bad",arm,role))
for a,(n,eq) in R["undo_pairs_n_same"].items():
    assert n==eq==96
for f,banks in R["calibration"].items():
    for a,r in banks.items():
        assert r["initial"]!=r["bad"] and r["initial"]==r["restored"]
assert sum(v[0] for roles in R["tasks"].values() for arms in roles.values()
           for v in arms.values())==R["total_trials"]==8176
print("Reconstructed",count,"normal adapted trajectories across 216 cells, 192 mislabelled",
      "calibration trials across 6 cells, and checked 672 paired rollback traces.")
