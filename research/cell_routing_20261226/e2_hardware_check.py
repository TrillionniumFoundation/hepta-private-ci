"""Offline check of saved identities, replicated outputs, interval limits and timers."""
from pathlib import Path
from statistics import median
import json

from e2_shard_audit import read,need
from hia_lower import FLAGS, E2, E2_LINKED, digest

BASE = Path(__file__).resolve().parent
INPUT = "351c9a9fc8e5bc7b39c29c650eb40359ac7e77fe15192b37300adcba492519f8"
PREVIOUS = "e81f536aec06aafeefda22780a9db37e0d54ccc86f30ab00ce651f936d74c93b"


def audit(report,ref):
    need(report["prior"]==PREVIOUS and report["native"]==ref["image"])
    need(report["linked"]==E2_LINKED and report["source"]==E2==digest(BASE/"e2_shard.hepta"))
    built = report["build"]
    need(built["source"]==E2 and built["objects"]["first"]==built["objects"]["second"])
    need(built["header"]==digest(BASE/"hia_f64.h") and built["lowerer"]==digest(BASE/"hia_lower.py"))
    need(built["self_hosted"] is report["self_hosted"] is False and built["flags"]==FLAGS)
    need(all(built["instructions"][op]>0 for op in ("addsd","mulsd","divsd")))
    rows = []
    for s,u,v,t in zip(range(2801,2804),report["seeds"],ref["seeds"],report["times"],strict=True):
        need(u["seed"]==v["seed"]==t["seed"]==s and len(u["local"])==32)
        for a,b in zip(u["local"],v["local"],strict=True):
            need(all(a[k]==b[k] for k in ("rows","stats","slot","ticket","cell")))
        for name,a,b in zip(("full","withdraw","rejoin"),u["stages"],v["stages"],strict=True):
            need(a["step"]==name and a["digest"]==b["digest"] and a["dev"]==b["dev"])
            need(0<=a["autograd_norm"]<=2e-6 and len(a["abs_max"])==4)
            need(all(0<=x<=1e-9 for x in a["abs_max"]))
            for i,x,y in zip(range(4),a["heads"],b["heads"],strict=True):
                need(i==x["slot"]==y["slot"] and x["wire"]==y["wire"] and x["readout"]==y["readout"])
        methods = t["methods"]
        need(set(methods)=={"local32","merge4","call_sum","dense_masked",
                            "dense_prepared","folded_prepared"})
        for item in methods.values():
            v = item["samples_ns"]
            need(len(v)==12 and all(type(x) is int and x>0 for x in v))
            need((min(v),median(v),max(v))==(item["min_ns"],item["median_ns"],item["max_ns"]))
        def series(n):
            return methods[n]["samples_ns"]
        need(all(x+y==z for x,y,z in zip(series("local32"),series("merge4"),
                                           series("call_sum"),strict=True)))
        need(set(t["abs_max"])=={"dense_masked","dense_prepared","folded_prepared"})
        need(all(0<=e<=1e-9 for e in t["abs_max"].values()))
        old = t["one_original_local_ns"]+t["one_original_merge_ns"]
        fast = methods["call_sum"]["median_ns"]
        rows.append(dict(seed=s,software_over_lowered=old/fast,
                         lowered_over_torch_folded=fast/methods["folded_prepared"]["median_ns"]))
    return rows


if __name__=="__main__":
    print(json.dumps(audit(read("e2_hardware.json",INPUT),read("e2_shard.json",PREVIOUS))))
