"""Task-conditioned direct writes and full BP on the same native finite-volume cells."""
import time
START = time.perf_counter()
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

parser=argparse.ArgumentParser()
parser.add_argument("--stage",type=Path,required=True)
parser.add_argument("--data",type=Path,required=True)
parser.add_argument("--out",type=Path,required=True)
args=parser.parse_args()
sys.path.insert(0,str(args.stage))
import study
from literal_fv import FinancialChannelFVNetwork
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
NCLASS,WIDTH,STEPS=10,4,3
SEEDS=(71,137,263)
PROTOCOL="96ca83c16ad3e738f2992c155bf98293fd55744120ade75b85065c52f71f9b44"


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fit(x,y,penalty):
    """Return slopes in original units, centered intercept and scale information."""
    x=np.asarray(x,dtype=np.float64)
    y=np.asarray(y,dtype=np.float64)
    xm=x.mean(0)
    sx=np.maximum(x.std(0),1e-5)
    ym=y.mean(0)
    z=(x-xm)/sx
    w=np.linalg.solve(z.T@z/len(z)+penalty*np.eye(z.shape[1]),z.T@(y-ym)/len(z))/sx[:,None]
    return w,ym-xm@w


class Physical(nn.Module):
    def __init__(self):
        super().__init__()
        self.core=FinancialChannelFVNetwork(13,WIDTH,10,layers=2,risk_channel="american_put",
                                             atoms=3,dt=.25,dtype=torch.float32)
        self.core.head=nn.Identity()
        self.head=nn.Linear(STEPS*4*WIDTH, NCLASS)
        for cell in self.core.cells:
            cell.force_logits.requires_grad_(False)

    def features(self,x):
        return self.core(x.transpose(0,1))[0].transpose(0,1).flatten(1)

    def forward(self,x):
        return self.head(self.features(x))


@torch.no_grad()
def fit_head(model,x,y):
    f=torch.cat([model.features(b) for b in x.split(64)]).numpy()
    weight,bias=fit(f,np.eye(NCLASS)[y],.001)
    model.head.weight.copy_(torch.from_numpy(weight.T))
    model.head.bias.copy_(torch.from_numpy(bias))


def label_codes(y,seed):
    rng=np.random.default_rng(seed ^ 4063)
    codes=[]
    for _ in range(2):
        ordinals=rng.permutation(10)
        freqs=rng.choice(np.arange(1,10),WIDTH,replace=False)
        signal=.55*np.cos(np.pi*(ordinals[:,None]+.5)*freqs/10)
        codes.append(signal[y])
    return codes


@torch.no_grad()
def design(model,x,which):
    """Inputs/state are obtained by calling the actual unmodified cells."""
    rows=[]
    for batch in x.split(64):
        cells=model.core.cells[:which+1]
        states=[c.initial_state(len(batch)) for c in cells]
        pieces=[]
        for x_t in batch.unbind(1):
            wire=x_t
            for j,c in enumerate(cells):
                old=states[j]
                if j==which:
                    pieces.append(torch.cat((wire, old.log_boundary, old.refractory),1))
                states[j]=c.step(wire,old)
                wire=states[j].log_boundary
        rows.append(torch.stack(pieces,1))
    return torch.cat(rows).numpy().reshape(-1,rows[0].shape[-1])


