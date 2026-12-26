"""Independent array recheck or device readback. No optimization of a held-out solution."""
import json
from pathlib import Path
import sys

from cube_make import payload
from cube_tensor import scan
from sense_prepare import HERE,check,digest

JOB = "1c81ed43ea14bd49a26b61ef46b75f79dabe18f6c2174ab9c1f577632dc06937"


def review(folder,job,device=None):
    check(digest(job)==JOB,"numeric task program")
    counts = json.loads((HERE/"gepa_cube.json").read_bytes())["groups"]
    if device is not None:
        receipt = json.loads(device.read_bytes())
        check("T4" in receipt["device"],"device")
        out = receipt["results"]
        check(out==json.loads((HERE/"cube_numpy.json").read_bytes()),"GPU per-matrix digest")
    else:
        out = [scan(d) for d in payload(folder)]
    for result,key in zip(out,sorted(counts),strict=True):
        known = counts[key]
        check(result["count"]==[known[i] for i in ("hits","admitted","mean","all")],"counts")
        check(result["peak"]==[known[i] for i in ("highest_score","max_hits","passing_score")],"peak")
    return out


if __name__=="__main__":
    print(json.dumps(review(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
