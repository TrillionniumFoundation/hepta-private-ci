"""Compare five bounded probability coordinates with the five financial moments."""
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch

from test import HERE, run_model


def pack(state):
    p=state.active
    # Each denominator is the remaining nonnegative tail sum.
    # Choose zero for the unidentifiable fractions of an empty tail.
    tail=p.flip([-1]).cumsum(-1).flip([-1])[...,:3]
    z=torch.where(tail>0,p[...,:3]/tail.clamp_min(torch.finfo(p.dtype).tiny),0.).clamp(0.,1.)
    return state.refractory,state.log_boundary,z


def unpack(state,cell,typ):
    f,m,z=state
    live=(1.-f.double()).clamp_min(0.)
    masses=[]
    for fraction in z.double().unbind(-1):
        masses.append(live*fraction)
        live=live*(1.-fraction)
    p=torch.stack(masses+[live],-1).to(m.dtype)
    u=((torch.expm1(m.double())/cell.log_wall_gain+1)/2).to(m.dtype).unsqueeze(-1)
    def quote(table):return (p*torch.lerp(table[0],table[1],u)).sum(-1)
    return typ(p,f,m,quote(cell.equity_quotes),quote(cell.loss_quotes))


def compact_forward(model,x):
    from hepta_spiking.network import PopulationState
    rows=[]
    lower=1.;mass_err=0.
    start=time.perf_counter()
    with torch.no_grad():
        for batch in x.split(128):
            state=[pack(c.initial_state(len(batch))) for c in model.cells]
            features=[]
            for raw in batch.unbind(1):
                for idx,cell in enumerate(model.cells):
                    prev=unpack(state[idx],cell,PopulationState)
                    lower=min(lower,float(prev.active.min()))
                    mass_err=max(mass_err,float((prev.active.sum(-1)+prev.refractory-1).abs().max()))
                    cur=cell.step(raw,prev)
                    state[idx]=pack(cur)
                    raw=cur.log_boundary
                features.append(torch.cat((raw,cur.refractory,cur.equity/20,cur.credit_loss/20),-1))
            rows.append(torch.stack(features,1).numpy())
    return np.concatenate(rows),lower,mass_err,time.perf_counter()-start


def main(args):
    sys.path[:0]=[str(args.runner),str(args.runner/'stage')]
    import study
    from native_study import physical
    from linear_native import offline
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    _,_,x,y,_=study.read_inputs(args.speech)
    result=[]
    for seed in (71,137,263):
        root=args.checkpoints/str(seed)
        model=physical('american_put')
        model.load_state_dict(torch.load(root/'supervised_american_put_encoder.pt',weights_only=True,map_location='cpu'))
        original,elapsed,_,_=run_model(model,x,False)
        feat,minimum,merr,secs=compact_forward(model,x)
        head=np.load(root/'supervised_american_put_physical_all_head.npz')
        prev=offline(original,head);new=offline(feat,head)
        assert minimum>=0
        result.append(dict(seed=seed,minimum_mass=minimum,mass_error=merr,max_feature_error=float(abs(feat-original).max()),
                           max_logit_error=float(abs(prev-new).max()),changed_decisions=int(np.sum(prev.argmax(1)!=new.argmax(1))),
                           full_seconds=elapsed,stick_seconds=secs))
    (HERE/'stick.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--runner',type=Path,required=True);p.add_argument('--checkpoints',type=Path,required=True)
    p.add_argument('--speech',type=Path,required=True)
    main(p.parse_args())
