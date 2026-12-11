"""Interleaved CPU throughput control. See INTERLEAVE_PROTOCOL.md."""
from pathlib import Path
import sys
import json
import argparse
import os
import time
import hashlib

HERE = Path(__file__).resolve().parent
import run as train
sys.path.insert(0,str(HERE.parent))
import hx_sequence.network as hx
import numpy as np
from threadpoolctl import threadpool_limits,threadpool_info

HX = ("Flow","Gate","NoWait")
ORDER = train.MODELS+HX


def verify(root,file,sha):
    assert train.sha(root/file)==sha
    for k,v in json.loads((root/file).read_text())["files"].items():
        assert train.sha(root/k)==v,(k,v)


def initialize(name,seed):
    return hx.init(name,seed) if name in HX else train.initialize(name,seed)


class Stream:
    def __init__(self,name,seed,original):
        self.name = name
        self.id = name+"_"+str(seed)
        self.p = initialize(name,seed)
        self.opt = train.init_adam(self.p)
        self.rng = np.random.default_rng(seed)
        self.wall = 0
        self.cpu = 0
        self.count = 0
        self.costs = []
        self.target = original[self.id]["stops"]["wall"]["updates"]
        self.expected_val = None
        self.clock_stop = None
        self.original = None
        self.epoch = None
        self.stream = hashlib.sha256()

    def advance(self,x,y,timed):
        j = self.count%47
        if j==0:
            self.order = self.rng.permutation(len(x))
        indices = self.order[128*j:128*(j+1)]
        t_cpu = time.process_time_ns()
        t0 = time.perf_counter_ns()
        p,_,_ = train.step(self.name,self.p,self.opt,self.count+1,x[indices],y[indices])
        dt = time.perf_counter_ns()-t0
        dc = time.process_time_ns()-t_cpu
        if timed:
            self.costs.append((dt,dc))
            if self.wall<=train.WALL<self.wall+dt:
                self.saved = self.p
                self.clock_stop = dict(updates=self.count,wall_ns=self.wall,
                                       cpu_ns=self.cpu,next_ns=self.wall+dt,
                                       roster=self.stream.hexdigest())
            self.wall += dt
            self.cpu += dc
            self.stream.update(indices.astype("<i8").tobytes())
        self.p = p
        self.count += 1
        if self.count==47:
            self.epoch = p
        if self.count==self.target:
            self.original = p


