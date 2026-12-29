"""Verify recorded numeric probes and all order-balanced sequence replays."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

from fp_bootstrap import OPS,COMPILER,REV,AUTHOR
from fp_compile import ENTRY,SUM,PIN
from fp_trial import STRICT,IMAGES,PROBES,core,PLAN,QUAL,UNROLL,UNROLL_PROBES,ORDERS
from fp_vectors import PAIR,QUAD,probes,TINY,NORMAL,signed
from sequence_trial import need,digest,pin,package

HERE = Path(__file__).resolve().parent
NATIVE = "56fd8c011dd5942efe86724ac35c0bec7978935f2799f7e5b4fb538b79fa3f8b"


def fixed(f):
    return digest((HERE/f).read_bytes())


def images():
    doc = json.loads(pin(HERE/"fp_images.json",IMAGES))
    b = doc["compiler"]
    need(b["source_authoring"]=="Python" and b["machine_emitter"]=="native HIA" and
         b["experimental"] and not b["stock"],"scope")
    need(b["tool"]==REV and b["author"]==AUTHOR and b["extension"]==fixed("fp_bootstrap.py")
         and b["seed"]==COMPILER and b["ops"]==list(OPS),"compiler")
    need(b["images"]==[NATIVE]*3 and b["counts"]==dict(before=8136,after=8180,limit=8192),
         "self reproduction")
    need(doc["builder"]==fixed("fp_compile.py") and
         doc["inputs"]==[ENTRY,SUM,PIN] and fixed("sequence.hepta")==ENTRY and
         fixed("signed_sum.hepta")==SUM and doc["invalid"]==[2]*5,"input")
    a,s = (doc["programs"][k] for k in ["arithmetic","sequence"])
    need(a["instructions"]==dict(addsd=1,subsd=1,mulsd=1,divsd=1) and
         s["instructions"]==dict(addsd=27,mulsd=17,divsd=7),"operations")
    v = json.loads(pin(HERE/"fp_probes.json",PROBES))
    req,out = sha256(),sha256()
    pairs = minus = sub = 0
    for x,y,r in probes():
        req.update(PAIR.pack(x,y))
        out.update(QUAD.pack(*r))
        pairs += 1
        minus += sum(q==0 and signed(q) for q in r)
        sub += sum(TINY<=abs(q)<NORMAL for q in r)
    need(v["input"]==req.hexdigest() and v["output"]==out.hexdigest() and
         v["source"]==fixed("fp_vectors.py") and v["image"]==a["image"],"probes")
    need(v["counts"]==dict(pairs=pairs,results=pairs*4,negative_zero=minus,subnormal=sub) and
         pairs==5484 and v["finite_inputs_and_results_only"] and v["round_to_nearest"],"coverage")
    alt = json.loads(pin(HERE/"unroll_images.json",UNROLL))
    alt_proof = json.loads(pin(HERE/"unroll_probes.json",UNROLL_PROBES))
    need(alt["base"]==IMAGES and alt["compiler"]==b and not alt["active"] and
         alt["builder"]==fixed("fp_unroll.py"),"unroll provenance")
    for k,base in doc["programs"].items():
        rep = alt["programs"][k]
        need(rep["instructions"]==base["instructions"] and rep["image"]!=base["image"]
             and rep["linker"]==base["linker"],"code shape")
    need(alt_proof==dict(v,image=alt["programs"]["arithmetic"]["image"]),"unroll outputs")
    return s["image"]


def timings(rows):
    result = []
    for n in (16,64,256):
        for mode in (2,1):
            subset = [r for r in rows if r["config"][::2]==[n,mode]]
            by = {k:[] for k in "ABC"}
            speed = {k:[] for k in ("BC","CB","AC","CA","AB","BA")}
            for r in subset:
                order = r["order"]
                v = list(map(sum,r["ns"]))
                for k in "ABC":
                    val = [z for z,t in zip(v,order,strict=True) if t==k]
                    need(len(val)==2,"paired")
                    by[k].append(sum(val)/2)
                for i in (0,3):
                    seq = order[i:i+3]
                    u = dict(zip(seq,v[i:i+3],strict=True))
                    for a,b in ("BC","AC","AB"):
                        pair = a+b if seq.index(a)<seq.index(b) else b+a
                        speed[pair].append(u[b]/u[a])
            need(all(len(x)==3 for x in (*by.values(),*speed.values())),"counts")
            result.append(dict(n=n,mode=mode,median_ns={k:median(v) for k,v in by.items()},
                      alphabetically_later_over_earlier_by_execution_order={k:median(v) for k,v in speed.items()},
                      ratio={k:sum(by[k[1]])/sum(by[k[0]]) for k in ("AB","AC","BC")}))
    return result


def validate(record,identity):
    control = json.loads(pin(HERE/"sequence_strict.json",STRICT))
    qual = json.loads(pin(HERE/"sequence_qualify.json",QUAL))
    need(record["plan"]==PLAN and record["design"]==fixed("fp_trial.py") and
         record["unroll"]==UNROLL and record["unroll_probes"]==UNROLL_PROBES and
         record["images"]==IMAGES and record["probes"]==PROBES and record["strict"]==STRICT and
         record["hardware"]==control["image"] and record["hia"]==identity,"trial")
    need(record["active"] is False and record["settlement"] is False and
         record["stock"] is False,"production")
    need(record["initial"]==[digest(package(x["dev"])) for x in control["initial"]],"initial")
    need(record["short"]["rejected"]==28,"negative")
    for a,b in zip(record["short"]["modes"],qual["strict"]["modes"],strict=True):
        need(all(a[k]==b[k] for k in ("state","events","length","mode","exact_scalar_state")) and
             a["errors"].keys()==b["errors"].keys() and
             all(r.keys()==b["errors"][k].keys() and all(type(z) in (float,int) and
                 0<=z<=1e-10 for z in r.values()) for k,r in a["errors"].items()),"short")
    count = {"A":0,"B":0,"C":0}
    for j,(r,base) in enumerate(zip(record["rows"],control["runs"],strict=True)):
        need(r["index"]==j and r["order"]==ORDERS[j%6] and
             r["config"]==[base[k] for k in ("n","seed","mode")],"schedule")
        need(r["observed"]==digest(package(core(base))),"trajectory")
        for tag,z in zip(r["order"],r["ns"],strict=True):
            need(len(z)==3 and all(type(m) is int and m>0 for m in z),"time")
            count[tag] += sum(z)
    return dict(profile="fp64",images=IMAGES,reference=STRICT,
                configs=len(record["rows"]),per_pass_ns={k:v/2 for k,v in count.items()},
                ratio={k:count[k[1]]/count[k[0]] for k in ("AB","AC","BC")},
                unroll=UNROLL,timings=timings(record["rows"]),
                active=False,settlement=False)


if __name__=="__main__":
    h = images()
    if len(sys.argv)==1:
        print(h)
    else:
        rec = json.loads(Path(sys.argv[1]).read_bytes())
        print(json.dumps(validate(rec,h),sort_keys=True,separators=(",",":")))
