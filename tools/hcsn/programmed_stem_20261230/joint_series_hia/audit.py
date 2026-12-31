"""Independent consistency check including the online extension."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from settings import D,check
sys.path.insert(0,str(D))
import verify as local_review
check(Path(local_review.__file__).resolve()==D/"verify.py","wrong verifier")
verify = local_review.verify
from series_oracle import S


def audit():
    summary = verify()
    data = json.loads((D/"ONLINE.json").read_text())
    for key in ("grid","shift"):
        full = json.loads((D/(key.upper()+".json")).read_text())
        item = data[key]
        check(data["build"]==full["build"] and data["freeze"]==full["freeze"])
        check(item["rows"]==full["counters"]["rows"])
        check(item["trace_sha256"]==full["traces"]["recursive"])
        check(item["protected_changes"]==0)
        check(item["unprotected_changes"]==full["metrics"]["state_final_changed"]["nonzero"])
        check(item["upper_tv"]["max"]>=full["metrics"]["recursive_tv"]["max"])
        check(item["uncertain"]["nonzero"]>=item["unprotected_changes"])
        check(0<=item["replayed_updates"]<=255*item["uncertain"]["streams_nonzero"])
    adaptive = json.loads((D/"ADAPTIVE.json").read_text())
    check(adaptive["build"]==data["build"] and adaptive["freeze"]==data["freeze"])
    for key in ("grid","shift"):
        item = adaptive[key]
        for field in ("rows","trace_sha256","result_sha256","protected_changes"):
            check(item[field]==data[key][field])
        check(item["uncertain"]["nonzero"]<=data[key]["uncertain"]["nonzero"])
        check(item["replayed_updates"]<=data[key]["replayed_updates"])
        check(item["upper_tv"]["max"]<=data[key]["upper_tv"]["max"])
    witness = json.loads((D/"EXAMPLE.json").read_text())
    check(witness["build"]==data["build"] and witness["interface_only"])
    for name,case in witness["cases"].items():
        check(case["real"]==float(name)-1/(4*S) and case["quant"]==float(name)+1/(4*S))
        check(case["protected"]==case["real_final"])
    x = witness["cases"]["0.125"]
    check(x["real_final"]!=x["quant_final"])
    print(json.dumps(summary,sort_keys=True))


if __name__=="__main__":
    audit()
