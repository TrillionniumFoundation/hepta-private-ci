"""Matched whole-trajectory timing. The policy receives only the draft and public features."""
from collections import defaultdict
import argparse
import ctypes as c
import io
from itertools import permutations
import json
import os
from pathlib import Path
import random
import subprocess
import time
import zipfile

from pair_preview import Pair,Head,FLAGS
from lazy_check import load_model
from text_posterior import EVAL,TRAIN,outcomes,layout,moment,decision,COST
from prepare import AFTER,BANK,BANK_JSON,bound,dump,write
from saved import check,fraction

import numpy as np
import torch


class Reuse(Head):
    """Pass cached initial logits directly to the kernels, no repeated base invocation."""
    def inputs(self,root):
        h,y,top = root
        check(h.is_contiguous() and y.is_contiguous() and top.is_contiguous()
              and h.dtype==y.dtype==torch.float32 and top.dtype==torch.int64
              and h.shape==(16,) and y.shape==(64,257) and top.shape==(64,),"cached root")
        args = (self.w.data_ptr(),self.b.data_ptr(),y.data_ptr(),top.data_ptr(),h.data_ptr(),
                None,self.norm.ctypes.data,self.bias.ctypes.data)
        delta = h.new_tensor([(2*j-15)/240 for j in range(16)])
        return [(args,torch.tanh(h+sign*delta),(h,y,top),None,None) for sign in (-1,1)]


@torch.no_grad()
def serve(model,head,fn,embedding,draft,donors,media,mode,sign):
    import neural_media_codecs as codec
    first = model[0].begin(embedding,torch.ones(4),model[1])
    y = model[0].head(first,0,0)
    top = y.argmax(-1)
    cache = [codec.emit(0,top.tolist())]
    for m in range(1,4):
        cache.append(codec.emit(m,model[0].head(first,m,0).tolist()))
    for m,raw in enumerate(cache):
        check(codec.decode(m,raw)[0],"initial codec")
    entered = False
    spent = 0.
    state = first
    if mode!="emit":
        begin = time.perf_counter_ns()
        h = model[0].readout32(first)
        p = Pair(head,fn,(h,y,top))
        texts = p.screen() if mode=="screen" else p.batched()
        d = ((donors-embedding.double().numpy())**2).sum(axis=(1,2))
        other = media[np.argsort(d,kind="stable")[:4]].mean(0)
        def price(t,idx):
            return moment(t,draft,{95:1},other)*np.exp(COST[idx])
        choice = decision(price(cache[0],0),[price(t,j+1) for j,t in enumerate(texts)],None)
        entered = bool(choice[0])
        spent = (time.perf_counter_ns()-begin)*1e-9
        if entered:
            raw = texts[int(sign==1)]
            value = codec.decode(0,raw)
            check(value[0] and raw,"selected output")
            cache[0] = raw
            fb = torch.tensor(codec.feedback(0,value),dtype=torch.float64)
            step = model[0].observe(state,0,fb,model[1],model[2],
                                    kind="serialized_feedback",payload=raw)
            check(step.phase_advanced,"live carry")
            state = step.state
    final = model[0].stop(state)
    check(final.done,"delivery")
    return tuple(cache),final.physical.numpy().tobytes().hex(),int(entered)*(1+int(sign==1)),spent


def ce(a):
    return float(-np.log(np.exp(-a).mean()))


def cross(gross,duration,activity,extra):
    u = gross-activity
    u0 = ce(u[0])
    price = (33/256)/duration[0].mean()
    prices = [0.,.1,1.,10.,float(price)]
    tariffs = [dict(per_second=v,values=[ce(x-v*t) for x,t in zip(gross,duration)]) for v in prices]
    detail = []
    for x,t in zip(u[1:],extra[1:]):
        check(np.all(t>0) and ce(x)>u0,"threshold inputs")
        lo,hi = 0.,1.
        while ce(x-hi*t)>u0:
            hi *= 2
        for _ in range(60):
            mid = (lo+hi)/2
            if ce(x-mid*t)>u0:
                lo = mid
            else:
                hi = mid
        detail.append(dict(break_even_per_second=lo,extra_mean_ms=1e3*float(t.mean()),
                           charged_gain=ce(x)-u0))
    return dict(illustration=price,all_time=tariffs,preview_surcharge=detail)


