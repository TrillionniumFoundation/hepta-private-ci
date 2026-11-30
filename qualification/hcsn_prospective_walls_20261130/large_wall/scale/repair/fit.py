"""A prospectively frozen, function-preserving compiler repair on six independent cold CPU fits."""
import argparse
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
BASE=Path("/home/qq/hcsn-037661-wall-repair-1c919bea")
SRC=Path("/home/qq/hcsn-037661-scale-smoke-ec58b26d/source/scale")
DATA=Path("/home/qq/hepta-wikiscale-037661-seed73/data")
PY="/home/qq/hepta-wikiscale-037661-seed73/bin/python"
SEEDS=(38071,38113,38287)
STOPS=(256,1024,3121)
ENV={**os.environ,"OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MALLOC_ARENA_MAX":"2","CUDA_VISIBLE_DEVICES":"","HIP_VISIBLE_DEVICES":""}


def append(path,record):
    with path.open("a") as f:f.write(json.dumps(record,allow_nan=False)+"\n");f.flush()


def digest(raw):return hashlib.sha256(raw).hexdigest()


def initialize(s):
    import torch
    import numpy as np
    sys.path.insert(0,str(SRC));from scale_model import written
    from data import corpus,Stream
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    device=torch.device("cpu");tic=time.perf_counter()
    data,panels,part,pid=corpus(SRC,DATA,device)
    streams=Stream(len(data["train"]),s,STOPS,device)
    tables=json.loads((SRC.parent/"tables.json").read_text())
    return device,data,panels,part,pid,streams,tables,time.perf_counter()-tic


def direct(arm,seed,data,stream,tables):
    import torch
    from scale_model import written
    torch.manual_seed(seed)
    net,meta,lp=written(tables,data["train"].numpy(),stream,STOPS[0])
    t=time.perf_counter()
    if arm=="repair":
        gen=torch.Generator(device="cpu").manual_seed(seed^0x4843534e)
        with torch.no_grad():
            for b in net.blocks:b.ff[0].weight.uniform_(-1/math.sqrt(448),1/math.sqrt(448),generator=gen)
    meta["additional_w1_initialization_seconds"]=time.perf_counter()-t if arm=="repair" else 0.
    meta["extra_initialized_w1_values"]=sum(b.ff[0].weight.numel() for b in net.blocks) if arm=="repair" else 0
    return net,meta,lp


def equivalence(seed,core):
    import torch
    import numpy as np
    tic=time.perf_counter()
    device,data,panels,part,pid,stream,tables,setup=initialize(seed)
    from run import parameter_receipt
    a,sa,pa=direct("original",seed,data,stream,tables);b,sb,pb=direct("repair",seed,data,stream,tables)
    assert np.array_equal(pa,pb) and sa["index_sha256"]==sb["index_sha256"]
    with torch.inference_mode():
        syn=torch.stack([torch.arange(256).roll(i) for i in range(21)],1)
        chunks={"all_256_bytes_at_each_of_21_positions":syn,"fixed_dev_512_windows":panels["validation"][:,:-1].long()}
        evidence={}
        for label,xx in chunks.items():
            wall=[0.]*4;hidden=[0.]*4;pairlog=0.;me=0.;actualrows=0
            for inp in xx.split(16):
                ha=a.embed(inp)+a.pos;hb=b.embed(inp)+b.pos
                for i,(ba,bb) in enumerate(zip(a.blocks,b.blocks)):
                    za=ba.boundary(ha);zb=bb.boundary(hb)
                    wall[i]=max(wall[i],float((za-zb).abs().max()))
                    ha=ba.receive(za);hb=bb.receive(zb);hidden[i]=max(hidden[i],float((ha-hb).abs().max()))
                la=a.head(a.norm(ha)).log_softmax(-1);lb=b.head(b.norm(hb)).log_softmax(-1)
                pairlog=max(pairlog,float((la-lb).abs().max()))
                me=max(me,float((la-torch.from_numpy(pa[inp.numpy()])).abs().max()));actualrows+=len(inp)
            assert max(wall+hidden+[pairlog])==0. and me<1e-4
            evidence[label]={"rows":actualrows,"byte_positions":actualrows*21,"bank_positions_per_layer":actualrows*21*256,
                "per_layer_boundary_max_abs":wall,"per_layer_hidden_max_abs":hidden,
                "pair_max_log_probability_gap":pairlog,"original_vs_analytic_table_max_logp_gap":me,
                "input_sha256":digest(xx.int().numpy().astype("<i4").tobytes())}
    hi,parts=parameter_receipt(a);hj,parts2=parameter_receipt(b)
    modified=[n for n in parts if parts[n]!=parts2[n]]
    assert len(modified)==4 and all(n.endswith(".ff.0.weight") for n in modified)
    return {"seed":seed,"core":core,"torch":str(torch.__version__),"original_full_fp32_sha256":hi,"repair_full_fp32_sha256":hj,
            "only_differing_tensors":modified,"stream_digest":stream.digest(256),"tests":evidence,"seconds":time.perf_counter()-tic}


