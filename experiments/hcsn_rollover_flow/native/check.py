"""Recheck HIA source identities, threshold arithmetic and reported decisions offline."""
from pathlib import Path
import csv
import hashlib
import json
import math
import numpy as np
from .persistence import table

d = Path(__file__).resolve().parent
r = json.loads((d/"verification.json").read_text())
for label, name in (("energy", "above"), ("peak", "peak")):
    cfg = r[label]
    src = (d/(name+".hia")).read_bytes()
    assert hashlib.sha256(src).hexdigest() == cfg["source"]
    wl = (d/(name+"_workload.json")).read_bytes().rstrip(b"\n")
    assert hashlib.sha256(wl).hexdigest() == cfg["workload"]
    cases = json.loads(wl)["cases"]
    assert len(cases) == cfg["case_count"]
    for case in cases:
        x, y, t = case["arguments"]
        v = x*x+y*y if label=="energy" else max(x,y)
        assert case["expected"]["values"] == [v>t]
    print(name, len(cases), "arithmetic expectations")
assert 2*65535**2 < 2**64
assert math.ceil(2*(4096*.0227+.5)**2) == 17477
assert math.floor(2*(4096*.0147-.5)**2) == 7130
assert 4096*.0105+.5 <= 58
assert 4096*(.0368-.01)-.5 > 90
# Enclose the value on every relevant interval ignoring coefficient signs.
cells = table()[2048-29:2048+29,:4]
extent = np.abs(cells[:,1:]).sum(1)
assert np.min(cells[:,0]-extent)>1.00001
assert np.max(cells[:,0]+extent)<1.24999
assert .004 * math.sqrt(.6) < .014 * (1-.69)
def rows(name):
    with (d/(name+".csv")).open() as f:
        return list(csv.DictReader(f))
def key(x):
    return tuple(x[i] for i in ("hold","noise","dt","age"))
lookup={}
for s in ("hold","guard","boost","replicate","speed","peak"):
    for a in rows(s):
        assert int(a["wrong_accepted"]) <= int(a["accepted"]) <= 2700
        assert int(a["valid_correct"]) <= int(a["accepted"])
        assert int(a["before"])==1437
        if s=="peak":
            b = lookup[key(a)]
            for item in ("changed","after","max_quant","immediate_ties"):
                assert a[item]==b[item]
        elif float(a["tau"])==.001:
            lookup[key(a)]=a
assert len(rows("peak"))==27
print("Matched forced decisions across energy and peak runs.")