@torch.no_grad()
def write_hidden(model,x,y,seed):
    codes=label_codes(y,seed)
    diagnostics=[]
    for i,cell in enumerate(model.core.cells):
        # Encode and invert the target in boundary rather than dollar units.
        target_mark=np.log1p(cell.log_wall_gain*codes[i])
        target=np.repeat(np.arctanh(np.expm1(target_mark)/cell.log_wall_gain),STEPS,axis=0)
        z=design(model,x,i)
        n=cell.input_size
        xx,prev,flow=z[:,:n],z[:,n:n+WIDTH],z[:,n+WIDTH:]
        first=cell.input_projection.weight.detach().clone()
        for j in range(WIDTH):
            a,_=fit(np.column_stack((xx,prev,flow[:,j])),target[:,j:j+1],.01)
            u=a[n:n+WIDTH,0]
            recur=u*min(1.,.6/max(np.abs(u).sum(),1e-12))
            fb=float(np.clip(a[-1,0],-.6,.6))
            residual=target[:,j]-prev @ recur-fb*flow[:,j]
            inp,bias=fit(xx,residual[:,None],.01)
            cell.input_projection.weight[j].copy_(torch.as_tensor(inp[:,0]))
            cell.input_projection.bias[j].fill_(float(bias[0]))
            cell.recurrent.weight[j].copy_(torch.as_tensor(recur))
            cell.flow_feedback[j].fill_(fb)
        diagnostics.append(float((cell.input_projection.weight-first).norm()))
    return diagnostics


def direct(initial,x,y,seed,method):
    with torch.no_grad():
        model=copy.deepcopy(initial)
        labels=y[np.random.default_rng(seed+721).permutation(len(y))] if method=="shuffled" else y
        edits=[] if method=="frozen" else write_hidden(model,x,labels,seed)
        fit_head(model,x,y)
    return model,{"hidden_input_weight_l2_changes":edits,"supervised_uses":len(x)*(1 if method=="frozen" else 3)}


class Linear(nn.Module):
    def __init__(self,blocks,head):
        super().__init__()
        self.blocks=nn.ModuleList()
        for w,b in [*blocks,head]:
            linear=nn.Linear(*w.shape)
            linear.weight.data.copy_(torch.as_tensor(w.T))
            linear.bias.data.copy_(torch.as_tensor(b))
            self.blocks.append(linear)

    def forward(self,x):
        for m in self.blocks[:-1]:
            x=m(x)
        return self.blocks[-1](x.flatten(1))


def linear(x,y,seed,project):
    features=x.numpy().astype(float)
    coeff=[]
    if project:
        for code in label_codes(y,seed):
            target=np.repeat(np.arctanh(code),STEPS,axis=0)
            w,b=fit(features.reshape(-1,features.shape[-1]),target,.01)
            coeff.append((w,b))
            features=features@w+b
    return Linear(coeff,fit(features.reshape(len(y),-1),np.eye(10)[y],.001)),{"supervised_uses":len(y)*(3 if project else 1)}


