"""Physical T4 verification of the finite-context write. Input constants are appended by pack_gpu.py."""
import hashlib
import json
import math
from pathlib import Path

import torch


def compute(payload, device):
    torch.backends.cuda.matmul.allow_tf32 = False
    table = torch.tensor(payload["full"],dtype=torch.float64,device=device)
    raw64=(table-payload["center"])/payload["scale"]
    raw32=(table.float()-payload["center"])/payload["scale"]
    cube=torch.arange(64,device=device)
    bits=((cube[:,None] >> torch.arange(5,-1,-1,device=device))&1)
    parity=1-2*(bits.sum(1)[cube[:,None]&cube]%2)
    parity=parity.double()
    bank_ids=cube[:,None]^cube
    eye=torch.eye(64,dtype=torch.float64,device=device)
    def probs3(p):
        a,b,c=p.unbind(-1)
        u,v,w,z=(1-a)*(1-b),(1-a)*b,a*(1-b),a*b
        return torch.stack([u*(1-c),u*c,v*(1-c),v*c,w*(1-c),w*c,z*(1-c),z*c],-1)
    result={}
    for sender in ("centered","calibrated"):
        lo,hi=([.25]*6,[.75]*6) if sender=="centered" else (payload["low"],payload["high"])
        loo=torch.tensor(lo,device=device,dtype=torch.float64)
        hii=torch.tensor(hi,device=device,dtype=torch.float64)
        # Independently use direct word products, including the two asymmetric endpoints.
        p=torch.where(bits.bool(),hii,loo)
        probs=torch.where(bits[None,:,:].bool(),p[:,None,:],1-p[:,None,:]).prod(-1)
        ref=(probs@raw64)[bank_ids]
        gains=parity@ref[0];w=parity[:,1:]@((parity/64)[1:]/gains[1:,None]);bias=eye.mean(0)
        # Deploy weights/bias of an actual two-symbol sigmoid sender for every flip.
        hi_l=torch.logit(hii).float();lo_l=torch.logit(loo).float()
        flip=bits.bool();slope=torch.where(flip,lo_l-hi_l,hi_l-lo_l)
        start=torch.where(flip,hi_l,lo_l)
        emitted=(bits.float()[:,None,:]*slope[None,:,:]+start[None,:,:]).sigmoid()
        left,right=probs3(emitted[:,:,:3]),probs3(emitted[:,:,3:])
        actual=((left@raw32.view(8,8))*right).sum(-1)
        result[sender]={}
        for dtype in (torch.float32,torch.float16):
            with torch.enable_grad():
                trainable=w.to(dtype).float().detach().requires_grad_()
                feat=actual.to(dtype).float()
                out=feat@trainable+bias.to(dtype).float()
                loss=(out-eye.float()).square().mean()
                grad=torch.autograd.grad(loss,trainable)[0]
            err=(out.detach().double()-eye).abs()
            result[sender][str(dtype)]=dict(
                passes=int((err.amax(0)<1e-3).sum()),max_target_error=float(err.diag().max()),
                max_old_shift=float(err[~eye.bool()].max()),max_grad=float(grad.abs().max()),
                finite_grad=bool(torch.isfinite(grad).all()))
        # Export the wall to FP16. Demodulate in FP32, then store trainable Walsh readout in FP16.
        # Opposite masks must still form the same physical orbit after the true sigmoid sender.
        q=actual.half()
        decoded=q.float().clone()
        size=1
        while size<64:
            y=decoded.reshape(64,-1,2,size)
            u,v=y[:,:,0].clone(),y[:,:,1].clone()
            y[:,:,0]=u+v
            y[:,:,1]=u-v
            size*=2
        deployed_gain=(parity@q[0].double()).float()
        keep=deployed_gain[1:]!=0
        factors=decoded[:,1:][:,keep]/deployed_gain[1:][keep]
        readout=(parity[1:][keep]/64).half().float()
        output=factors@readout+bias.half().float()
        delta=(output.double()-eye).abs()
        result[sender]["factored_f16"]=dict(rank=int(keep.sum()),
            orbit_breaks=int((q!=q[0][bank_ids]).sum()),passes=int((delta.amax(0)<1e-3).sum()),
            max_target_error=float(delta.diag().max()), max_old_shift=float(delta[~eye.bool()].max()))
    return result


def main(payload):
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):raise RuntimeError("T4 required")
    res=compute(payload,"cuda:0")
    torch.cuda.synchronize()
    record=dict(device=torch.cuda.get_device_name(0),torch_version=str(torch.__version__),
                cuda=torch.version.cuda,task="hcsn-wall-signbank-f400-v2",results=res,
                input_sha256=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest())
    Path("result.json").write_text(json.dumps(record,sort_keys=True,indent=2))
    print(json.dumps(record))
