"""Reconcile native compiler records, reference streams and each timing slot."""
from itertools import permutations
import json

from fp_bootstrap import OPS,REV,COMPILER,AUTHOR
from fp_compile import ENTRY,SUM
from word_bootstrap import PLAN,HERE,digest,check,WORDS
from word_build import BOOT,PRIOR,MANIFEST
from word_route import IMAGES,PRIOR as OLD

DATA = "e6071ab43e98818cb5eae0c04c6dfe9a452068bcd67f2c7bb63522119e643c7d"
NATIVE = "ce02a6cea9b75a49e514d4c873e870dec738a42deca545613f85c71f4d976a8a"
PROBES = "5f9ccdfecf5266de241bc3c455a0549117eaae86458605231e130232fcc96d87"


def read(name,expected):
    check(digest(HERE/name)==expected,name)
    return json.loads((HERE/name).read_bytes())


def audit():
    boot = read("word_receipt.json",BOOT)
    images = read("word_images.json",IMAGES)
    data = read("word_route.json",DATA)
    for packet in (boot,images,data):
        check(packet["plan"]==PLAN and not packet["production"] and not packet["settlement"],"plan")
        for k,h in packet.get("scripts",{}).items():
            check(digest(HERE/k)==h,"source "+k)
    check(boot["author"]==AUTHOR and boot["seed"]==COMPILER and boot["revision"]==REV and
          boot["images"]==[NATIVE]*3 and boot["ops"]==list(OPS+WORDS) and
          boot["counts"]==dict(after=8144,before=8136,limit=8192,folds=28,byte_calls=114),"compiler")
    check(images["boot"]==BOOT and images["image"]==NATIVE and images["prior"]==PRIOR
          and images["prefix"]==MANIFEST and images["script"]==digest(HERE/"word_build.py")
          and images["rejected"]==[2]*10,"build")
    check(digest(HERE/"sequence.hepta")==ENTRY and digest(HERE/"signed_sum.hepta")==SUM,"sequence")
    prior = read("unroll_images.json",PRIOR)["programs"]
    prior["route"] = read("prefix_image.json",MANIFEST)["image"]
    records = images["programs"]
    for k,v in prior.items():
        check(records[k+"_legacy"]==v and records[k]["instructions"]==v["instructions"]
              and records[k]["image"]!=v["image"] and records[k]["linker"]==v["linker"],"equivalent")
    previous = read("prefix_native.json",OLD)
    original = read("unroll_probes.json",PROBES)
    check(data["arithmetic"]==dict(original,image=records["arithmetic"]["image"]) and
          data["prior"]==OLD and data["unaligned"]==256 and data["images"]==IMAGES and
          data["checks"]==previous["probes"]==dict(invalid=65,steps=16390,valid=4),"probes")
    totals = {a:[0,0,0] for a in "HCW"}
    positions = ["".join(v) for v in permutations("HCW")]
    faster = 0
    for i,(v,q) in enumerate(zip(data["rows"],previous["rows"],strict=True)):
        check(v["index"]==i and all(v[k]==q[k] for k in ("output","targets","batches","sequences"))
              and q["exact"]==v["targets"],"stream")
        check(v["order"]=="".join(positions[i%6:]+positions[:i%6]) and
              len(v["ns"])==18 and min(v["ns"])>0,"timing")
        total = {a:0 for a in totals}
        for j,(k,ns) in enumerate(zip(v["order"],v["ns"],strict=True)):
            totals[k][j%3] += ns
            total[k] += ns
        faster += int(total["W"]<total["H"])
    sizes = {k:sum(v[k] for v in data["rows"]) for k in ("targets","batches","sequences")}
    check(sizes==dict(targets=3061316,batches=208,sequences=76112) and len(data["rows"])==40,"coverage")
    single = {k:sum(v)/6 for k,v in totals.items()}
    return dict(plan=PLAN,data=DATA,compiler=BOOT,images=IMAGES,coverage=sizes,position_ns=totals,
       per_pass_ns=single,legacy_over_wide=single["H"]/single["W"],wide_over_c=single["W"]/single["C"],
       by_position=[h/w for h,w in zip(totals["H"],totals["W"],strict=True)],
       faster_panels=faster,production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