def monitored(net):
    return {f"block{i}.{name}":p for i,b in enumerate(net.blocks) for name,p in
            (("W1",b.ff[0].weight),("b1",b.ff[0].bias),("W2",b.ff[2].weight),("b2",b.ff[2].bias),
             ("pre_weight",b.pre.weight),("pre_bias",b.pre.bias),("sender",b.send.weight),("receiver",b.receive.weight))}


def update_audited(net,opt,rows,tracked,history,update):
    import torch
    import torch.nn.functional as F
    opt.zero_grad(set_to_none=True)
    z=net(rows[:,:-1]);ce=F.cross_entropy(z.flatten(0,1),rows[:,1:].reshape(-1));(64*ce).backward()
    gs=[p.grad for p in net.parameters()]
    if any(g is None for g in gs):raise ValueError("Disconnected trainable tensor")
    torch._foreach_mul_(gs,1./64)
    tick=time.perf_counter()
    for key,p in tracked.items():
        item=history[key]
        if item["first_nonzero_bp"] is not None:continue
        item["checked"]+=1;mag=float(torch.linalg.vector_norm(p.grad))
        if mag:
            item["first_nonzero_bp"]=update;item["first_nonzero_global_batch"]=256+update;item["first_task_gradient_norm"]=mag
    diagnostic=time.perf_counter()-tick
    total=torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True);opt.step()
    return float(ce),float(total),diagnostic


def persist(p,obj):
    import torch
    tmp=p.with_suffix(".writing");torch.save(obj,tmp);tmp.replace(p)


def fit(arm,seed,core):
    tic=time.perf_counter()
    import torch
    device,data,panels,part,pid,stream,tables,setup=initialize(seed)
    from run import optimize,parameter_receipt
    from scale_model import score
    from data import atomic_json
    out=BASE/f"{arm}-{seed}";out.mkdir(exist_ok=True)
    cfg={"source":digest(Path(__file__).read_bytes()),"seed":seed,"arm":arm,"code_seed":seed^0x4843534e,
         "Kaggle_pinned_graph_source":digest((SRC/"kaggle_scale.py").read_bytes()),"threads":1,"core":core,"stops":STOPS}
    assert cfg["Kaggle_pinned_graph_source"]=="ec58b26db07477ca6269000aad82068e77f0bf4c32b75edcd81053605af776cb"
    ck=out/"adam.pt";init_t=time.perf_counter()
    net,meta,logp=direct(arm,seed,data,stream,tables);h,initial=parameter_receipt(net)
    opt=optimize(net,device);tracked=monitored(net);init_time=time.perf_counter()-init_t
    if ck.exists():
        state=torch.load(ck,weights_only=True,map_location="cpu",mmap=True)
        assert state["config"]==cfg and state["index"]==stream.digest(state["step"])
        if state["step"]<STOPS[-1]:assert state["next_ids"]==stream.ids[state["step"]].tolist()
        net.load_state_dict(state["model"]);opt.load_state_dict(state["adam"]);torch.set_rng_state(state["rng"])
        m=state["meta"];step=state["step"];del state
        m["restores"].append({"at_step":step,"extra_cold_setup_seconds":time.perf_counter()-tic})
    else:
        step=256;activity={n:{"checked":0,"first_nonzero_bp":None,"first_nonzero_global_batch":None,"first_task_gradient_norm":None} for n in tracked}
        m={"seed":seed,"arm":arm,"core":core,"config":cfg,"torch":str(torch.__version__),"data":part,"panels":pid,
           "direct":meta,"initial_sha256":h,"first_cold_data_setup_seconds":setup,
           "first_cold_graph_optimizer_seconds":init_time,"first_gradient":activity,"fit_path_seconds":0.,
           "gradient_audit_seconds":0.,"all_scoring_seconds":0.,"checkpoint_seconds":0.,"restores":[],"endpoints":{}}
    def savepoint():
        t=time.perf_counter()
        persist(ck,{"config":cfg,"step":step,"index":stream.digest(step),
                "next_ids":stream.ids[step].tolist() if step<len(stream.ids) else None,
                "model":net.state_dict(),"adam":opt.state_dict(),"rng":torch.get_rng_state(),"meta":m})
        m["checkpoint_seconds"]+=time.perf_counter()-t
    def endpoint():
        t=time.perf_counter();fp,now=parameter_receipt(net)
        v=score(net,panels["validation"],device);te=score(net,panels["test"],device)
        activation={}
        for name,p in tracked.items():
            activation[name]={"task_first":m["first_gradient"][name]["first_nonzero_bp"],
                              "current_nonzero_parameters":int(torch.count_nonzero(p.detach()))}
        if arm=="original":
            for n,entry in activation.items():
                if n.split(".")[-1] in ("W1","b1","W2","pre_bias"):
                    assert entry["task_first"] is None and entry["current_nonzero_parameters"]==0
        eval_sec=time.perf_counter()-t;m["all_scoring_seconds"]+=eval_sec
        direct_secs=meta["statistic_seconds"]+meta["compilation_seconds"]+meta["additional_w1_initialization_seconds"]
        m["endpoints"][str(step)]={"steps":step,"bp_steps":step-256,"target_exposures":step*672,"input_sha256":stream.digest(step),
                  "model_sha256":fp,"distinct_windows":stream.distinct[step],"validation":v,"test":te,"activation":activation,
                  "equal_exposure_fit_seconds":m["fit_path_seconds"]-m["gradient_audit_seconds"]+direct_secs,
                  "training_path_seconds_with_gradient_checks_and_direct":m["fit_path_seconds"]+direct_secs,
                  "scoring_seconds_this_endpoint":eval_sec,"cold_this_invocation_seconds_through_scoring":time.perf_counter()-tic,
                  "changed_tensors_from_initial":{n:now[n]!=initial[n] for n in now}}
        atomic_json(out/"partial.json",m);append(out/"progress.jsonl",{"event":"endpoint","step":step,"test_bpb":te["bpb"]})
        net.train()
    if str(step) not in m["endpoints"] and step in STOPS:endpoint();savepoint()
    while step<STOPS[-1]:
        t=time.perf_counter();x=data["train"][stream.tensor[step]].long()
        loss,grad,diagnostic=update_audited(net,opt,x,tracked,m["first_gradient"],step-255)
        m["fit_path_seconds"]+=time.perf_counter()-t;m["gradient_audit_seconds"]+=diagnostic
        step+=1
        if step%64==0:append(out/"progress.jsonl",{"event":"train","step":step,"cross_entropy":loss,"grad_norm":grad,"fit_seconds":m["fit_path_seconds"]})
        if step in STOPS:endpoint()
        if step%256==0 or step in STOPS:savepoint()
    m["complete_seconds_this_cold_process"]=time.perf_counter()-tic
    m["final_checkpoint_sha256"]=None
    with ck.open("rb") as f:
        hh=hashlib.sha256()
        for chunk in iter(lambda:f.read(1<<20),b""):hh.update(chunk)
        m["final_checkpoint_sha256"]=hh.hexdigest()
    atomic_json(out/"result.json",m);print("COMPLETED",arm,seed,m["endpoints"]["3121"]["test"]["bpb"],flush=True)


