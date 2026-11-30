"""Offline six-arm wall-language training, exact Adam continuation and cold deployment evaluation."""
import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import tempfile
import time
import zipfile
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG",":4096:8")
os.environ.setdefault("OMP_NUM_THREADS","1")
os.environ.setdefault("MKL_NUM_THREADS","1")
import numpy as np
import torch
from scale_model import model_for,written,score,update,sync,structural_checks
from data import B,T,Stream,advance_counts,atomic_json,corpus,sha,statistical_score
from compiler import log_table
SRC=Path(__file__).resolve().parent
ARMS=("full","transformer","off","lif","hybrid","lif_residual")
SEEDS=(38071,38113,38287)
STOPS=(256,1024,3121,6242,12483,24966)
OUTPUTS=("result.json","progress.jsonl","weights.zip","resume.zip")
STOP=False


def request_stop(*_):
    global STOP
    STOP=True


def file_sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1<<20),b""):h.update(chunk)
    return h.hexdigest()


def code_id():
    files=[SRC/n for n in ("run.py","scale_model.py","lif_graph.py","data.py","kaggle-input.json")]
    files += [SRC.parent/"study.py",SRC.parent/"direct/compiler.py",SRC.parent/"tables.json"]
    return sha("\n".join(file_sha(p) for p in files).encode())


def save(path,obj):
    tmp=path.with_suffix(".writing");torch.save(obj,tmp);tmp.replace(path)


def optimize(model,device):
    return torch.optim.AdamW(model.parameters(),lr=.0006,weight_decay=.01,fused=(device.type=="cuda"),foreach=False)


def parameter_receipt(net):
    total=hashlib.sha256();by_tensor={}
    for name,parameter in net.named_parameters():
        block=parameter.detach().cpu().contiguous().numpy()
        by_tensor[name]=hashlib.sha256(memoryview(block).cast("B")).hexdigest()
        total.update(name.encode());total.update(memoryview(block).cast("B"))
    return total.hexdigest(),by_tensor


def paired_intervals(arms,seed,step):
    ref=arms.get(f"full-{seed}",{}).get("points",{}).get(str(step))
    if ref is None:return {}
    rng=np.random.default_rng(50419)
    n=len(ref["test"]["per_window_bpb"]);scores={}
    # Paired held windows conditional on this trained seed, not an across-seed interval.
    indices=rng.integers(0,n,size=(2000,n),dtype=np.int32)
    for key,run in arms.items():
        if run["seed"]!=seed or run["arm"]=="full" or str(step) not in run["points"]:continue
        other=run["points"][str(step)]
        differences=np.asarray(ref["test"]["per_window_bpb"])-np.asarray(other["test"]["per_window_bpb"])
        means=differences[indices].mean(1)
        scores[run["arm"]]={"mean_full_minus_comparator":float(differences.mean()),
            "paired95":np.quantile(means,[.025,.975]).tolist(),"held_windows":n}
    return scores


def safe_members(z):
    for k in z.namelist():
        if Path(k).name!=k:raise ValueError("Unexpected archive member")
    if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("Duplicate archive members")


