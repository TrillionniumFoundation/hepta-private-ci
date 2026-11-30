"""End-to-end statistical writes for both physical sender layers, without loss BP."""
import argparse
import json
from pathlib import Path
import time
import torch
from torch import nn
from lm import Model,T,causal,evaluate,split,stream_ids,table_tensor
from frozen import lda_head


def normalize_code(mat,prob):
    z=mat-(prob[:,None]*mat).sum(0)
    scale=(prob[:,None]*z.square()).sum(0).sqrt().clamp_min(1e-10)
    return 1.25*(z/scale/1.25).tanh()


def dictionary(count):
    n=count.sum(1)
    V=count.shape[1]
    prior=(n+.5)/(n.sum()+V*.5)
    target_prior=(count.sum(0)+.5)/(n.sum()+V*.5)
    logp=((count+.5)/(n[:,None]+.5*V)).log()
    z=logp-logp.mean(1,keepdim=True)
    z=z-(prior[:,None]*z).sum(0)
    _,s,vt=torch.linalg.svd(prior.sqrt()[:,None]*z,full_matrices=False)
    axes=vt[:8].T
    # Stabilize singular vector signs for reproducible deployment.
    anchors=axes.abs().argmax(0)
    axes=axes*axes[anchors,torch.arange(8)].sign()
    return normalize_code(z@axes,prior),normalize_code(axes,target_prior),s


def program(model,code):
    for p in model.parameters():p.zero_()
    for m in model.modules():
        if isinstance(m,nn.LayerNorm):m.weight.fill_(1.)
    for block in model.blocks:block.mix.weight.copy_(torch.eye(32))
    model.blocks[0].sender.drive.weight[:,:8].copy_(torch.eye(8))
    a=((32.-2*code.square().sum(1))/16).sqrt()
    tail=a[:,None]*code.new_tensor([1.,-1.]*8)[None]
    embed=torch.cat((code,-code,tail),dim=1)
    assert (embed.mean(1).abs().max()<1e-12 and (embed.square().mean(1)-1).abs().max()<1e-12)
    model.embed.weight.copy_(embed)


@torch.no_grad()
def run(raw,table,arm,seed,checkpoint,prepared=None,batch_count=None,return_fit=False):
    started=time.perf_counter()
    (data,val,test),src=prepared if prepared is not None else split(raw)
    V=len(src["vocab"])
    torch.manual_seed(seed);model=Model("hepta",table,V);model.requires_grad_(False);model.eval()
    original={k:v.clone() for k,v in model.blocks[1].sender.drive.state_dict().items()}
    feed=stream_ids(len(data),32,seed)
    n=len(data)//32 if batch_count is None else batch_count;part=(n//3,(n-n//3)//2,n-n//3-(n-n//3)//2)
    count=torch.zeros(V,V,dtype=torch.float64)
    begin=time.perf_counter()
    for _ in range(part[0]):
        row=data[next(feed)].long()
        joint=row[:,:-1].reshape(-1)*V+row[:,1:].reshape(-1)
        count+=joint.bincount(minlength=V*V).reshape(V,V)
    code,targets,s=dictionary(count)
    if arm=="permuted_input":
        ids=torch.randperm(V,generator=torch.Generator().manual_seed(82231+seed))
        code=code[ids]
    program(model,code)
    first_elapsed=time.perf_counter()-begin
    G=torch.zeros(33,33,dtype=torch.float64);R=torch.zeros(33,8,dtype=torch.float64)
    middle=time.perf_counter()
    for _ in range(part[1]):
        row=data[next(feed)].long()
        h=model.blocks[0](model.embed(row[:,:-1])+model.pos)
        h=model.blocks[1].sender.norm(h).flatten(0,1).double()
        h=torch.cat((h,torch.ones_like(h[:,:1])),-1)
        G.addmm_(h.T,h);R.addmm_(h.T,targets[row[:,1:].reshape(-1)])
    if arm=="random_second":
        model.blocks[1].sender.drive.load_state_dict(original)
    else:
        p=torch.eye(33,dtype=G.dtype)*(.001*G[-1,-1]);p[-1,-1]=0.
        fit=torch.linalg.solve(G+p,R)
        model.blocks[1].sender.drive.weight.copy_(fit[:-1].T)
        model.blocks[1].sender.drive.bias.copy_(fit[-1])
    second_move=float((model.blocks[1].sender.drive.weight-original["weight"]).norm())
    second_elapsed=time.perf_counter()-middle
    nclass=torch.zeros(V,dtype=torch.float64);sums=torch.zeros(V,32,dtype=torch.float64)
    S2=torch.zeros(32,32,dtype=torch.float64)
    last=time.perf_counter()
    for _ in range(part[2]):
        row=data[next(feed)].long();y=row[:,1:].reshape(-1)
        z=model.features(row[:,:-1]).flatten(0,1).double()
        nclass+=y.bincount(minlength=V);sums.index_add_(0,y,z);S2.addmm_(z.T,z)
    lda_head(model.head,nclass,sums,S2)
    last_elapsed=time.perf_counter()-last;fit_seconds=time.perf_counter()-begin
    if return_fit:
        return model,fit_seconds
    if checkpoint:
        torch.save({"arm":"hepta","weights":model.state_dict(),"vocab":src["vocab"],"training":"layer_write",
                    "seed":seed,"tokens":n*32*T},checkpoint)
    dev=torch.device("cpu")
    return {"seed":seed,"arm":arm,"source":src,"timing_by_stage":[first_elapsed,second_elapsed,last_elapsed],
            "train_tokens":n*32*T,"stage_tokens":[p*32*T for p in part],"fit_seconds":fit_seconds,
            "initial_rank_spectrum":s[:10].tolist(),"second_sender_weight_move":second_move,
            "causal_errors":causal(model,val,dev,V),"validation":evaluate(model,val,dev),"test":evaluate(model,test,dev),
            "total_seconds":time.perf_counter()-started}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("raw",type=Path);p.add_argument("table",type=Path)
    p.add_argument("arm",choices=("written","permuted_input","random_second"))
    p.add_argument("seed",type=int);p.add_argument("out",type=Path);p.add_argument("--checkpoint",type=Path)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    r=run(a.raw.read_bytes(),table_tensor(json.loads(a.table.read_text())),a.arm,a.seed,a.checkpoint)
    a.out.write_text(json.dumps(r,separators=(",",":"),allow_nan=False)+"\n")
