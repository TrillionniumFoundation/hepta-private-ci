"""CPU check of the six-bit marginal, gradients, communication port and actual trunk capacity."""
import copy
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
os.environ['OMP_NUM_THREADS']='1';os.environ['OPENBLAS_NUM_THREADS']='1'
import torch
from study import Model, probabilities_three, D, T, SEED
ROOT=Path(__file__).resolve().parent
torch.set_num_threads(1)
table=json.loads((ROOT/'tables.json').read_text());rows={}
rng=torch.Generator().manual_seed(115)
p=torch.rand(7,6,dtype=torch.float64,generator=rng,requires_grad=True);bits=torch.tensor(list(itertools.product([0,1],repeat=6))).bool()
t=torch.tensor(table['full'],dtype=torch.float64)
marg=(torch.where(bits[None],p[:,None,:],1-p[:,None,:]).prod(-1)*t).sum(1)
a=probabilities_three(p[:,:3]);b=probabilities_three(p[:,3:])
contract=((a@t.reshape(8,8))*b).sum(-1)
grad=[torch.autograd.grad(v.sum(),p)[0] for v in (marg,contract)]
assert torch.max(abs(marg-contract))<2e-15 and torch.max(abs(grad[0]-grad[1]))<2e-15
for arm in ('full','off','transformer'):
    torch.manual_seed(SEED);network=Model(arm,table)
    x=torch.randint(256,(2,T),generator=rng);z=network(x)
    changed=x.clone();changed[:,8:]=(x[:,8:]+19)%256
    gap=float((z[:,:8]-network(changed)[:,:8]).abs().max().detach())
    assert gap<2e-6
    loss=torch.nn.functional.cross_entropy(z[:,:-1].reshape(-1,256),x[:,1:].reshape(-1))
    loss.backward();assert all(t.grad is not None and t.grad.isfinite().all() for t in network.parameters())
    row=dict(params=sum(q.numel() for q in network.parameters()),core=sum(q.numel() for q in network.blocks.parameters()),prefix_error=gap,all_tensors_have_finite_gradients=True)
    if arm!='transformer':
        input_a=network.embed(x)+network.pos[:T];input_b=network.embed(changed)+network.pos[:T];h=network.blocks[0].boundary(input_a).detach()
        def freeze(module,args):return (h,)
        handle=network.blocks[0].receive.register_forward_pre_hook(freeze)
        y0=network.norm(network.blocks(input_a));y1=network.norm(network.blocks(input_b));handle.remove()
        row['frozen_boundary_downstream_difference']=float((y0-y1).abs().max().detach());assert row['frozen_boundary_downstream_difference']==0
    rows[arm]=row
    del network,z,loss
result=dict(params=rows,forward_marginal_difference=float((marg-contract).abs().max().detach()),gradient_marginal_difference=float((grad[0]-grad[1]).abs().max()),raw_wall_cut_difference=table['raw_cut_difference_linf'])
(ROOT/'smoke.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result),flush=True)
