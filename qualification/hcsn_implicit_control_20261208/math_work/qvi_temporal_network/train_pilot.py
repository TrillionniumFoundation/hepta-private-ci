"""Validation-only public-data pilot; official test rows are not packaged.

This is a mechanism-development experiment. It does not certify final task
quality or compare equal wall-time training; every arm sees the same examples,
epochs, optimizer, selection rule and approximately the same parameter count.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import time

import numpy as np
import torch
from torch import nn

import neuron

HERE=Path(__file__).resolve().parent
SEED, EPOCHS, BATCH, LEARNING_RATE = 96401,20,256,.02
ARMS=("qvi","memory","frozen","mlp")
REPEATS=10


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def convert(rows):
    xy=rows[:,:16].astype(np.float32).reshape(-1,8,2)/50.-1.
    change=np.concatenate([np.zeros_like(xy[:,:1]),np.diff(xy,axis=1)],axis=1)
    position=np.broadcast_to(np.linspace(-1,1,8,dtype=np.float32)[None,:,None],(*xy.shape[:2],1))
    x=np.repeat(np.concatenate([xy,change,position],axis=-1),REPEATS,axis=1)
    return x,rows[:,-1].astype(np.int64)


class Mlp(nn.Module):
    def __init__(self,seed,device):
        super().__init__()
        generator=torch.Generator(device="cpu").manual_seed(seed)
        self.w1=nn.Parameter((.25*torch.randn((16,6),generator=generator)).to(device))
        self.b1=nn.Parameter(torch.zeros(6,device=device))
        self.w2=nn.Parameter((.05*torch.randn((6,10),generator=generator)).to(device))
        self.b2=nn.Parameter(torch.zeros(10,device=device))

    def forward(self,x):
        raw=x[:,::REPEATS,:2].reshape(len(x),16)
        hidden=torch.tanh(raw@self.w1+self.b1)
        return hidden@self.w2+self.b2


def score(net,x,y):
    rows=[]
    mass,escape,minimum=0.,0.,1.
    with torch.no_grad():
        for first in range(0,len(x),BATCH):
            if isinstance(net,neuron.Network):
                output=net(x[first:first+BATCH],diagnostics=True)
                logits=output["logits"]
                if net.arm!="memory":
                    mass=max(mass,float(output["maximum_mass_error"]))
                    escape=max(escape,float(output["escape"].max()))
                    minimum=min(minimum,float(output["minimum_probability"]))
            else:
                logits=net(x[first:first+BATCH])
            rows.append(logits)
        logits=torch.cat(rows)
        result=dict(cross_entropy=float(torch.nn.functional.cross_entropy(logits,y)),
                    accuracy=float((logits.argmax(-1)==y).float().mean()),
                    maximum_mass_error=mass,maximum_escape=escape,minimum_probability=minimum)
    if not np.isfinite(list(result.values())).all() or mass>1e-4 or escape>1e-7 or minimum<-1e-7:
        raise ArithmeticError("Validation left the predeclared numerical domain")
    return result


def save_checkpoint(net,path):
    np.savez_compressed(path,**{name:p.detach().cpu().numpy() for name,p in net.named_parameters()})


def train_one(arm,train,validation,out):
    start=time.perf_counter()
    net=Mlp(SEED,"cuda") if arm=="mlp" else neuron.Network(arm,SEED,dtype=torch.float32,device="cuda")
    optimizer=torch.optim.Adam(net.parameters(),lr=LEARNING_RATE)
    rng=np.random.default_rng(SEED+1000000)
    history,steps,clipped=[],0,0
    best_loss=float("inf")
    selected_epoch=0
    parameter_count=sum(p.numel() for p in net.parameters())
    save_checkpoint(net,out/f"{arm}_initial.npz")
    for epoch in range(EPOCHS+1):
        if epoch:
            permutation=rng.permutation(len(train[0]))
            for first in range(0,len(permutation),BATCH):
                indices=torch.as_tensor(permutation[first:first+BATCH],device="cuda")
                optimizer.zero_grad(set_to_none=True)
                logits=net(train[0][indices])
                loss=torch.nn.functional.cross_entropy(logits,train[1][indices])
                loss.backward()
                norm=torch.nn.utils.clip_grad_norm_(net.parameters(),5.,error_if_nonfinite=True)
                clipped+=int(norm>5.)
                optimizer.step()
                steps+=1
        if epoch%5==0:
            metric=score(net,*validation)
            torch.cuda.synchronize()
            row=dict(epoch=epoch,elapsed_seconds=time.perf_counter()-start,**metric)
            history.append(row)
            save_checkpoint(net,out/f"{arm}_epoch{epoch}.npz")
            if metric["cross_entropy"]<best_loss:
                best_loss=metric["cross_entropy"]
                selected_epoch=epoch
                save_checkpoint(net,out/f"{arm}_selected.npz")
            record=dict(arm=arm,seed=SEED,epochs_completed=epoch,optimizer_steps=steps,
                        gradient_clipped_steps=clipped,parameters=parameter_count,
                        selected_epoch=selected_epoch,history=history,
                        selected_sha256=sha256(out/f"{arm}_selected.npz"),
                        elapsed_seconds=time.perf_counter()-start)
            (out/f"{arm}_REPORT.json").write_text(json.dumps(record,indent=2)+"\n")
            print(json.dumps(dict(arm=arm,seed=SEED,**row)),flush=True)
    return record


def main():
    started=time.perf_counter()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    if not torch.cuda.is_available():
        raise RuntimeError("This bounded training pilot requires an actual CUDA device")
    qualification=json.loads((HERE/"qualification/RESULT.json").read_text())
    if (qualification.get("success") is not True
            or qualification["source_sha256"]["neuron.py"]!=sha256(HERE/"neuron.py")):
        raise RuntimeError("Exact current source must qualify before training")
    with np.load(HERE/"data/pendigits_train_only.npz",allow_pickle=False) as stored:
        if stored.files!=["train"]:
            raise ValueError("Only official training rows may be packaged for this pilot")
        raw=stored["train"]
    rng=np.random.default_rng(20261208851)
    fit,validation=[],[]
    for label in range(10):
        indices=rng.permutation(np.flatnonzero(raw[:,-1]==label))
        count=len(indices)//5
        validation.extend(indices[:count]);fit.extend(indices[count:])
    fit,validation=np.sort(fit),np.sort(validation)
    cpu_train,cpu_validation=convert(raw[fit]),convert(raw[validation])
    train=tuple(torch.from_numpy(a).to("cuda") for a in cpu_train)
    val=tuple(torch.from_numpy(a).to("cuda") for a in cpu_validation)
    out=HERE/"pilot"
    out.mkdir(exist_ok=False)
    np.savez_compressed(out/"split.npz",fit=fit,validation=validation)
    protocol=dict(schema="hcsn.qvi-temporal-validation-pilot.v1",
                  seed=SEED,arms=ARMS,epochs=EPOCHS,batch=BATCH,learning_rate=LEARNING_RATE,
                  repeats_per_spatial_point=REPEATS,dt=neuron.DT,spacing=neuron.SPACING,
                  lower_cells=neuron.LOWER,upper_cells=neuron.CELLS-neuron.LOWER,
                  train_count=len(fit),validation_count=len(validation),official_test_packaged=False,
                  selection="Lowest validation CE at epochs 0,5,10,15,20; first tie",
                  pricing_control="frozen is frozen reset-dependent pricing, not a frozen physical field",
                  memory_control="166 parameters; local short/long boundary memories replace full-law C/R",
                  mlp_control="172 parameters; same 16 raw coordinates",
                  task_timing="Eight arc-length-resampled spatial points; dt is a declared internal model clock",
                  runtime=dict(python=platform.python_version(),torch=torch.__version__,
                      cuda=torch.version.cuda,device=torch.cuda.get_device_name(0),
                      deterministic=True,tf32=False,threads=torch.get_num_threads(),
                      cublas_workspace=os.environ.get("CUBLAS_WORKSPACE_CONFIG")),
                  source_sha256={name:sha256(HERE/name) for name in
                      ("neuron.py","qualify.py","train_pilot.py","data/pendigits_train_only.npz")})
    (out/"PROTOCOL.json").write_text(json.dumps(protocol,indent=2)+"\n")
    reports=[train_one(arm,train,val,out) for arm in ARMS]
    result=dict(success=True,protocol=protocol,rows=reports,
                elapsed_seconds=time.perf_counter()-started,
                interpretation="Validation-only mechanism pilot; no held-out task score and no superiority claim")
    (out/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(dict(success=True,elapsed_seconds=result["elapsed_seconds"])),flush=True)


if __name__=="__main__":
    main()
