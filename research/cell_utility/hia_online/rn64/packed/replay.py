"""Repeat the full published E6 panel with one HIA head call per at most 64 rows."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import struct
import tempfile
import time
import numpy as np

from budget159.reproduce import check,prepare,read
from ..head import METHODS,ordered,winner,PACK
from ..replay import compare,verified,require,save
from .kernel import build,tests,run,case,IMAGE,CORE,HERE,checked_case


def unpacked(c,r,left,x,base,out):
    for a in range(3):
        val = ordered(left[a],x)
        for f,raw,z in [("f64_dot53_rne",struct.pack("<106d",*left[a],*x),val),
                        ("f64_add_rne",struct.pack("<dd",base[a],val),base[a]+val)]:
            fixture = c.byte_case(f,"paired",raw)
            word = int.from_bytes(PACK.pack(z),"little")
            out.append(dict(function=f,arguments=fixture["arguments"],expected=r.observation(fixture,word)))


def pack(world,w,delta,make_pairs,reference):
    c,r = reference
    left = delta.tolist()
    table = w.actions(world,delta)
    acts = bytearray()
    rows,split = [],[]
    for start in range(0,len(table),64):
        raw = bytearray(np.asarray(delta,dtype="<f8").tobytes())
        acc = bytearray()
        for j in range(start,min(start+64,len(table))):
            i,_ = world["augmented"]["keys"][j]
            x,base = world["phi"][j].tolist(),world["out"][i,:3].tolist()
            scores = [ordered(left[l],x)+base[l] for l in range(3)]
            raw.extend(struct.pack("<56d",*x,*base))
            acc.extend(struct.pack("<3d",*scores))
            if make_pairs and not rows:
                unpacked(c,r,left,x,base,split)
            shift,d = x[51],float(2*world["posterior"][i]-1)
            acts.append(winner([0.,*scores,-d-shift,d-shift],world["law"]["masks"][i]))
        rows.append(case(bytes(raw),len(acc),0,bytes(acc)))
    require(acts==table,"action drift")
    require(w.evaluate(world,bytes(acts))==w.evaluate(world,table),"pmf drift")
    return rows,split,len(acts)


def cases_from_plan(ref):
    rows = tests(ref)
    # Exercise both ends of the largest extent. No writes on a late nonfinite parent or overflow.
    last = 1272+448*64
    raw = bytearray(last)
    struct.pack_into("<d",raw,848,1.)
    extra = [checked_case(bytes(raw),64*24,ref)]
    struct.pack_into("<d",raw,last-8,float("nan"))
    extra.append(checked_case(bytes(raw),64*24,ref))
    for pos in (last-8,last-448):
        struct.pack_into("<d",raw,pos,float.fromhex("0x1.fffffffffffffp1023"))
    extra.append(checked_case(bytes(raw),64*24,ref))
    return rows,extra


def replay(root,src,ls,checkpoint,tmp):
    before = time.monotonic()
    previous,c,r = verified(root,src)
    kernel = build(src,tmp)
    test,extra = cases_from_plan(r)
    clock = dict(build=time.monotonic()-before,small_core=run(kernel,test,True),
                 small_native=run(kernel,test+extra))
    before = time.monotonic()
    _,impl = prepare(ls,checkpoint,tmp)
    check(ls,tmp,impl)
    _,model = impl.checked(tmp)
    context = impl.context.load_model_context(model)
    w = impl.w
    deltas = {m:np.fromfile(tmp/(m+".f64le"),dtype="<f8").reshape(3,53) for m in METHODS}
    clock["fit"] = time.monotonic()-before
    before = time.monotonic()
    costs,counts = Counter(),Counter()
    pairs,buffer = [],[]
    seen = sha256()
    def flush():
        if buffer:
            costs.update(run(kernel,buffer))
            counts["workers"] += 1
            buffer.clear()
    for j,pub in enumerate(read(ls/"results","TEST_PUBLICS.json")):
        world = w.prepare(*context,pub,model,F(1),Counter(),teacher=False)
        for method,delta in deltas.items():
            want = len(pairs)<12 and len(world["phi"])>=64
            rows,split,n = pack(world,w,delta,want,(c,r))
            counts["states"] += n
            counts["calls"] += len(rows)
            counts["input_output_bytes"] += len(rows)*1272+n*472
            counts["pmfs"] += 1
            for item in rows:
                for buf in item["expected"]["buffers"]:
                    seen.update(bytes.fromhex(buf["sha256"]))
                buffer.append(item)
                if len(buffer)==16:
                    flush()
            if want:
                require(len(split)==384,"matched rows")
                pairs.append((rows[:1],split))
        if j%8==7:
            print("full",j+1,flush=True)
    flush()
    clock["full"] = dict(elapsed=time.monotonic()-before,**costs)
    counts["separate_bytes"] = counts["states"]*2640
    require(counts["states"]==62950 and counts["pmfs"]==128 and len(pairs)==12,"coverage")
    paired = []
    for i,(single,many) in enumerate(pairs):
        order = ("packed","separate") if i%2==0 else ("separate","packed")
        paired.append({k:run(kernel,single) if k=="packed" else compare(previous,many) for k in order})
    clock["paired"] = paired
    clock["wins"] = sum(p["packed"]["process_wall_ns"]<p["separate"]["process_wall_ns"] for p in paired)
    last = read(HERE.parent,"head_timing.json")["runner"]
    clock["faster_than_separate_panel"] = costs["process_wall_ns"]<last["process_wall_ns"]
    data = dict(artifact=IMAGE,core=CORE,case_identity=seen.hexdigest(),counts=dict(counts),
                small_cases=len(test),extra_native=len(extra),paired_blocks=12,adoptions=0,
                status=dict(Counter(str(row["expected"]["values"][0]) for row in test+extra)),
                bytes_per_full_state=(1272+64*472)/64)
    return data,clock


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    for k in ("tool","src","ls","checkpoint","out"):
        parser.add_argument(k,type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.out) as directory:
        store = Path(directory)
        save(args.out,*replay(args.tool.resolve(),args.src.resolve(),args.ls.resolve(),args.checkpoint,store))