def execute(data,out,base_dir,hx_dir,pins):
    verify(HERE,"INTERLEAVE_MANIFEST.json",pins)
    base_manifest = HERE/"SOURCE_MANIFEST.json"
    hx_manifest = HERE.parent/"hx_sequence/SOURCE_MANIFEST.json"
    source,curves={},{}
    previous = {}
    input_sha = {}
    for root,file in ((base_dir,base_manifest),(hx_dir,hx_manifest)):
        verify(file.parent,file.name,train.sha(file))
        result = json.loads((root/"RESULT.json").read_text())
        assert result["manifest"]==train.sha(file)
        for k,v in result["evidence"].items():
            assert train.sha(root/k)==v
        input_sha[root.name] = train.sha(root/"RESULT.json")
        source.update(result["models"])
        curves.update(json.loads((root/"CURVES.json").read_text()))
        with np.load(root/"WEIGHTS.npz",allow_pickle=False) as archive:
            previous.update({k:archive[k] for k in archive.files if "_wall_" in k})
    out.mkdir(parents=True,exist_ok=False)
    available = os.sched_getaffinity(0)
    os.sched_setaffinity(0,{6 if 6 in available else min(available)})
    hx.setup()
    for name in HX:
        train.FORWARD[name] = lambda x,p,m=hx.names.index(name):hx.forward(x,p,m)
    assert all(v["num_threads"]==1 for v in threadpool_info())
    x,y,split = train.inputs(data)
    xf,yf = x[split==0],y[split==0]
    records = dict(source_sha=pins,seed_order=list(train.SEEDS),base_order=list(ORDER),
                   affinity=sorted(os.sched_getaffinity(0)),prior=input_sha,models={})
    params,clocks,raw,rounds = {},{},{},{}
    for index,seed in enumerate(train.SEEDS):
        objects = {}
        for name in ORDER:
            warm = initialize(name,seed)
            opt = train.init_adam(warm)
            for i in range(4):
                warm,_,_ = train.step(name,warm,opt,i+1,xf[:128],yf[:128])
            objects[name] = Stream(name,seed,source)
        rounds[str(seed)] = []
        r = 0
        while any(obj.clock_stop is None for obj in objects.values()):
            offset = (index+r)%len(ORDER)
            batch = []
            for name in ORDER[offset:]+ORDER[:offset]:
                obj = objects[name]
                before = obj.count
                if obj.clock_stop is None:
                    for _ in range(8):
                        obj.advance(xf,yf,True)
                        if obj.clock_stop is not None:
                            break
                    batch.append([name,before,obj.count])
            rounds[str(seed)].append(batch)
            r += 1
        for obj in objects.values():
            while obj.count<max(47,obj.target):
                obj.advance(xf,yf,False)
            prev = obj.original
            assert prev is not None
            delta = max(float(abs(a-previous[obj.id+"_wall_"+key]).max())
                        for key,a in prev.items())
            same = all(a.tobytes()==previous[obj.id+"_wall_"+key].tobytes()
                       for key,a in prev.items())
            record = obj.clock_stop
            record.update(original_steps=obj.target,params_bitwise_same=same,
                          max_abs_prior_weight=delta,params=sum(v.size for v in prev.values()))
            z,_ = train.predict(obj.name,obj.epoch,x[split==1])
            metric = train.metrics(z,y[split==1])
            expected = curves[obj.id][0]["val"]
            record["first_epoch_val_correct"] = metric["correct"]
            record["first_epoch_loss_error"] = abs(metric["cross_entropy"]-expected["cross_entropy"])
            record["first_epoch_match"] = (metric["correct"]==expected["correct"]
                                            and record["first_epoch_loss_error"]<1e-12)
            records["models"][obj.id] = record
            clocks[obj.id] = np.asarray(obj.costs,np.int64)
            for k,a in obj.saved.items():
                params[obj.id+"_"+k] = a
        print(seed,[(v.name,v.clock_stop["updates"]) for v in objects.values()],flush=True)
    for key,d in records["models"].items():
        name = key.split("_")[0]
        w = {k[len(key)+1:]:v for k,v in params.items() if k.startswith(key+"_")}
        for i,part in enumerate(("validation","public"),start=1):
            z,rate = train.predict(name,w,x[split==i])
            raw[key+"_"+part] = z
            d[part] = train.metrics(z,y[split==i])
            if rate is not None:
                d[part]["firing_fraction"] = rate
    records["passed"] = all(v["first_epoch_match"] and v["params_bitwise_same"]
                            for v in records["models"].values())
    records["hcsn_max_cost_residual"] = max(hx.MAXERR.values())
    train.save(out/"ROUNDS.json",rounds)
    for file,store in (("CLOCKS",clocks),("WEIGHTS",params),("SCORES",raw)):
        np.savez_compressed(out/(file+".npz"),**store)
    records["evidence"] = {p.name:train.sha(p) for p in sorted(out.iterdir()) if p.is_file()}
    train.save(out/"RESULT.json",records)
    print("interleaved",records["passed"],train.sha(out/"RESULT.json"))
    assert records["passed"]


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for k in ("data","out","baseline","hx"):
        ap.add_argument(k,type=Path)
    ap.add_argument("--manifest",required=True)
    args = ap.parse_args()
    with threadpool_limits(limits=1):
        execute(args.data,args.out,args.baseline,args.hx,args.manifest)