def adam(model,epochs,x,y,seed,budget=None,ridge=False):
    start=time.perf_counter()
    params=[p for p in model.parameters() if p.requires_grad]
    moments=[(torch.zeros_like(p),torch.zeros_like(p)) for p in params]
    counter=exposures=0
    overshoot=0.
    rng=np.random.default_rng(seed+5136)
    for epoch in range(epochs):
        for ids in np.array_split(rng.permutation(len(y)),len(y)//16):
            if budget is not None:
                saved=[p.detach().clone() for p in params]
            model.zero_grad(set_to_none=True)
            loss=F.cross_entropy(model(x[ids]),torch.as_tensor(y[ids]))
            loss.backward()
            with torch.no_grad():
                for p,(m,v) in zip(params,moments):
                    m.mul_(.9).add_(p.grad,alpha=.1)
                    v.mul_(.999).addcmul_(p.grad,p.grad,value=.001)
                    p.addcdiv_(m/(1-.9**(counter+1)), (v/(1-.999**(counter+1))).sqrt().add_(1.e-8),value=-.01)
            elapsed=time.perf_counter()-start
            if budget is not None and elapsed>budget:
                with torch.no_grad():
                    for p,old in zip(params,saved):p.copy_(old)
                overshoot=elapsed-budget
                break
            counter+=1
            exposures+=len(ids)
        else:
            continue
        break
    if ridge:fit_head(model,x,y)
    return model,{"accepted_adam_steps":counter,"accepted_gradient_examples":exposures,
                  "supervised_uses":exposures+(len(y) if ridge else 0),
                  "budget_s":budget,"overshoot_s":overshoot}


@torch.no_grad()
def evaluate(model,x,y):
    out=torch.cat([model(b) for b in x.split(64)]).double()
    valid=torch.isfinite(out).all().item()
    if not valid: raise ValueError("non-finite logits")
    return {"accuracy":float((out.argmax(1)==y).double().mean()),"nll":float(F.cross_entropy(out,y))},out.numpy()


def main():
    if checksum(Path(__file__).with_name("PROTOCOL.md"))!=PROTOCOL: raise ValueError("protocol digest")
    args.out.mkdir(parents=True,exist_ok=False)
    load_start=time.perf_counter()
    x,y,test,held_y,metadata=study.read_inputs(args.data)
    if metadata["archive_sha256"]!="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d":
        raise ValueError("input digest")
    x,test=x[:,:STEPS].contiguous(),test[:,:STEPS].contiguous()
    common=dict(import_seconds=load_start-START,data_seconds=time.perf_counter()-load_start,
                torch_version=torch.__version__,cpu_threads=torch.get_num_threads(),
                corpus_sha256=metadata["archive_sha256"],stage_sha256={f:checksum(args.stage/f) for f in
                 ("study.py","torch_fv.py","literal_fv.py","put_pricing.py","hepta_spiking/network.py","hepta_spiking/pricing.py")})
    data={"protocol_sha256":PROTOCOL,"common":common,"seeds":{}}
    for seed in SEEDS:
        r=np.random.default_rng(seed)
        perm=[r.permutation(np.where(y.numpy()==c)[0]) for c in range(10)]
        ids=r.permutation(np.concatenate([a[:32] for a in perm]))
        val_ids=r.permutation(np.concatenate([a[32:48] for a in perm]))
        X,Y=x[ids],y[ids].numpy()
        torch.manual_seed(seed)
        t=time.perf_counter()
        initial=Physical()
        init_cost=time.perf_counter()-t
        metrics={}
        models={}
        path=args.out/str(seed);path.mkdir()
        np.savez(path/"split.npz",ids=ids,validation=val_ids)
        for name in ("direct","wall_bp","bp","bp_ridge","shuffled","frozen","linear","raw"):
            t=time.perf_counter()
            if name in ("direct","shuffled","frozen"):
                model,diag=direct(initial,X,Y,seed,name)
            elif "bp" in name:
                m=copy.deepcopy(initial)
                if name=="wall_bp":
                    # Copy/setup is part of the arm's clock as in the direct comparator.
                    budget=max(metrics["direct"]["train_s"]-(time.perf_counter()-t),0.)
                    model,diag=adam(m,1000,X,Y,seed,budget=budget)
                else:
                    do_ridge=name=="bp_ridge"
                    model,diag=adam(m,2 if do_ridge else 3,X,Y,seed,ridge=do_ridge)
            else:
                model,diag=linear(X,Y,seed,name=="linear")
            train_s=time.perf_counter()-t
            model.eval()
            t=time.perf_counter()
            torch.save(model.state_dict(),path/(name+".pt"))
            seal_s=time.perf_counter()-t
            metrics[name]=dict(**diag,train_s=train_s,seal_s=seal_s,
                               state_sha256=checksum(path/(name+".pt")))
            models[name]=model
        for name,model in models.items():
            t=time.perf_counter()
            val,_=evaluate(model,x[val_ids],y[val_ids])
            vtime=time.perf_counter()-t
            t=time.perf_counter()
            result,logits=evaluate(model,test,held_y)
            etime=time.perf_counter()-t
            np.savez_compressed(path/(name+".npz"),logits=logits,targets=held_y.numpy())
            metrics[name].update(validation=val,validation_s=vtime,held=result,held_s=etime)
        data["seeds"][seed]={"native_init_s":init_cost,"arms":metrics}
        print(seed,{n:tuple(round(a,3) for a in m["held"].values()) for n,m in metrics.items()},flush=True)
        (args.out/"RESULTS.json").write_text(json.dumps(data,indent=2)+"\n")
    data["whole_process_before_final_write_s"]=time.perf_counter()-START
    (args.out/"RESULTS.json").write_text(json.dumps(data,indent=2)+"\n")


if __name__=="__main__": main()
