"""Read-only checks of bitmask identities, earlier maps, and action/cancellation counts."""
import hashlib
import json
from collections import Counter,defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
d=json.loads((HERE/"RESULTS.json").read_text())
lock=(HERE/"FROZEN.json").read_bytes()
assert d["lock_sha256"]==hashlib.sha256(lock).hexdigest()
assert d["bank"]["n"]+d["bank"]["skipped"]==90
previous=json.loads((HERE.parent/"pixel_transfer"/"RESULTS.json").read_text())
def count(state,arm):
    return {"PEN":True, "FORCE":True, "GATE":bool(state&1), "NEG":bool(state&2),
            "GEO":bool(state&4), "DUAL":state in (6,7), "STRICT":state==7,
            "SAFE_FORCE":state==7}[arm]
rasters=0
for key,samples in d["samples"].items():
    f,pose=key.split("_")
    f=int(f)
    assert len(samples)==35
    for i,row in enumerate(samples):
        best,bad,mask,geometry,top,gap,neg=row
        rasters+=1
        if f<7 and (i<20 or i==34):
            old=previous["samples"][f"{(2,3,4,5,6,8,9)[f]}_{pose}"]
            y=old["predictions"][min(i,20)]
            assert y[1]==best and y[2]==(best if mask&1 else -1)
        if best>=0:
            assert bool(mask&4)==(geometry==0)
            if abs(top-.52)>.000002 and abs(gap-.07)>.000002:
                assert bool(mask&1)==(top>.52 and gap>.07)
            if abs(top-neg-.035)>.000002:
                assert bool(mask&2)==(top>neg+.035)
for split,views in d["joint"].items():
    for cat,buckets in views.items():
        for arm,totals in d["single"][split][cat].items():
            n=c=w=0
            for mask,(size,ok,wrong) in buckets.items():
                n+=size
                if mask!="invalid" and count(int(mask),arm):
                    c+=ok
                    w+=wrong
            assert totals==[n,c,w,n-c-w]
trials=0
for split,views in d["tasks"].items():
    for cat,arms in views.items():
        if "_" in cat:
            continue
        for arm,totals in arms.items():
            x=dict(zip(d["schema"],totals))
            trials+=x["n"]
            assert x["n"]==x["reset"]
            assert x["done"]==x["good"]+x["falseDone"]
            assert x["wrong"]<=x["stores"] and x["undo"]<=x["stores"]
            assert x["foreignTrials"]<=x["foreignPresses"]
cancelled=0
for split,scenarios in d["cancel"].items():
    for scenario,arms in scenarios.items():
        for arm,values in arms.items():
            c=dict(zip(d["cancel_schema"],values))
            cancelled+=c["n"]
            assert c["fired"]==c["lateIgnored"]
            assert c["retired"]==c["n"]
            assert c["undo"]<=c["stores"] and c["wrong"]<=c["stores"]
            if scenario in ("firstStop","saveStop","noClear"):
                assert c["clearSent"]==0
            if scenario=="hidden":
                assert c["wrong"]==c["stores"]
assert rasters==1540 and trials==13376 and cancelled==4224
print(rasters, "glyphs,",trials,"trials,",cancelled,"cancel tests")
