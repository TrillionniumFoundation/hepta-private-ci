"""A-only reverse-mode reference for row-normalized coupled temporal memories."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch


def run(train, matrices):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    start = time.perf_counter()
    lengths = [len(row) for row in train]
    padded = np.zeros((len(train),max(lengths)),dtype=np.float64)
    for j,seq in enumerate(train):
        padded[j,:len(seq)]=np.asarray(seq)/(1<<24)
    fields = torch.tensor(padded,device="cuda",dtype=torch.float64)
    weights = torch.tensor(matrices,device="cuda",dtype=torch.float64).reshape(1,-1,2,2)/1024
    mat = weights.repeat(len(train),1,1,1).requires_grad_()
    x = fields[:,None,0:1].expand(-1,weights.shape[1],2)
    states = [x]
    for t in range(1,fields.shape[1]):
        u = fields[:,None,t:t+1]
        x = u+(mat*(x-u).unsqueeze(-2)).sum(-1)
        states.append(x)
    state = torch.stack(states,dim=2)
    losses,heads = [],[]
    for j,d in enumerate((1,4)):
        valid = (torch.arange(d,fields.shape[1],device="cuda")[None,None,:] <
                 torch.tensor(lengths,device="cuda")[:,None,None])
        feature = torch.where(valid,state[:,:,:-d,j]-fields[:,None,:-d],0.)
        target = torch.where(valid,fields[:,None,d:]-fields[:,None,:-d],0.)
        scale = feature.square().sum(-1)
        head = ((feature*target).sum(-1)/torch.where(scale>0,scale,1.)).clamp(-2.,2.)
        residual = head.unsqueeze(-1)*feature-target
        losses.append(residual.square().sum(-1)/valid.sum(-1)/4)
        heads.append(head)
    loss = losses[0]+losses[1]
    grad, = torch.autograd.grad(loss.sum(),mat)
    out = torch.cat([loss[:,:,None],torch.stack(heads,-1),grad.flatten(2)],dim=-1)
    raw = out.detach().cpu().numpy().astype("<f8")
    if raw.shape!=(len(train),len(matrices),7) or not np.isfinite(raw).all():
        raise ValueError("output")
    np.save("coupled.npy",raw,allow_pickle=False)
    print(json.dumps(dict(device=torch.cuda.get_device_name(), torch=str(torch.__version__),
                     peak_bytes=torch.cuda.max_memory_allocated(),seconds=time.perf_counter()-start,
                     shape=list(raw.shape),sha256=hashlib.sha256(Path("coupled.npy").read_bytes()).hexdigest())))


if __name__=="__main__":
    run(TRAIN,MATRICES)
