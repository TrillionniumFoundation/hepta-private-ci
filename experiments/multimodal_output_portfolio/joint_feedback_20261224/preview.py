"""Verify and time prefix-only and bounded contender evaluation of a frozen neural head."""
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

from lazy_check import load_model
from prepare import AFTER,bound,sha
from saved import check
import numpy as np
import torch

ROWS = 64*257
FLAGS = ["-std=c11","-Wall","-Wextra","-Werror","-O3","-fPIC","-shared",
         "-fno-fast-math","-ffp-contract=off"]


def validate(tensor,shape):
    check(tensor.device.type=="cpu" and tensor.dtype==torch.float32 and tensor.is_contiguous()
          and tuple(tensor.shape)==shape and bool(torch.isfinite(tensor).all())
          and float(tensor.abs().max())<=4096,"finite contiguous CPU words")


def dense(x,w,b):
    vals = torch.nn.functional.linear(x,w,b).reshape(64,257).argmax(-1).tolist()
    return bytes(vals[:vals.index(256)] if 256 in vals else vals)


class Head:
    def __init__(self,lib,w,b):
        validate(w,(ROWS,16))
        validate(b,(ROWS,))
        self.w,self.b = w.detach().clone(),b.detach().clone()
        self.norm = np.linalg.norm(self.w.double().numpy(),axis=1).reshape(64,257).max(1)*(1+1e-12)
        self.bias = np.abs(self.b.double().numpy()).reshape(64,257).max(1)
        self.call = lib.screen
        self.call.restype = c.c_int
        self.call.argtypes = [c.c_void_p]*8+[c.c_int,c.c_void_p,c.c_void_p]

    def inputs(self,h):
        validate(h,(16,))
        y = torch.nn.functional.linear(h,self.w,self.b).reshape(64,257)
        top = y.argmax(-1)
        check(top.dtype==torch.int64 and top.is_contiguous() and top.numel()==64 and
              y.is_contiguous() and bool(torch.isfinite(y).all()),"old labels")
        ans = []
        delta = h.new_tensor([(2*j-15)/240 for j in range(16)])
        for sign in (-1,1):
            x = torch.tanh(h+sign*delta)
            validate(x,(16,))
            args = (self.w.data_ptr(),self.b.data_ptr(),y.data_ptr(),top.data_ptr(),h.data_ptr(),
                    x.data_ptr(),self.norm.ctypes.data,self.bias.ctypes.data)
            ans.append((args,x,(h,y,top),c.create_string_buffer(64),(c.c_uint32*2)()))
        return ans

    def draw(self,t,mode):
        args,x,storage,result,stats = t
        if mode=="dense":
            return dense(x,self.w,self.b),ROWS,0,False
        n = self.call(*args,int(mode=="screen"),result,stats)
        if n<0:
            return dense(x,self.w,self.b),ROWS+stats[0],stats[1],True
        return result.raw[:n],stats[0],stats[1],False


def benchmark(head,items):
    rng = random.Random(41)
    groups = list(permutations(("dense","prefix","screen")))*2
    rng.shuffle(groups)
    results = {k:[] for k in groups[0]}
    def measure(k):
        count = 0
        start = time.perf_counter_ns()
        for _ in range(12):
            for t in items:
                count += len(head.draw(t,k)[0])
        dt = (time.perf_counter_ns()-start)/len(items)/12
        check(count==12*len(items)*9,"same emitted lengths")
        return dt
    for mode in results:
        measure(mode)
    for group in groups:
        for mode in group:
            results[mode].append(measure(mode))
    return dict(raw_ns=results,medians={k:float(np.median(v)) for k,v in results.items()},
                ratios={k:float(np.median(np.array(v)/results["dense"])) for k,v in results.items()})


def tariff(net,depth,rates):
    gross = np.array(net)
    baseline = -np.log(np.exp(-gross[:,0]).mean())
    # First column denotes no edit, last two denote the two refresh signs.
    selected = np.where(np.asarray(depth)[:,None]>0,gross[:,1:],gross[:,:1])
    result = {}
    for k,r in rates.items():
        fee = np.asarray(r)*4/256
        if fee.ndim==1:
            fee = np.repeat(fee[:,None],2,axis=1)
        both = fee.sum(1,keepdims=True)
        unused = np.where(np.asarray(depth)[:,None]>0,fee[:,::-1],both)
        def marginal(surcharge):
            return float(-np.log(np.exp(-selected+surcharge).mean())-baseline)
        result[k] = dict(mean_price=float(np.mean(fee)),gain_unused=marginal(unused),
                         gain_both=marginal(both))
    return result


