"""Build the closed numeric workload and compare either local or GPU results to the exact law."""
from pathlib import Path
import json
import math
import sys
from slot_fft import solve
from slot_law import HERE,NAMES,check,data,dump,pin


def run(file,source=None):
    payload = [data(k) for k in NAMES]
    job = (HERE/"slot_fft.py").read_bytes().replace(b"DATA = None",b"DATA = "+dump(payload).strip())
    if source is None:
        with file.open("xb") as out:
            out.write(job)
        print(pin(job),len(job))
        return
    check(job==file.read_bytes(),"device source")
    if source=="local":
        result = [solve(d,None) for d in payload]
    else:
        obj = json.loads(Path(source).read_bytes())
        check("T4" in obj["device"],"expected GPU")
        result = obj["results"]
    reports = {}
    for name,entry in zip(NAMES,result,strict=True):
        law = json.loads((HERE/f"slot_law_{name}.json").read_bytes())
        check(entry["mass"]==law["mass"] and entry["mode"]==law["max_index"],"identity")
        check(entry["quantiles"]==law["quantiles"] and entry["error"]<1e-9,"quantiles")
        errors = [abs(z-float(expected[k])) for vector,expected in zip(entry["cuts"],law["cuts"],strict=True)
                 for z,k in zip(vector,("less","equal","more"),strict=True)]
        check(all(math.isfinite(x) and x<1e-9 for x in errors),"tails")
        reports[name] = dict(cuts=len(errors),mode=entry["mode"],max_error_lt_1e_9=True,mass=law["mass"])
    print(json.dumps(dict(digest=pin(job),checked=reports),indent=2,sort_keys=True))


if __name__=="__main__":
    run(Path(sys.argv[1]),*sys.argv[2:])
