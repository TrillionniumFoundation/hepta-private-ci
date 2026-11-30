"""Descriptive new cold replays with a uniformly spaced dev-improvement grid."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

def run_child(data,arm,seed,out):
    from study import read_data,fit_partition,Online,adam_epoch,evaluate,store_native,torch,np,T0
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(seed)
    tr,val,_,_,_=read_data(data)
    base=-np.log2(((np.bincount(tr[:,6],minlength=27)+.5)/(len(tr)+13.5))[val[:,6]]).mean()
    t0=time.perf_counter();p,q,_,_=fit_partition(tr);dt=time.perf_counter()-t0
    dat=torch.from_numpy(tr)
    if arm=="online":method=Online(p,q,tr)
    else:
        x=torch.tensor(np.log(p/(1-p)),requires_grad=True);y=torch.tensor(np.log(q),requires_grad=True)
        method=torch.optim.Adam([x,y],lr=.03)
    rng=np.random.default_rng(87000+seed);fit=valid=exports=0.
    levels=[i/1000 for i in range(200,401,25)];hits={str(v):None for v in levels}
    dev=[]
    for e in range(21):
        if e:
            t=time.perf_counter();order=rng.permutation(len(tr))
            if arm=="online":
                for ix in np.array_split(order,128):p,q=method.step(p,q,tr,ix)
            else:
                adam_epoch(dat,order,x,y,method)
                p=x.sigmoid().detach().numpy();q=y.softmax(1).detach().numpy()
            fit+=time.perf_counter()-t
        t=time.perf_counter();b=evaluate(p,q,val);valid+=time.perf_counter()-t;dev.append(b)
        qualified=[lev for lev in levels if hits[str(lev)] is None and b<=base-lev]
        if qualified:
            t=time.perf_counter();err=store_native(p,q,val[:96,:6],"gate.pt");exports+=time.perf_counter()-t
            after=time.perf_counter()-T0
            for lev in qualified:
                hits[str(lev)]=dict(epoch=e,dev=b,target=float(base-lev),process_to_native_s=after,
                                    optimizer_s=fit,cumulative_validation_s=valid,cumulative_native_s=exports,native_error=err)
    out.write_text(json.dumps(dict(seed=seed,arm=arm,data_only_initialization_s=dt,unigram_dev=base,
                  hits=hits,dev_trajectory=dev),indent=1)+"\n")


def main():
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int);p.add_argument("--arm");p.add_argument("--python",default=sys.executable);a=p.parse_args()
    if a.seed is not None:
        run_child(a.data,a.arm,a.seed,a.out);return
    cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
    a.out.mkdir(exist_ok=True,parents=True)
    for i,seed in enumerate((17,41,73)):
        arms=["online","adam"] if i%2==0 else ["adam","online"]
        for arm in arms:
            t=time.perf_counter()
            subprocess.run([a.python,__file__,"--data",str(a.data),"--arm",arm,"--seed",str(seed),
                "--out",str(a.out/f"{arm}-{seed}.json")],check=True,
                env={**os.environ,"HEPTA_CHILD_START":str(t),"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"})
if __name__=="__main__":main()
