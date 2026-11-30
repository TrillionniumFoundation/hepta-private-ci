"""Equal-target CPU timing for direct, reverse-Newton, and strong-Wolfe LBFGS edits."""
import argparse
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time

import numpy as np
import torch

from directed_response import gain_function
from graph_kernel import reference_kernel
from write_transition_weights import ContourResponse


ROOT = Path(__file__).resolve().parent
METHODS = ("direct", "lbfgs", "reverse_newton")
TARGETS = ((0,1.),(1,-.75),(2,.5),(3,-1.),(1,.9),(2,-.6))
TOL = 1e-6
timer = time.perf_counter


class Layer:
    def __init__(self):
        spec = json.loads((ROOT/"graph_result.json").read_text())["kernel_example"]
        base = json.loads((ROOT/"directed_result.json").read_text())["cases"]["defective"]
        write = json.loads((ROOT/"transition_write_result.json").read_text())
        self.gain = spec["static_gain"]
        self.gamma = spec["gamma"]
        self.eye = torch.eye(4,dtype=torch.float64)
        self.off = ~torch.eye(4,dtype=torch.bool)
        self.flat_indices = torch.arange(16).reshape(4,4)[self.off]
        self.coordinate_basis = torch.eye(16,dtype=torch.float64).index_select(0,self.flat_indices)
        self.q = np.asarray(base["generator"])
        self.current = np.asarray(base["response"])
        self.delta = np.asarray(write["desired_wall_change"])
        self.initial = self.coordinates(self.q)
        weights = np.array(spec["coefficients"])
        self.width = int(np.ceil(np.sqrt(len(weights))))
        padded = np.pad(weights,(0,(-len(weights))%self.width))
        self.blocks = torch.from_numpy(padded.reshape(-1,self.width))
        self.contour = None

    def prepare_direct(self):
        self.f = gain_function(4096)
        self.contour = ContourResponse(self.f,128)

    def coordinates(self,q):
        p = torch.from_numpy(np.eye(4)+q/self.gamma)
        return (p.log()-p.diag().log()[:,None])[self.off]

    def target(self,which):
        shift, scale = which
        return torch.from_numpy(self.current+scale*np.roll(self.delta,(shift,shift),axis=(0,1)))

    def response(self,theta):
        logits = (theta@self.coordinate_basis).reshape(4,4)
        p = logits.softmax(1)
        powers = [self.eye,p]
        for _ in range(2,self.width):
            powers.append(powers[-1]@p)
        blocks = (self.blocks@torch.stack(powers).reshape(self.width,-1)).reshape(-1,4,4)
        stride = powers[-1]@p
        out = blocks[-1]
        for b in blocks[:-1].flip((0,)):
            out = out@stride+b
        return self.gain*out


def solve(layer,method,target):
    start = timer()
    theta=layer.initial.clone().requires_grad_(True)
    evaluations=backward=updates=0
    def measured():
        nonlocal evaluations
        evaluations+=1
        return float((layer.response(theta.detach())-target).abs().max())
    err=measured()
    if method=="direct":
        try:
            q,_=layer.contour.inverse(target.numpy(),layer.f(0))
            p=np.eye(4)+q/layer.gamma
            if p.min()<=0:
                raise ValueError("inadmissible transition")
            with torch.no_grad():
                theta.copy_(layer.coordinates(q))
            updates=1
            err=measured()
        except (ValueError,ArithmeticError,np.linalg.LinAlgError):
            return dict(success=False,seconds=timer()-start,error=err,steps=0,
                        forwards=evaluations,backwards=0)
    elif method=="reverse_newton":
        def coordinates(z):
            return layer.response(z).reshape(-1).index_select(0,layer.flat_indices)
        while err>TOL and updates<12:
            j=torch.func.jacrev(coordinates)(theta.detach())
            evaluations+=2
            backward+=1
            step=torch.linalg.solve(j,target[layer.off]-coordinates(theta.detach()))
            before=theta.detach().clone()
            accepted=False
            for reductions in range(9):
                with torch.no_grad():
                    theta.copy_(before+step/(2**reductions))
                after=measured()
                if after<err:
                    err=after
                    accepted=True
                    break
            if not accepted:
                break
            updates+=1
    elif method=="lbfgs":
        opt=torch.optim.LBFGS([theta],lr=1.,max_iter=1,history_size=15,tolerance_grad=1e-13,
                              tolerance_change=1e-19,line_search_fn="strong_wolfe")
        def closure():
            nonlocal evaluations,backward
            opt.zero_grad()
            loss=5000*(layer.response(theta)-target).square().sum()
            loss.backward()
            evaluations+=1
            backward+=1
            return loss
        while err>TOL and updates<120:
            opt.step(closure)
            updates+=1
            err=measured()
    else:
        raise ValueError(method)
    return dict(success=err<=TOL,seconds=timer()-start,error=err,steps=updates,
                forwards=evaluations,backwards=backward)


