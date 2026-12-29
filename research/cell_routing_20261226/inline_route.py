"""Counterbalanced replay on the original observations. No private outputs."""
import json
from itertools import permutations
from pathlib import Path
import sys

import numpy as np

from chapter_replication import save
from chapter_score import vector_id
import prefix_native as native
from prefix_machine import prepare,check_batch,load,Packet,check,digest,ROOT
PLAN = "033744abe73ec2bc48e4718b427b327246b0ffa3"
from fp_vectors import run as arithmetic

BASE = "07468e55ff551691c8d7797f722e358b3261c67a067372a6880d427dd2314b9f"
IMAGES = "452df4e926ac407f2fff01d5372d32c87c55da3f59fb24477ebe9afa890cc8d9"
PRIOR = "8776f3daf1df10d765c6a79a67aed6b0c82a43d2c5fef3365395732e947bdfb0"
ORDERS = ["".join(p) for p in permutations("WCI")]


def probes(build,desc):
    unaligned = load(build/"unaligned0/kernel.so",desc["unaligned"]["image"])
    for i in range(256):
        data = b"X"+bytes((i+j*61)%256 for j in range(8))
        r = Packet(data,9)
        check(unaligned(*r.args)==0 and r.read(9)==r.fill[:1]+data[1:],"aligned end")
    return arithmetic(build/"arithmetic0/kernel.so",desc["arithmetic"]["image"])


def run(build,wide,legacy,streams,prior,out):
    check(digest(build/"inline_images.json")==IMAGES and digest(prior)==PRIOR,"original")
    desc = json.loads((build/"inline_images.json").read_bytes())["programs"]
    old = json.loads(prior.read_bytes())
    funcs,meta = prepare(legacy)
    check(meta==old["images"],"compiler")
    check(digest(ROOT/"prefix_native.py")==old["source"],"replay")
    check(digest(wide/"word_images.json")==BASE,"prior image")
    item = json.loads((wide/"word_images.json").read_bytes())["programs"]
    del funcs["H"]
    funcs["W"] = load(wide/"route0/kernel.so",item["route"]["image"])
    funcs["I"] = load(build/"route0/kernel.so",desc["route"]["image"])
    arith = probes(build,desc)
    checks = check_batch(funcs)
    check(checks==old["probes"],"conditions")
    data = streams/"streams.json"
    check(digest(data)==old["streams"],"streams")
    rows = []
    for j,(x,r) in enumerate(zip(json.loads(data.read_bytes())["rows"],old["rows"],strict=True)):
        path = streams/x["file"]
        check(digest(path)==x["sha"] and r["panel"]==x["key"] and r["seed"]==x["seed"],"packet")
        with np.load(path,allow_pickle=False) as f:
            p,lens = f["p"],f["lens"].astype(np.int64)
        check(vector_id(p)==r["input"] and x["targets"]==len(p)==r["targets"] and
              len(lens)==r["sequences"],"coverage")
        order = "".join(ORDERS[j%6:]+ORDERS[:j%6])
        native.ORDER = order
        actual,ns,n = native.replay(funcs,native.packets(p,lens))
        check(vector_id(actual)==r["output"] and n==r["batches"] and len(ns)==18 and min(ns)>0,
              "strict replay")
        rows.append(dict(index=j,order=order,ns=ns,output=vector_id(actual),targets=len(p),
                         batches=n,sequences=len(lens)))
        print(j,r["panel"],round(sum(ns)/1.e6,3),flush=True)
    save(out,dict(plan=PLAN,base=BASE,images=IMAGES,prior=PRIOR,unaligned=256,arithmetic=arith,checks=checks,
         scripts={k:digest(ROOT/k) for k in ("inline_route.py","prefix_machine.py","prefix_native.py",
                 "fp_vectors.py","word_bootstrap.py")},rows=rows,production=False,settlement=False))


if __name__=="__main__":
    run(*(Path(v).resolve() for v in sys.argv[1:]))