def lane(core,seeds):
    for s in seeds:
        diag=BASE/f"equivalence-{s}.json"
        if not diag.exists():
            subprocess.run(["taskset","-c",str(core),PY,__file__,"--mode","check","--seed",str(s),"--core",str(core)],check=True,env=ENV)
        for arm in (("repair","original") if s==38113 else ("original","repair")):
            out=BASE/f"{arm}-{s}";out.mkdir(exist_ok=True)
            if (out/"result.json").exists():continue
            start=time.perf_counter();when=time.time()
            with (out/"stdout.log").open("a") as f:
                rc=subprocess.run(["taskset","-c",str(core),PY,__file__,"--mode","fit","--seed",str(s),
                                   "--arm",arm,"--core",str(core)],env=ENV,stdout=f,stderr=f).returncode
            append(BASE/"cold_times.jsonl",{"arm":arm,"seed":s,"core":core,"launch_unix":when,"exit_status":rc,
                                            "subprocess_cold_seconds":time.perf_counter()-start})
            if rc:raise RuntimeError(f"Failed {arm} seed {s} (rc={rc}); please inspect log")
            print("COLD_COMPLETE",arm,s,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=("driver","check","fit"),default="driver")
    p.add_argument("--arm",choices=("original","repair"));p.add_argument("--seed",type=int,choices=SEEDS)
    p.add_argument("--core",type=int);a=p.parse_args();BASE.mkdir(exist_ok=True)
    if a.mode=="driver":
        import concurrent.futures
        lock=(BASE/"driver.lock").open("a");fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        print("STARTED_EXCLUSIVE_COLD_FITS",flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(lane,6,(38071,38287)),pool.submit(lane,10,(38113,))]
            for future in concurrent.futures.as_completed(fs):future.result()
    elif a.mode=="check":
        assert os.sched_getaffinity(0)=={a.core}
        result=equivalence(a.seed,a.core);(BASE/f"equivalence-{a.seed}.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    else:
        assert os.sched_getaffinity(0)=={a.core};fit(a.arm,a.seed,a.core)