class Study:
    def __init__(self,args):
        self.args=args;self.start=time.perf_counter();self.deadline=self.start+args.seconds
        self.device=torch.device("cpu" if args.smoke else "cuda")
        if not args.smoke and (not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name()):
            raise RuntimeError("The production run requires an actually allocated NVIDIA T4")
        if args.local_data and not args.smoke:raise ValueError("Production requires pinned mounted Kaggle splits")
        torch.set_num_threads(1);torch.set_num_interop_threads(1)
        if self.device.type=="cuda":
            torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
            torch.backends.cudnn.benchmark=False
        self.out=args.out.resolve();self.out.mkdir(parents=True,exist_ok=True)
        self.cache=args.cache.resolve();self.cache.mkdir(parents=True,exist_ok=True)
        self.stops=(1,2) if args.smoke else STOPS
        self.seeds=(SEEDS[0],) if args.smoke else SEEDS
        self.arms=(args.smoke_arm,) if args.smoke_arm else ARMS
        self.tables=json.loads((SRC.parent/"tables.json").read_text())
        self.data,self.panels,parts,panel_ids=corpus(SRC,args.local_data,self.device)
        self.train=self.data["train"].to(self.device)
        self.raw=self.data["train"].numpy()
        if args.smoke:
            # A test-only panel while preserving the actual original graph and real 32x21 updates.
            self.panels={k:v[:4] for k,v in self.panels.items()}
        self.streams={s:Stream(len(self.train),s,self.stops,self.device) for s in self.seeds}
        self.cfg={"code_sha256":code_id(),"smoke":args.smoke,"arms":self.arms,"seeds":self.seeds,
                  "stops":self.stops,"B":B,"T":T,"source_sha256":{k:v["canonical_sha256"] for k,v in parts.items()},
                  "precision":"CPU fp32" if args.smoke else "T4 fp16 autocast, fp32 master/statistical table, fixed loss scaling 64, clip norm 1"}
        self.cfg_hash=sha(json.dumps(self.cfg,sort_keys=True).encode())
        self.r={"configuration":self.cfg,"configuration_sha256":self.cfg_hash,"partitions":parts,"panel_ids":panel_ids,
                "panels_scored":len(self.panels["test"]),"arms":{},"paired_test_full_minus":{},"statistical_reference":{},"status":"RUNNING","events":[],
                "device":str(self.device),"torch":str(torch.__version__),"cuda_version":torch.version.cuda,
                "gpu_name":torch.cuda.get_device_name() if not args.smoke else None,
                "gpu_capability":list(torch.cuda.get_device_capability()) if not args.smoke else None,
                "optimizer":"AdamW(lr=0.0006,weight_decay=0.01)","cohort_schedule":"seed, increasing step, all six arms; no score controls schedule",
                "test_access":"Snapshot weights fixed before precommitted paired panel scoring. Test values never select a training step or hyperparameter."}
        self.state_files=self.cache/"states";self.weights=self.cache/"fp16"
        self.state_files.mkdir(exist_ok=True);self.weights.mkdir(exist_ok=True)
        if args.resume_from:self.import_checkpoint(args.resume_from)
        elif (self.out/"result.json").exists() or any(self.state_files.glob("*.pt")):
            raise ValueError("Existing work requires explicit --resume-from; refusing to overwrite")
        self.event("begin_invocation",fresh=not bool(args.resume_from),setup_seconds=time.perf_counter()-self.start)
        if not args.resume_from:self.export(all_weights=True)

    def event(self,kind,**info):
        record={"kind":kind,"unix_time":time.time(),"invocation_seconds":time.perf_counter()-self.start,**info}
        with (self.out/"progress.jsonl").open("a") as f:f.write(json.dumps(record,allow_nan=False,separators=(",",":"))+"\n");f.flush()
        print(kind,info.get("key",""),info.get("step",""),flush=True)

    def import_checkpoint(self,folder):
        folder=folder.resolve()
        with zipfile.ZipFile(folder/"resume.zip") as z:
            safe_members(z);frozen=json.loads(z.read("manifest.json"));assert frozen["configuration_sha256"]==self.cfg_hash
            source=frozen["report"];assert source["configuration_sha256"]==self.cfg_hash
            mapped=frozen["states"];assert set(z.namelist())==set(mapped)|{"manifest.json"}
            expected_weights={key+".pt":r["deploy"]["sha256"] for key,r in source["arms"].items() if r.get("completed")}
            rollback_weights=frozen["weights_zip_sha256"]!=file_sha(folder/"weights.zip")
            for stale in self.state_files.glob("*.pt"):
                if stale.name not in mapped:stale.unlink()
            for stale in self.weights.glob("*.pt"):
                if stale.name not in expected_weights:stale.unlink()
            for n,d in mapped.items():
                dest=self.state_files/n
                with z.open(n) as src,dest.open("wb") as target:shutil.copyfileobj(src,target,1<<20)
                if file_sha(dest)!=d:raise ValueError("Corrupt restored optimizer state")
        with zipfile.ZipFile(folder/"weights.zip") as z:
            safe_members(z)
            # A gap between the atomic renames may expose a larger archive, or an
            # equivalent archive repacked with new timestamps. Authenticate each
            # frozen member and ignore any newly added final model.
            assert set(expected_weights)<=set(z.namelist())
            for name,digest in expected_weights.items():
                dest=self.weights/name
                with z.open(name) as src,dest.open("wb") as target:shutil.copyfileobj(src,target,1<<20)
                if file_sha(dest)!=digest:raise ValueError("Corrupt deployed weight member")
        if folder!=self.out:
            for f in ("weights.zip","resume.zip","progress.jsonl"):
                if (folder/f).exists():shutil.copy2(folder/f,self.out/f)
        self.r=source;self.r["status"]="RUNNING"
        self.r["events"].append({"event":"restored_public_model_and_optimizer_archives","newer_weights_superset":rollback_weights,"unix_time":time.time()})

    def export(self,all_weights=False):
        tick=time.perf_counter()
        if all_weights or not (self.out/"weights.zip").exists():
            tmp=self.out/"weights.writing"
            with zipfile.ZipFile(tmp,"w",zipfile.ZIP_STORED,allowZip64=True) as z:
                for f in sorted(self.weights.glob("*.pt")):z.write(f,f.name)
            tmp.replace(self.out/"weights.zip")
        states=sorted(self.state_files.glob("*.pt"))
        items={p.name:file_sha(p) for p in states}
        self.r["weights_zip_sha256"]=file_sha(self.out/"weights.zip")
        self.r["durable_state_files"]=items
        tmp=self.out/"resume.writing"
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_STORED,allowZip64=True) as z:
            for f in states:z.write(f,f.name)
            z.writestr("manifest.json",json.dumps({"configuration_sha256":self.cfg_hash,
                "weights_zip_sha256":self.r["weights_zip_sha256"],"states":items,"report":self.r},allow_nan=False))
        tmp.replace(self.out/"resume.zip")
        self.r["resume_zip_sha256"]=file_sha(self.out/"resume.zip")
        self.r["execution_seconds_this_invocation"]=time.perf_counter()-self.start
        self.r["last_public_archive_seconds"]=time.perf_counter()-tick
        atomic_json(self.out/"result.json",self.r)
        size=sum((self.out/n).stat().st_size for n in OUTPUTS)
        if size>1<<30:raise RuntimeError(f"Declared package exceeds 1 GiB: {size}")

    def statistical(self,seed):
        key=str(seed)
        if key in self.r["statistical_reference"]:return
        stream=self.streams[seed];counts=np.zeros((256,256),np.int64);prev=0;fit=0.;rows={}
        for stop in self.stops:
            tick=time.perf_counter();advance_counts(counts,self.raw,stream.ids[prev:stop]);fit+=time.perf_counter()-tick
            assert int(counts.sum())==stop*B*T
            lp=log_table(counts);tick=time.perf_counter()
            panels={k:statistical_score(lp,rows_) for k,rows_ in self.panels.items()}
            if stop==self.stops[-1]:
                panels["whole_test"]=statistical_score(lp,self.data["test"][:32] if self.args.smoke else self.data["test"])
            rows[str(stop)]={"training_targets":stop*B*T,"trained_index_sha256":stream.digest(stop),
                "nonzero_counts":int(np.count_nonzero(counts)),"fit_seconds_cumulative":fit,
                "metrics_seconds":time.perf_counter()-tick,"evaluation":panels}
            prev=stop
        self.r["statistical_reference"][key]=rows
        self.event("completed_separate_statistical_reference",key=key,step=prev)

    def record_state(self,key,net,opt,m,stream):
        cpu=torch.get_rng_state()
        states={"config":self.cfg_hash,"key":key,"state":net.state_dict(),"optimizer":opt.state_dict(),
                "torch_rng":cpu,"cuda_rng":torch.cuda.get_rng_state() if self.device.type=="cuda" else None,
                "metadata":m,"input_prefix_sha256":stream.digest(m["step"]),
                "next_ids":stream.ids[m["step"]].tolist() if m["step"]<len(stream.ids) else None}
        save(self.state_files/(key+".pt"),states)

    def get_fit(self,key,arm,seed,stream):
        tick=time.perf_counter();path=self.state_files/(key+".pt")
        torch.manual_seed(seed)
        if path.exists():
            state=torch.load(path,weights_only=True,map_location="cpu",mmap=True)
            assert state["config"]==self.cfg_hash and state["key"]==key
            m=state["metadata"];n=m["step"];assert stream.digest(n)==state["input_prefix_sha256"]
            if n<len(stream.ids):assert stream.ids[n].tolist()==state["next_ids"]
            net=model_for(arm,self.tables).to(self.device);net.load_state_dict(state["state"])
            opt=optimize(net,self.device);opt.load_state_dict(state["optimizer"]);torch.set_rng_state(state["torch_rng"])
            if self.device.type=="cuda":torch.cuda.set_rng_state(state["cuda_rng"])
            del state
            m["restore_count"]+=1;m["restore_time"]+=time.perf_counter()-tick
        else:
            n=0;direct=None
            if arm=="hybrid":
                n=self.stops[0];net,direct,lp=written(self.tables,self.raw,stream,n)
            else:net=model_for(arm,self.tables)
            h,tensor_hashes=parameter_receipt(net);tt=time.perf_counter();net=net.to(self.device);sync(self.device)
            transfer=time.perf_counter()-tt;opt=optimize(net,self.device)
            m={"step":n,"bp_steps":0,"fit_seconds":0. if direct is None else direct["statistic_seconds"]+direct["compilation_seconds"]+transfer,
               "direct":direct,"initial_sha256":h,"initial_tensor_sha256":tensor_hashes,"initial_setup_seconds":time.perf_counter()-tick,
               "initial_to_device_seconds":transfer,"restore_count":0,"restore_time":0.,
               "max_clip_norm_before_clipping":0.,"checkpoint_io_seconds":0.,"last_train_nats":None}
            if direct is not None:
                with torch.no_grad():
                    inp=self.panels["validation"][:2,:-1].long();actual=net.eval()(inp).float().log_softmax(-1)
                    exact=torch.from_numpy(lp[inp.cpu().numpy()]).to(self.device)
                    direct["native_fp32_logp_max_error"]=float((actual-exact).abs().max())
                    if direct["native_fp32_logp_max_error"]>1e-4:raise ValueError("Direct weights do not implement the same conditional table")
            self.r["arms"].setdefault(key,{"arm":arm,"seed":seed,"points":{},"parameters":sum(x.numel() for x in net.parameters()),
                "trunk_parameters":sum(x.numel() for x in net.blocks.parameters()),"step":n,"completed":False})
        return net,opt,m

    def segment(self,seed,arm,stop):
        key=f"{arm}-{seed}";row=self.r["arms"].get(key,{})
        if row.get("completed") or str(stop) in row.get("points",{}):return
        stream=self.streams[seed];net,opt,m=self.get_fit(key,arm,seed,stream);row=self.r["arms"][key]
        if self.device.type=="cuda":torch.cuda.reset_peak_memory_stats()
        net.train()
        while m["step"]<stop:
            if STOP or time.perf_counter()>=self.deadline:break
            n=m["step"];tick=time.perf_counter()
            x=self.train[stream.tensor[n]].long()
            ce,gn=update(net,opt,x,self.device);sync(self.device)
            m["fit_seconds"]+=time.perf_counter()-tick;m["step"]+=1;m["bp_steps"]+=1
            m["last_train_nats"]=float(ce);m["max_clip_norm_before_clipping"]=max(m["max_clip_norm_before_clipping"],float(gn))
            if m["step"]%256==0:self.event("training",key=key,step=m["step"],fit_seconds=m["fit_seconds"],loss=m["last_train_nats"])
            if m["step"]%1024==0 and m["step"]!=stop:
                t=time.perf_counter();self.record_state(key,net,opt,m,stream);m["checkpoint_io_seconds"]+=time.perf_counter()-t
        row["step"]=m["step"];row["training_metadata"]=dict(m)
        t=time.perf_counter();self.record_state(key,net,opt,m,stream);m["checkpoint_io_seconds"]+=time.perf_counter()-t
        if m["step"]!=stop:return
        moment=[v for s in opt.state.values() for k,v in s.items() if k in ("exp_avg","exp_avg_sq")]
        if m["bp_steps"]:
            assert len(moment)==2*len(list(net.parameters())) and all(v.device.type==self.device.type for v in moment)
        elif arm!="hybrid":raise ValueError("Non-hybrid run had no gradient update")
        frozen,parts=parameter_receipt(net)
        changed={k:parts[k]!=v for k,v in m["initial_tensor_sha256"].items()}
        if m["bp_steps"] and not any(changed.values()):raise ValueError("All BP parameters stayed at their starting values")
        t=time.perf_counter()
        v=score(net,self.panels["validation"],self.device,activity=arm.startswith("lif"))
        te=score(net,self.panels["test"],self.device)
        end=stop==self.stops[-1]
        point={"step":stop,"targets":stop*B*T,"distinct_input_windows":stream.distinct[stop],"index_sha256":stream.digest(stop),
               "bp_steps":m["bp_steps"],"fit_seconds":m["fit_seconds"],"cumulative_exposures_per_fit_second":stop*B*T/max(m["fit_seconds"],1e-12),
               "validation":v,"test":te,"scored_state_sha256":frozen,"changed_from_initialized_fp32_by_tensor":changed,"optimizer_moment_tensors":len(moment),
               "optimizer_moment_device":self.device.type if moment else None,"peak_cuda_bytes_this_segment":torch.cuda.max_memory_allocated() if self.device.type=="cuda" else 0}
        if end:
            full=self.data["test"][:32] if self.args.smoke else self.data["test"]
            point["whole_test"]=score(net,full,self.device,compact=True)
            point["structure"]=structural_checks(net,arm,self.panels["validation"],self.device)
        point["scoring_seconds"]=time.perf_counter()-t;row["points"][str(stop)]=point
        self.r["paired_test_full_minus"].setdefault(str(seed),{})[str(stop)]=paired_intervals(self.r["arms"],seed,stop)
        row["training_metadata"]=dict(m);self.event("closed_frozen_endpoint",key=key,step=stop,validation=v["bpb"],test=te["bpb"])
        if end:
            checkpoint=self.weights/(key+".pt")
            compact={n:p.detach().cpu().half() if p.is_floating_point() else p.cpu() for n,p in net.state_dict().items()}
            save(checkpoint,compact);del compact,opt,net,moment;gc.collect()
            if self.device.type=="cuda":torch.cuda.empty_cache()
            fresh=model_for(arm,self.tables).to(self.device)
            fresh.load_state_dict(torch.load(checkpoint,map_location="cpu",weights_only=True))
            cold={k:score(fresh,rr,self.device) for k,rr in self.panels.items()}
            row["deploy"]={"file":checkpoint.name,"sha256":file_sha(checkpoint),"bytes":checkpoint.stat().st_size,
                "format":"FP16 state_dict restored into a fresh original graph with FP32 parameters",
                "cold_validation_bpb":cold["validation"]["bpb"],"cold_test_bpb":cold["test"]["bpb"],
                "cold_whole_test":score(fresh,full,self.device,compact=True),
                "max_panel_per_window_bpb_displacement":max(float(np.abs(np.asarray(cold[k]["per_window_bpb"])-np.asarray(point[k]["per_window_bpb"])).max()) for k in cold)}
            row["completed"]=True;(self.state_files/(key+".pt")).unlink()
            self.export(all_weights=True)
        atomic_json(self.out/"result.json",self.r)

    def run(self):
        target=len(self.arms)*len(self.seeds)
        for seed in self.seeds:
            self.statistical(seed)
            for stop in self.stops:
                for arm in self.arms:
                    if STOP or time.perf_counter()>=self.deadline:return self.finish(False)
                    self.segment(seed,arm,stop)
                    # The optional smoke-only interruption exercises exported Adam restoration.
                    if self.args.pause_after and len([1 for r in self.r["arms"].values() for p in r["points"]])>=self.args.pause_after:
                        return self.finish(False)
                    if STOP or time.perf_counter()>=self.deadline:return self.finish(False)
                self.export()
        assert len([k for k,r in self.r["arms"].items() if r["completed"]])==target
        self.finish(True)

    def finish(self,complete):
        self.r["status"]="COMPLETED" if complete else "PARTIAL_REQUIRES_RESUME"
        self.r["completed_arm_seeds"]=[k for k,row in self.r["arms"].items() if row["completed"]]
        self.event("closed_invocation",complete=complete,completed_arm_seed_count=len(self.r["completed_arm_seeds"]))
        self.export(all_weights=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path("/kaggle/working"));p.add_argument("--cache",type=Path,default=Path("/kaggle/temp/hepta-wall10m"))
    p.add_argument("--resume-from",type=Path);p.add_argument("--seconds",type=float,default=42500)
    p.add_argument("--smoke",action="store_true");p.add_argument("--smoke-arm",choices=ARMS)
    p.add_argument("--local-data",type=Path);p.add_argument("--pause-after",type=int)
    a=p.parse_args()
    if (a.pause_after or a.smoke_arm) and not a.smoke:raise ValueError("Synthetic interruption and single-arm mode are smoke-only")
    if a.seconds<=0 or a.seconds>43200:raise ValueError("Invalid single-invocation budget")
    signal.signal(signal.SIGTERM,request_stop);signal.signal(signal.SIGINT,request_stop)
    study=Study(a)
    try:study.run()
    except Exception as exc:
        study.r["status"]="ERROR";study.event("error",message=str(exc));study.export(all_weights=True);raise


if __name__=="__main__":main()
