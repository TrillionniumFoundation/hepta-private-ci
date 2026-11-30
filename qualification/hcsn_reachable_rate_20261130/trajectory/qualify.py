"""Exact hidden-wall trajectory interpolation with the original Hepta finite-volume step."""
import argparse
import copy
import json
import os
from pathlib import Path
import sys
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):os.environ[k]="1"
import numpy as np
import torch
from torch import nn
p=argparse.ArgumentParser()
p.add_argument("--stage",type=Path,required=True)
args=p.parse_args()
sys.path.insert(0,str(args.stage.resolve()))
from literal_fv import FinancialChannelFVNetwork
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
torch.set_default_dtype(torch.float64)


def make(seed):
    torch.manual_seed(seed)
    m=FinancialChannelFVNetwork(6,4,2,layers=2,atoms=4,dt=.25,dtype=torch.float64,risk_channel="american_put")
    with torch.no_grad():
        for c in m.cells:
            c.input_projection.weight.normal_(0,.18)
            c.input_projection.bias.normal_(0,.09)
            c.recurrent.weight.normal_(0,.13)
            c.flow_feedback.uniform_(.05,.3)
    return m


def trace(model,x):
    states=[c.initial_state(len(x)) for c in model.cells]; bylayer=[[],[]]
    for u in x.unbind(1):
        for l,c in enumerate(model.cells):
            states[l]=c.step(u,states[l]);u=states[l].log_boundary
            bylayer[l].append(u)
    return [torch.stack(block,dim=1) for block in bylayer]


def forced(model,x,target):
    designs=[];rhs=[]
    for i,c in enumerate(model.cells):
        replay=copy.deepcopy(c)
        replay.input_size=c.width
        replay.input_projection=nn.Identity()
        replay.recurrent.weight.zero_();replay.flow_feedback.zero_()
        st=replay.initial_state(len(x))
        u=x if i==0 else target[i-1]
        phase=torch.expm1(target[i])/c.log_wall_gain
        if phase.abs().max()>=1:raise ValueError("target touches unreachable saturation")
        d=torch.atanh(phase)
        rows=[[] for _ in range(c.width)]
        rel=0.
        for j in range(d.shape[1]):
            for n in range(c.width):
                rows[n].append(torch.cat((u[:,j],st.log_boundary,st.refractory[:,n:n+1],torch.ones(len(x),1)),1))
            st=replay.step(d[:,j],st)
            rel=max(rel,float((st.log_boundary-target[i][:,j]).abs().max()))
        assert rel<4e-15
        designs.append([torch.stack(r,dim=1).numpy() for r in rows]);rhs.append(d.numpy())
    return designs,rhs


def take(c,n):
    return np.r_[c.input_projection.weight[n].numpy(),c.recurrent.weight[n].numpy(),
                 c.flow_feedback[n].item(),c.input_projection.bias[n].item()]


def put(c,n,row):
    cols=c.input_size; width=c.width
    c.input_projection.weight[n].copy_(torch.from_numpy(row[:cols]))
    c.recurrent.weight[n].copy_(torch.from_numpy(row[cols:cols+width]))
    c.flow_feedback[n].fill_(row[-2]);c.input_projection.bias[n].fill_(row[-1])


def run(seed):
    rng=np.random.default_rng(seed)
    def xx(n):return torch.tensor(rng.normal(size=(n,4,6)))
    teacher=make(seed);student=make(seed+100)
    x=xx(40);held=xx(30)
    target=trace(teacher,x);designs,drives=forced(student,x,target)
    checks=[]
    for l,c in enumerate(student.cells):
        for k in range(c.width):
            z=designs[l][k].reshape(-1,c.input_size+c.width+2)
            want=drives[l][:,:,k].ravel()
            parent=take(c,k)
            dw,_,rank,sv=np.linalg.lstsq(z,want-z@parent,rcond=None)
            put(c,k,parent+dw)
            checks.append(dict(layer=l,unit=k,columns=z.shape[1],rank=int(rank),condition=float(sv[0]/sv[-1]),
                              row_max_error=float(np.max(np.abs(take(c,k)-take(teacher.cells[l],k))))))
    replay=trace(student,held);actual=trace(teacher,held)
    held_err=max(float((r-u).abs().max()) for r,u in zip(replay,actual))
    assert max(v["row_max_error"] for v in checks)<1e-9 and held_err<1e-12
    # Exact locality only asks the top unit to change at one final tick. Every
    # anchor's entire trajectory and the new sample's earlier states are fixed.
    x2=xx(24);original=trace(teacher,x2);z,d=forced(teacher,x2,original)
    arr=z[1][0]; delta=.15; new_idx=20; results=[]
    for n_anchor in (0,1,2,3,4,8,16):
        guard=np.vstack((arr[:n_anchor].reshape(-1,arr.shape[-1]),arr[new_idx,:-1]))
        _,sv,vh=np.linalg.svd(guard,full_matrices=True)
        rank=int(np.sum(sv>1.e-11*sv[0]))
        null=vh[rank:].T;row=arr[new_idx,-1];direction=null@(null.T@row)
        norm=float(np.linalg.norm(direction))
        if norm<1e-9:
            results.append(dict(anchors=n_anchor,guard_rows=len(guard),rank=rank,dimension=arr.shape[-1],projected_key=norm,feasible=False))
            continue
        correction=delta*direction/norm**2
        variant=copy.deepcopy(teacher);cell=variant.cells[1]
        put(cell,0,take(cell,0)+correction)
        new=trace(variant,x2)[1]
        ref=original[1];times=new[new_idx,-1,0]
        achieved=float(torch.atanh(torch.expm1(times)/cell.log_wall_gain))-d[1][new_idx,-1,0]
        guard_error=float((new[:n_anchor]-ref[:n_anchor]).abs().max()) if n_anchor else 0.
        history_error=float((new[new_idx,:-1]-ref[new_idx,:-1]).abs().max())
        assert guard_error<1e-10 and history_error<1e-10 and abs(achieved-delta)<1e-8
        results.append(dict(anchors=n_anchor,guard_rows=len(guard),rank=rank,dimension=arr.shape[-1],projected_key=norm,
                            feasible=True,weight_change_norm=float(np.linalg.norm(correction)),achieved_drive=achieved,
                            guard_wall_max_error=guard_error,edit_prefix_max_error=history_error,
                            unprotected_max_abs_wall_change=float((new[-3:]-ref[-3:]).abs().max())))
    return dict(seed=seed,teacher_cases=40,held_cases=30,full_hidden_interpolation=checks,held_wall_max_error=held_err,
                one_target_competing_with_protected_trajectories=results)


if __name__=="__main__":
    with torch.no_grad():print(json.dumps([run(seed) for seed in (71,137,263)],indent=2))
