"""Recompute the timing table from raw samples. Standard library only."""
from hashlib import sha256
import json
from statistics import median

from e2_tile import fragment, WIDTHS
from hia_lower import digest, E2, ROOT, lower, check


def read(samples):
    a = samples["samples_ns"]
    check(len(a)==24 and all(type(x) is int and x>0 for x in a),"positive times")
    check((median(a),min(a),max(a))==(samples["median_ns"],samples["min_ns"],
                                   samples["max_ns"]),"timings")
    return a


def main():
    file = ROOT/"e2_tile.json"
    check(digest(file)=="961c4e4ae7e39cbf4e6f6a0043ca7f9fa46b76d577c0972fe688b7e189cf47ef","run")
    d = json.loads(file.read_bytes())
    baseline = ROOT/"e2_shard.json"
    pr = json.loads(baseline.read_bytes())
    check(d["source"]==E2 and d["generator"]==digest(ROOT/"e2_tile.py") and
          d["prior"]==digest(baseline) and d["self_hosted"] is False,"pins")
    check(sorted(map(int,d["builds"]))==list(WIDTHS),"widths")
    for key,g in d["builds"].items():
        raw = fragment(int(key))
        check(g["source"]==sha256(raw).hexdigest() and
              g["c"]==sha256(lower(raw.decode()).encode()).hexdigest(),"lowering")
        check(g["header"]==digest(ROOT/"hia_f64.h") and
              g["lowerer"]==digest(ROOT/"hia_lower.py") and
              g["objects"]["first"]==g["objects"]["second"],"build")
    max_err = max_grad = 0
    for t,stage,old in zip(d["timings"],d["stages"],pr["seeds"],strict=True):
        check(t["seed"]==stage["seed"]==old["seed"] and t["weights"]==old["stages"][0]["digest"],
              "seed")
        check(t["methods"].keys()==stage["match"].keys()==d["builds"].keys(),"methods")
        tm = median(read(t["folded"]))
        max_err = max(t["abs_max"],max_err)
        for key in map(str,WIDTHS):
            for a,b in zip(stage["match"][key],old["stages"],strict=True):
                check((a["step"],a["digest"])==(b["step"],b["digest"]),"readout identity")
                max_err = max(max_err,a["max_error"])
                max_grad = max(max_grad,a["grad"])
            v = {k:read(x) for k,x in t["methods"][key].items()}
            for total,l,r in (("pool_total","pool_local","pool_merge"),
                              ("checked_total","local","merge")):
                check(v[total]==[a+b for a,b in zip(v[l],v[r],strict=True)],"sample sum")
            checked = median(v["checked_total"])
            fast = median(v["pool_total"])
            base = t["methods"]["1"]["checked_total"]["median_ns"]
            print(t["seed"],key,"%.4f %.4f %.4f %.3f %.3f"%(
                  fast/1e6,checked/1e6,tm/1e6,base/checked,checked/tm))
    check(max_err<1e-9 and max_grad<2e-6,"numeric bounds")
    print(max_err,max_grad)


if __name__=="__main__":
    main()
