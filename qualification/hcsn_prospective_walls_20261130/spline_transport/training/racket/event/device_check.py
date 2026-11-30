"""Run the selected full 30-frame analytic-edge network on a requested tensor device."""
import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch
import torch
from torch.nn import functional as F
import fit
import port
from portable import FourUnitTensor

def once(model,x,y,ctx,device):
    model.zero_grad(set_to_none=True)
    def sync():
        if device.type=='cuda':torch.cuda.synchronize(device)
    with ctx:
        sync();t=time.perf_counter()
        z=model(x)[0];loss=F.cross_entropy(z.mean(0),y);loss.backward();sync()
        elapsed=time.perf_counter()-t
    gradients=torch.cat([v.grad.detach().reshape(-1) for v in model.parameters()])
    return z.detach().cpu().double(),gradients.cpu().double(),loss.item(),elapsed

def main():
    p=argparse.ArgumentParser()
    for k in ('stage','data','checkpoint','report'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--device',default='cpu');a=p.parse_args()
    sys.path.insert(0,str(a.stage));torch.set_num_threads(1);torch.set_num_interop_threads(1)
    a.arm='a2';a.seed=41
    weights=torch.load(a.checkpoint,weights_only=True)
    train,*_=fit.transfer.data(a,False);x,y=train;x=x[:,:8].contiguous();y=y[:8]
    ref=fit.make(a);ref.load_state_dict(weights)
    zr,gr,lr,tref=once(ref,x,y,nullcontext(),torch.device('cpu'))
    from torch_fv import FiniteVolumeHeptaNetwork
    device=torch.device(a.device)
    results=[]
    for dtype in (torch.float64,torch.float32):
        net=FiniteVolumeHeptaNetwork(6,4,4,layers=2,atoms=12,dt=.1,dtype=torch.float64)
        net.load_state_dict(weights);net=port.set_kind(net,'a2').to(device=device,dtype=dtype)
        op=FourUnitTensor(dtype=dtype).to(device)
        class Operation: apply=staticmethod(op.forward)
        z,g,loss,sec=once(net,x.to(device=device,dtype=dtype),y.to(device),patch.object(port,'FourHit',Operation),device)
        ze=(z-zr).abs().max().item();ge=(g-gr).abs().max().item();rel=(g-gr).norm().item()/gr.norm().item()
        lim=1e-8 if dtype==torch.float64 else 3e-4
        assert ze<lim and ge<lim and rel<lim
        results.append(dict(parameter_dtype=str(dtype),transport_matrix_exponential_dtype='float64',
                            loss=loss,full_step_forward_backward_seconds=sec,max_abs_frame_logit_error=ze,
                            max_abs_gradient_error=ge,relative_gradient_l2_error=rel,
                            held_constant_parameter_count=sum(v.numel() for v in net.parameters())))
    metadata=dict(device=str(device),torch=str(torch.__version__),cuda_version=torch.version.cuda,
        device_name=torch.cuda.get_device_name(device) if device.type=='cuda' else 'cpu',
        checkpoint_sha256=hashlib.sha256(a.checkpoint.read_bytes()).hexdigest(),
        batch=8,frames=30,native_cpu_loss=lr,native_cpu_step_seconds=tref,records=results)
    a.report.write_text(json.dumps(metadata,indent=2)+'\n')

if __name__=='__main__':main()
