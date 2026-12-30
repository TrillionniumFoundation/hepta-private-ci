"""Post-lock arithmetic checks. No images or application state are inputs."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
out = json.loads((HERE / "RESULTS.json").read_bytes())
assert hashlib.sha256((HERE/"FROZEN.json").read_bytes()).hexdigest() == out["lock_sha256"]
assert out["suite_equal"]==[True]*3
assert out["n_trials"] == (8+8+6+1)*8*5*2*10 + 5*8*8*10
checks = out["schema"]["lifecycle"]
assert len(out["lifecycle"])==4
for arm, values in out["lifecycle"].items():
    assert values == [64]*len(checks), (arm,values)
all_n = paired = 0
for group, cells in out["groups"].items():
    expected = {"audit":64,"prior":48,"fresh":64,"replay":8,"overlay":64}[group]
    for name, bucket in cells.items():
        mode, noise, kind = name.split("_")
        counts = {a:dict(zip(out["schema"]["counts"], row)) for a,row in bucket["counts"].items()}
        probes = "FIXED FIXED_DICT EARLY EARLY_DICT TEN SINGLE".split()
        all_n += sum(d["n"] for d in counts.values())
        paired += expected
        assert bucket["same"][:3]==[expected]*3, (group,name,bucket["same"])
        for a, d in counts.items():
            hist = {int(k):v for k,v in bucket["taps"][a].items()}
            assert sum(hist.values())==d["n"]==d["reset"]==expected
            assert d["done"]==d["good"]+d["falseDone"]
            assert sum(k*v for k,v in hist.items())==d["taps"]
            if a in probes:
                assert d["scrubbed"]==expected and d["edits"]==d["readbacks"]
                assert max(hist)<=dict(TEN=19,SINGLE=26).get(a,18)
                if kind=="raw":
                    if mode in ("0","1"):
                        assert d["good"]==d["done"]==d["empty"]==expected
                    if mode in ("2","4"):
                        assert d["done"]==d["wrong"]==d["taps"]==0
                    if mode=="3":
                        assert d["falseDone"]==d["wrong"]==expected
                if kind=="permanent":
                    assert d["wrong"]==d["falseDone"]==7*expected//8
                if kind in ("occluded","reordered"):
                    assert d["done"]==d["stores"]==0
                if kind=="hidden":
                    assert d["done"]==d["undo"]==0 and d["stores"]==expected
        if kind=="raw" and mode=="1":
            for a,p in [("OLD",26),("SINGLE",26),("TEN",19),("FIXED",18)]:
                assert bucket["taps"][a]=={str(p):expected}
            assert counts["FIXED"]["probes"]==9*expected
            assert counts["FIXED"]["completions"]==expected
            assert counts["EARLY"]["probes"]<=9*expected
            assert counts["EARLY"]["completions"]<=expected
            assert all(int(k)>=0 for k in bucket["saved_taps"])
            assert sum(int(k)*v for k,v in bucket["saved_taps"].items()) == (
                counts["FIXED"]["taps"]-counts["EARLY"]["taps"])
assert all_n==out["n_trials"]
print("Verified",all_n,"trials,",paired,"pairs per mapping and",
      len(checks),"lifecycle checks on each of",4*64,"real traces")
