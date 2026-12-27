"""Paired exact-output check and matched timings on the archived frozen model."""
import argparse
import ctypes as c
import io
import json
from itertools import permutations
import os
from pathlib import Path
import random
import subprocess
import time
import zipfile
from preview import Head,FLAGS,ROWS,load_model,tariff,validate
from prepare import sha,AFTER,bound
from saved import check
import numpy as np
import torch


class Pair:
    def __init__(self,head,func,h):
        self.head = head
        self.func = func
        self.ts = head.inputs(h)
        self.pair = torch.stack([t[1] for t in self.ts])
        validate(self.pair,(2,16))
        self.out = (c.c_char*64*2)()
        self.stats = (c.c_uint32*4)()
        self.lengths = (c.c_int32*2)()
        args = self.ts[0][0]
        self.args = (*args[:5],self.pair.data_ptr(),*args[6:],self.out,self.stats,self.lengths)

    def screen(self):
        self.func(*self.args)
        u,v = self.lengths
        left = self.out[0].raw[:u] if u>=0 else self.head.draw(self.ts[0],"dense")[0]
        right = self.out[1].raw[:v] if v>=0 else self.head.draw(self.ts[1],"dense")[0]
        return left,right

    def scalar(self):
        a,b = self.ts
        return self.head.draw(a,"screen")[0],self.head.draw(b,"screen")[0]

    def original(self):
        a,b = self.ts
        return self.head.draw(a,"dense")[0],self.head.draw(b,"dense")[0]

    def batched(self):
        raw = torch.nn.functional.linear(self.pair,self.head.w,self.head.b)
        x,y = raw.reshape(2,64,257).argmax(-1).tolist()
        return bytes(x[:x.index(256)] if 256 in x else x),bytes(y[:y.index(256)] if 256 in y else y)


def benchmark(pairs):
    times = {s:[] for s in ("screen","batched","scalar","original")}
    order = list(permutations(times))
    random.Random(20261224).shuffle(order)
    handlers = {k:[getattr(p,k) for p in pairs] for k in times}
    def sample(k):
        n = 0
        tick = time.perf_counter_ns()
        for _ in range(16):
            for call in handlers[k]:
                x,y = call()
                n+=len(x)+len(y)
        dt = (time.perf_counter_ns()-tick)/16/len(pairs)
        check(n==16*len(pairs)*18,"workload")
        return dt
    for k in times:
        sample(k)
    for row in order:
        for k in row:
            times[k].append(sample(k))
    return dict(raw_pair_ns=times,median_ns={k:float(np.median(v)) for k,v in times.items()},
                ratios={k:float(np.median(np.array(times["screen"])/v)) for k,v in times.items()})


@torch.no_grad()
def study(case,train,evaluation,offline,posterior,out,original=None):
    start = time.monotonic()
    os.umask(0o077)
    out.mkdir(mode=0o700)
    model,features,guard = load_model(case,out,original)
    src = Path(__file__).with_name("pair_screen.c")
    so = out/"pair.so"
    subprocess.run(["gcc",*FLAGS,str(src),"-lm","-o",str(so)],check=True)
    lib = c.CDLL(str(so.resolve()))
    func = lib.pair_screen
    func.argtypes = [c.c_void_p]*11
    func.restype = None
    params = model[0].base.weights
    head = Head(lib,params["head0_w"],params["head0_b"])
    index = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),index["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"identity")
    registry = {p:json.loads((p/"generated.json").read_bytes()) for p in (train,evaluation)}
    items,work = [],[]
    mismatched_batch = 0
    for m in range(1,16):
        for i in range(16):
            path = train if i>=8 else evaluation
            name = f"{m:02d}_{i:02d}"
            raw = (full.read(f"11_{i:02d}.zip") if m==15 else
                   bound((path/(name+".zip")).read_bytes(),registry[path][name]))
            with zipfile.ZipFile(io.BytesIO(raw)) as f:
                g = json.loads(f.read("GENERATION.json"))
                h = torch.from_numpy(np.frombuffer(bytes.fromhex(
                    g["policy_nodes"][0]["state"]["readout_f32_le_hex"]),"<f4").copy())
                p = Pair(head,func,h)
                ref = tuple(bound(f.read(a["original_file"]),a["sha256"]) for a in g["payloads"]
                            if a["source_node"]==0 and a["mode_index"]==0 and a["private_innovation"]!=0)
                check(len(ref)==2 and p.original()==p.scalar()==p.screen()==ref,"exact bytes")
                mismatched_batch += sum(a!=b for a,b in zip(p.batched(),ref))
                for sign in (0,1):
                    fb = int(p.lengths[sign]<0)
                    work.append((p.stats[sign*2]+fb*ROWS,p.stats[sign*2+1],fb))
                if m==15:
                    items.append(p)
    guard()
    timing = benchmark(items)
    from text_posterior import outcomes,layout
    from analyze import COST
    rules = json.loads((posterior/"policy.json").read_bytes())["raw_preview1"]
    values,depth = [],[]
    for i in range(8):
        g = layout(full.read(f"11_{i:02d}.zip"))
        y = outcomes(g,json.loads(full.read(f"11_{i:02d}.json")))
        values.append([y[j]-COST[j] for j in range(3)])
        depth.append(int(rules[str(i)][0]>0))
    rates = {k:np.full(8,timing["ratios"][k]) for k in ("original","batched")
             if k!="batched" or not mismatched_batch}
    return dict(source=sha(src.read_bytes()),dependency=sha(src.with_name("screen.c").read_bytes()),
                cases=480,screen_errors=0,batch_errors=mismatched_batch,
                rows_skips_fallbacks=np.sum(work,axis=0).tolist(),
                timing=timing,pricing=tariff(values,depth,rates),seconds=time.monotonic()-start)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","train","evaluation","offline","posterior","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    r = study(a.case,a.train,a.evaluation,a.offline,a.posterior,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(r,sort_keys=True,indent=2,allow_nan=False),file=f)