def run(case,bank,offline,posterior,out,original=None):
    start = time.monotonic()
    os.umask(0o077)
    out.mkdir(mode=0o700)
    model,features,guard = load_model(case,out,original)
    src = Path(__file__).with_name("pair_screen.c")
    so = out/"endpoint.so"
    subprocess.run(["gcc",*FLAGS,str(src),"-lm","-o",str(so)],check=True)
    lib = c.CDLL(str(so.resolve()))
    fn = lib.pair_screen
    fn.argtypes = [c.c_void_p]*11
    fn.restype = None
    w = model[0].base.weights
    with torch.no_grad():
        head = Reuse(lib,w["head0_w"],w["head0_b"])
    data = zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(),BANK)))
    meta = json.loads(bound(data.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    def draft(i):
        p = meta[i]["inputs"][0]
        return bound(data.read(p["name"]),p["sha256"])
    idx = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"control")
    graphs = {i:layout(full.read(f"11_{i:02d}.zip")) for i in range(16)}
    labels = lambda i:json.loads(full.read(f"11_{i:02d}.json"))
    media = np.array([[float(fraction(v)) for v in
                       labels(i)["leaves"][graphs[i]["leaves"][0]["index"]]["modal_quality"][1:]]
                      for i in TRAIN])
    donors = np.stack([features[i].double().numpy() for i in TRAIN])
    choices = json.loads((posterior/"policy.json").read_bytes())["raw_preview1"]
    records = defaultdict(list)
    methods = ("emit","dense","screen")
    rounds = list(permutations(methods))
    random.Random(6144).shuffle(rounds)
    # Prime each method on a training case, outside measurement.
    for k in methods:
        serve(model,head,fn,features[8],draft(8),donors,media,k,1)
    for group in rounds:
        for i in EVAL:
            x = draft(i)
            g = graphs[i]
            for sign in (-1,1):
                for mode in group:
                    tick = time.perf_counter_ns()
                    cache,h,idx,extra = serve(model,head,fn,features[i],x,donors,media,mode,sign)
                    dt = (time.perf_counter_ns()-tick)*1e-9
                    ref = 0 if mode=="emit" else choices[str(i)][2*int(sign==1)]
                    z = g["leaves"][ref]["state"]
                    check(idx==ref and h==z["physical_f64_le_hex"] and
                          cache==tuple(g["base"][k] for k in z["payload_cache"]),"exact response")
                    records[mode,i,sign].append([dt,extra,idx])
    guard()
    write(out/"private.json",dump([[*k,v] for k,v in records.items()]))
    ys = {i:outcomes(graphs[i],labels(i)) for i in EVAL}
    rows = np.array([[records[k,i,s] for i in EVAL for s in (-1,1)] for k in methods])
    check(rows.shape==(3,16,6,3) and np.all(rows[:,:,:,2]==rows[:,:,:1,2]),"balanced requests")
    mean = rows.mean(axis=2)
    selected = mean[:,:,2].astype(int)
    gross = np.array([[ys[i//2][n] for i,n in enumerate(r)] for r in selected])
    costs = np.array(COST)[selected]
    return dict(requests=288,exact=288,rounds=6,methods=methods,
                mean_ms=(mean[:,:,0].mean(axis=1)*1000).tolist(),
                median_ms=(np.median(rows[:,:,:,0],axis=(1,2))*1000).tolist(),
                p95_ms=(np.quantile(rows[:,:,:,0],.95,axis=(1,2))*1000).tolist(),
                gross=gross.mean(1).tolist(),model_fee=costs.mean(1).tolist(),
                pricing=cross(gross,mean[:,:,0],costs,mean[:,:,1]),timing_s=time.monotonic()-start)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","bank","offline","posterior","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    r = run(a.case,a.bank,a.offline,a.posterior,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(r,sort_keys=True,indent=2,allow_nan=False),file=f)