@torch.no_grad()
def study(case,train,evaluation,offline,posterior,out,original=None):
    os.umask(0o077)
    start = time.monotonic()
    out.mkdir(mode=0o700)
    model,features,guard = load_model(case,out,original)
    src = Path(__file__).with_name("screen.c")
    so = out/"screen.so"
    subprocess.run(["gcc",*FLAGS,str(src),"-lm","-o",str(so)],check=True)
    lib = c.CDLL(str(so.resolve()))
    params = model[0].base.weights
    head = Head(lib,params["head0_w"],params["head0_b"])
    invalid = 0
    for x in (torch.full((16,),torch.nan), torch.zeros(15), torch.zeros(16,dtype=torch.float64),
              torch.zeros(32)[::2],torch.full((16,),1e8)):
        try:
            head.inputs(x)
        except ValueError:
            invalid += 1
    check(invalid==5,"wrapper")
    idx = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"checkpoint")
    reg = {p:json.loads((p/"generated.json").read_bytes()) for p in (train,evaluation)}
    items,work,pairs = [],{},{}
    for m in range(1,16):
        for i in range(16):
            if m==15:
                raw = full.read(f"11_{i:02d}.zip")
            else:
                path = train if i>=8 else evaluation
                name = f"{m:02d}_{i:02d}"
                raw = bound((path/(name+".zip")).read_bytes(),reg[path][name])
            with zipfile.ZipFile(io.BytesIO(raw)) as f:
                g = json.loads(f.read("GENERATION.json"))
                h = torch.from_numpy(np.frombuffer(bytes.fromhex(
                    g["policy_nodes"][0]["state"]["readout_f32_le_hex"]),"<f4").copy())
                ts = head.inputs(h)
                if m==15:
                    items.extend(ts)
                    pairs[i] = []
                for sign,t in zip((-1,1),ts):
                    p, = [p for p in g["payloads"] if p["source_node"]==0 and
                          p["mode_index"]==0 and p["private_innovation"]==sign]
                    target = bound(f.read(p["original_file"]),p["sha256"])
                    for mode in ("dense","prefix","screen"):
                        ret,rows,skip,fallback = head.draw(t,mode)
                        check(ret==target,"byte conformance")
                        work.setdefault(mode,[]).append((rows,skip,int(fallback)))
                        if m==15 and mode=="screen":
                            pairs[i].append(rows)
    guard()
    timing = benchmark(head,items)
    # After byte conformance and timing, evaluate the previously sealed rule.
    from text_posterior import outcomes,layout
    from analyze import COST
    choice = json.loads((posterior/"policy.json").read_bytes())["raw_preview1"]
    values,depth,counts = [],[],[]
    for i in range(8):
        g = layout(full.read(f"11_{i:02d}.zip"))
        y = outcomes(g,json.loads(full.read(f"11_{i:02d}.json")))
        values.append([y[j]-COST[j] for j in range(3)])
        check(choice[str(i)] in ([0]*4,[1,1,2,2]),"one step rule")
        depth.append(int(choice[str(i)][0]>0))
        counts.append(np.asarray(pairs[i])/ROWS)
    summary = {k:dict(total_rows=int(np.sum(a,axis=0)[0]),skipped=int(np.sum(a,axis=0)[1]),
                          fallback=int(np.sum(a,axis=0)[2]),fraction=float(np.mean(a,axis=0)[0]/ROWS))
               for k,a in work.items()}
    # For a chosen refresh, one of the two previews is unused with equal sign probabilities.
    cost = tariff(values,depth,dict(no_surcharge=np.zeros(8),screen_rows=counts,
                  prefix_rows=np.full(8,10/64),**{k+"_time":np.full(8,v) for k,v in timing["ratios"].items()}))
    return dict(source=sha(src.read_bytes()),checkpoint=AFTER,flags=FLAGS,
                compiler=subprocess.check_output(["gcc","-dumpfullversion"],text=True).strip(),
                graphs=240,inputs=480,methods=3,errors=0,invalid=invalid,work=summary,
                elapsed_s=time.monotonic()-start,full_input_timing=timing,cost_models=cost)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","train","evaluation","offline","posterior","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    r = study(a.case,a.train,a.evaluation,a.offline,a.posterior,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(r,sort_keys=True,indent=2,allow_nan=False),file=f)
