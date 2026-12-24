"""Exercise single-path execution against archived full graphs, then score all caps."""
import argparse
from collections import Counter
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from statistics import fmean, median
import sys
import time
import zipfile

os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import numpy as np
import torch
from analyze import EVAL, TRAIN, pooled
from calibrate import stage_source
from delivery import graph, mass, record
from lazy import serve, legal
from prepare import AFTER, BANK_JSON, bound, dump, write
from saved import charge, check, counts, position, PRICE
from worker import SOURCE


def load_model(case, out, original):
    sys.dont_write_bytecode = True
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    src = out/"source"
    cfg = stage_source(case, src, original)
    import input_model
    import carry_reference
    import source_loader
    import joint_recording
    import backtrack_inputs as reader
    from neural_media_model import SHAPES
    from stateful_phase_media import BODY_SHAPES

    engine = carry_reference.CarryReference(source_loader.load_reference(src/"core/reference"))
    expected = tuple(("base."+n,tuple(s),torch.float32) for n,s in SHAPES)
    expected += tuple(("phase."+n,tuple(s),torch.float64) for n,s in BODY_SHAPES.items())
    expected += (("projection.weight",(44,),torch.float64),("projection.bias",(),torch.float64))
    z = zipfile.ZipFile(io.BytesIO(bound((case/"inputs/panel.zip").read_bytes(),cfg["inputs"]["panel.zip"])))
    packets = json.loads(bound(z.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    raw = bound((case/"inputs/after.words").read_bytes(),AFTER)
    params = reader.arrays(raw,json.loads(z.read("after.layout.json")),expected)
    model = input_model.after_model(tuple(params),engine)
    def guard():
        restored = joint_recording.full_parameters(*model)
        check(b"".join(reader.words(v) for _,v in restored)==raw,"parameter identity")
        engine._guard()
    guard()
    def embed(packet):
        item = packet["embedding"]
        data = bound(z.read(item["name"]),item["sha256"])
        return torch.from_numpy(np.frombuffer(data,"<f4").copy().reshape(4,768))
    return model, [embed(p) for p in packets], guard


def available(old, cap):
    # Off-path children may have no remaining budget at this cap. Never visit those.
    law = [legal(old[0],32,0,cap)]
    for i in range(1,9):
        cost = 40 + PRICE[(i-1)//2]
        law.append(legal(old[i],cost,1,cap) if cost+1<=cap else (0,0,0,0,16))
    weights = mass(law)
    check(all(not k or charge(i)*256<=cap for i,k in enumerate(weights)), "law over cap")
    return weights


def witness(old, expected):
    # Independent rank intervals. Consume no unused sign after STOP.
    hist = Counter()
    example = {}
    for tape in range(1024):
        i = 0
        for shift in (0,5):
            a = next(j for j in range(5) if ((tape>>shift)&15)<sum(old[i][:j+1]))
            if a==4:
                break
            i = 8*i+2*a+1+((tape>>(shift+4))&1)
        example.setdefault(i,tape)
        hist[i] += 1
    check([hist[j] for j in range(73)]==expected and len(example)==73,"terminal populations")
    return example


def compare(y, gen, saved, leaves, prior, cap):
    idx = position(y.path)
    row = leaves[idx]
    check(row["private_path"]==list(y.path) and y.physical.hex()==row["state"]["physical_f64_le_hex"],
          "terminal carry")
    check(y.spent == charge(idx)*256 <= cap and y.heads==4+row["depth"],"actual charge or heads")
    indices = [0] if idx==0 else [0,position(y.path[:2])]
    for n,(p,k) in zip(indices,y.policy,strict=True):
        ref = gen["policy_nodes"][n]
        check(ref["policy_f32_le_hex"]==p.hex() and tuple(ref["integer_counts"])==k,"actor")
    target = tuple(saved[j] for j in row["state"]["payload_cache"])
    check(y.cache == target,"unmodified proposal bytes")
    j = prior[idx]
    check(j is not None, "no legal text")
    text = saved[leaves[j]["state"]["payload_cache"][0]]
    check(y.delivery == (text,*target[1:]) and text, "retained bytes")
    return idx


def stats(tm):
    return dict(n=len(tm),median_ms=median(tm),mean_ms=fmean(tm),
                p95_ms=float(np.quantile(tm,.95)),max_ms=max(tm))


def run(case, train, evaluation, offline, out, original=None):
    os.umask(0o077)
    out.mkdir(mode=0o700)
    begin = time.monotonic()
    model,features,guard = load_model(case,out,original)
    import stateful_actual
    index = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),index["archive"]["sha256"])))
    registry = {d:json.loads((d/"generated.json").read_bytes()) for d in (train,evaluation)}
    def get(m,i,ext):
        if m==15:
            return full.read(f"11_{i:02d}."+ext)
        d = train if i in TRAIN else evaluation
        base = f"{m:02d}_{i:02d}"
        b = (d/(base+"."+ext)).read_bytes()
        return bound(b,registry[d][base]) if ext=="zip" else b
    checks = Counter()
    timers = {"preset":[], "full_graph":[], "minimum":[]}
    evidence, frozen = [],{}
    for m in range(1,16):
        mask = torch.tensor([(m>>j)&1 for j in range(4)],dtype=torch.float32)
        for i,x in enumerate(features):
            obs = x*mask[:,None]
            raw = get(m,i,"zip")
            g = graph(raw)
            with zipfile.ZipFile(io.BytesIO(raw)) as f:
                t = json.loads(f.read("GENERATION.json"))
                saved = [bound(f.read(p["original_file"]),p["sha256"]) for p in t["payloads"]]
            check(t["input"]["embedding_f32_le_hex"] == obs.numpy().tobytes().hex() and
                  t["input"]["mask_f32_le_hex"] == mask.numpy().tobytes().hex(),"same inputs")
            leaves = {position(v["private_path"]):v for v in t["leaves"]}
            old = [tuple(counts(n)) for n in t["policy_nodes"]]
            examples = witness(old,g["original"])
            checks["rank_walks"] += 1024
            preset = (173*m+237*i+109)%1024
            requests = [("preset",preset,72,None)]
            if m==15:
                requests += [("witness",tape,72,j) for j,tape in sorted(examples.items())]
                requests += [("cap",tape,c,None) for tape in (0,330) for c in (44,45,49,52,57,64,71)]
            requests += [("empty",examples[j],72,j) for j,v in enumerate(g["valid"]) if not v]
            requests += [("minimum",preset,33,0)]
            for kind,tape,cap,j in requests:
                start = time.perf_counter()
                y = serve(*model,obs,mask,tape,cap)
                ms = (time.perf_counter()-start)*1000
                if kind in timers:
                    timers[kind].append(ms)
                actual = compare(y,t,saved,leaves,g["prior"],cap)
                check(j is None or j==actual,"witness")
                checks[kind] += 1
                checks["heads"] += y.heads
                checks["actors"] += len(y.policy)
                checks["requests"] += 1
                if kind=="preset":
                    checks["preset_heads"] += y.heads
                evidence.append([m,i,kind,tape,cap,actual,y.spent,
                                 [sha256(x).hexdigest() for x in y.delivery]])
            if m==15:
                start = time.perf_counter()
                tree = stateful_actual.generate_actual_two_step(model[0],obs,mask,model[1],model[2],
                                                               source_profile_sha256=SOURCE)
                timers["full_graph"].append((time.perf_counter()-start)*1000)
                check([p.raw for p in tree.payloads]==saved,"enumeration peer")
            frozen[m,i] = g,old
    guard()
    write(out/"private.json",dump(evidence))
    # Only now read the scores for a distinct price-cap sensitivity calculation.
    scores = {k:json.loads(get(*k,"json")) for k in frozen}
    table = {}
    for label,cases in [("train",TRAIN),("evaluation",EVAL)]:
        table[label] = {}
        for cap in range(33,73):
            rows = []
            for key,(g,old) in frozen.items():
                if key[1] not in cases:
                    continue
                weights = available(old,cap)
                r = record(dict(g,original=weights),scores[key],"retain")
                rows.append(r)
            table[label][cap] = dict(pooled=pooled(rows),quality=fmean(r["quality"] for r in rows),
                                     fee=fmean(r["fee"] for r in rows),
                                     failed=sum(r["failed"] for r in rows))
    best = max(table["train"],key=lambda c:table["train"][c]["pooled"])
    return dict(checkpoint=AFTER,graphs=len(frozen),check_counts=dict(checks),errors=0,
                cpu_timing={key:stats(v) for key,v in timers.items()},
                selected_train_cap=best,caps=table,elapsed_seconds=time.monotonic()-begin)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","train","evaluation","offline","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    result = run(a.case,a.train,a.evaluation,a.offline,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