def cold(method):
    start=timer()
    layer=Layer()
    common=timer()-start
    start=timer()
    if method=="direct":
        layer.prepare_direct()
    setup=timer()-start
    solved=solve(layer,method,layer.target(TARGETS[0]))
    return dict(method=method,load_shared_layer_s=common,method_setup_s=setup,attempt=solved)


def main():
    cpu="unknown"
    if Path("/proc/cpuinfo").is_file():
        cpu=next((v.split(":",1)[1].strip() for v in Path("/proc/cpuinfo").read_text().splitlines()
                  if v.startswith("model name")),cpu)
    layer=Layer()
    start=timer()
    reference_kernel(1.5,5e-4)
    shared_table=timer()-start
    start=timer()
    layer.prepare_direct()
    direct_setup=timer()-start
    warmup={}
    for name in METHODS:
        warmup[name]=solve(layer,name,layer.target((3,.37)))
    rows=[]
    for rep in range(3):
        for k in range(len(TARGETS)):
            idx=(k+rep)%len(TARGETS)
            target=layer.target(TARGETS[idx])
            for j in range(3):
                name=METHODS[(j+k+rep)%3]
                rows.append(dict(repetition=rep,target=idx,method=name,**solve(layer,name,target)))
    cold_rows=[]
    for rep in range(3):
        for j in range(3):
            name=METHODS[(rep+j)%3]
            start=timer()
            out=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--cold",name],
                               text=True,capture_output=True,check=True)
            wall=timer()-start
            cold_rows.append(dict(repetition=rep,whole_process_s=wall,**json.loads(out.stdout)))
    summary={}
    for name in METHODS:
        valid=[v for v in rows if v["method"]==name]
        cold_valid=[v for v in cold_rows if v["method"]==name]
        summary[name]=dict(successes=sum(v["success"] for v in valid),cases=len(valid),
            median_online_seconds=statistics.median(v["seconds"] for v in valid),
            range_online_seconds=[min(v["seconds"] for v in valid),max(v["seconds"] for v in valid)],
            median_steps=statistics.median(v["steps"] for v in valid),max_error=max(v["error"] for v in valid),
            cold_successes=sum(v["attempt"]["success"] for v in cold_valid),
            median_cold_entire_process_s=statistics.median(v["whole_process_s"] for v in cold_valid))
    return dict(cpu=cpu,architecture=platform.machine(),torch=torch.__version__,numpy=np.__version__,
                threads=torch.get_num_threads(),precision="float64",tolerance=TOL,
                shared_contract_table_uncached_s=shared_table,direct_contour_preprocessing_s=direct_setup,
                cold_trials=cold_rows,warmup=warmup,summary=summary,warm_trials=rows)


if __name__=="__main__":
    torch.set_num_threads(1)
    if any(os.environ.get(k)!="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")):
        raise RuntimeError("set all three CPU thread counts to one")
    cli=argparse.ArgumentParser()
    cli.add_argument("--cold",choices=METHODS)
    arg=cli.parse_args()
    print(json.dumps(cold(arg.cold) if arg.cold else main(),indent=2,allow_nan=False))
