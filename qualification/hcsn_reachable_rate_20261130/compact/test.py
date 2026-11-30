"""Global rank of four-atom moment coordinates, and replay of their finite-precision dynamics."""
import argparse
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch


HERE=Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def determinant(rows):
    exact=[[Fraction.from_float(float(v)) for v in row] for row in rows]
    total=Fraction()
    for perm in itertools.permutations(range(len(rows))):
        inversions=sum(perm[i]>perm[j] for i in range(4) for j in range(i+1,4))
        product=Fraction((-1)**inversions)
        for i,j in enumerate(perm):product*=exact[i][j]
        total+=product
    return total


def math_check(cell):
    x=cell.grid.double().numpy()
    e=cell.equity_quotes.double().numpy();p=cell.loss_quotes.double().numpy()
    def det(i,j):return determinant([np.ones(4),x,e[i],p[j]])
    bernstein=[det(0,0),(det(0,1)+det(1,0))/2,det(1,1)]
    assert all(v>0 for v in bernstein) or all(v<0 for v in bernstein)
    cond=[];scaled=[]
    for u in np.linspace(0,1,1001):
        a=np.stack((np.ones(4),x,(1-u)*e[0]+u*e[1],(1-u)*p[0]+u*p[1]))
        cond.append(np.linalg.cond(a));scaled.append(np.linalg.cond(a/np.max(abs(a),axis=1)[:,None]))
    return dict(bernstein_exact=[str(v) for v in bernstein],bernstein_float=[float(v) for v in bernstein],
                condition_original_range=[min(cond),max(cond)],condition_row_scaled_range=[min(scaled),max(scaled)])


def pack(state,cell):
    return (state.refractory,state.log_boundary,state.equity,state.credit_loss,(state.active*cell.grid).sum(-1))


def unpack(packed,cell,typ):
    f,m,e,p,m1=packed
    u=(torch.expm1(m.double())/cell.log_wall_gain+1)/2
    shape=(*u.shape,4)
    quote=lambda table:torch.lerp(table[0].double(),table[1].double(),u.unsqueeze(-1))
    a=torch.stack((torch.ones(shape,dtype=torch.double),cell.grid.double().expand(shape),
                   quote(cell.equity_quotes),quote(cell.loss_quotes)),dim=-2)
    rhs=torch.stack((1.-f.double(),m1.double(),e.double(),p.double()),dim=-1)
    active=torch.linalg.solve(a,rhs.unsqueeze(-1)).squeeze(-1).to(m.dtype)
    return typ(active,f,m,e,p)


def run_model(model,x,compact):
    rows=[];minimum=1.;mass_error=0.
    t=time.perf_counter()
    with torch.no_grad():
        for batch in x.split(128):
            state=[cell.initial_state(len(batch)) for cell in model.cells]
            if compact:state=[pack(s,c) for s,c in zip(state,model.cells)]
            frames=[]
            for raw in batch.unbind(1):
                wire=raw
                for idx,cell in enumerate(model.cells):
                    old=state[idx]
                    if compact:
                        from hepta_spiking.network import PopulationState
                        old=unpack(old,cell,PopulationState)
                        minimum=min(minimum,float(old.active.min()))
                        mass_error=max(mass_error,float((old.active.sum(-1)+old.refractory-1).abs().max()))
                    nxt=cell.step(wire,old)
                    state[idx]=pack(nxt,cell) if compact else nxt
                    wire=nxt.log_boundary
                frames.append(torch.cat((wire,nxt.refractory,nxt.equity/20,nxt.credit_loss/20),dim=-1))
            rows.append(torch.stack(frames,1).numpy())
    return np.concatenate(rows),time.perf_counter()-t,minimum,mass_error


def main(args):
    sys.path[:0]=[str(args.runner),str(args.runner/'stage')]
    from native_study import physical
    from linear_native import offline
    import study
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    _,_,x,y,_=study.read_inputs(args.speech)
    models=[]
    for seed in (71,137,263):
        p=args.checkpoints/str(seed)
        model=physical('american_put')
        cpath=p/'supervised_american_put_encoder.pt'
        model.load_state_dict(torch.load(cpath,map_location='cpu',weights_only=True))
        checks=math_check(model.cells[0])
        feats,t0,_,_=run_model(model,x,False)
        packed,t1,minimum,merr=run_model(model,x,True)
        head=np.load(p/'supervised_american_put_physical_all_head.npz')
        original,compact=[offline(v,head) for v in (feats,packed)]
        archive=np.load(p/'supervised_american_put_physical_all_held.npz')
        assert np.array_equal(original.argmax(1),archive['predicted'])
        models.append(dict(seed=seed,sha256=sha(cpath),max_feature_discrepancy=float(abs(feats-packed).max()),
                      max_logit_diff=float(abs(original-compact).max()),max_original_to_archived=float(abs(original-archive['offline_logits']).max()),
                      changed_decisions=int((original.argmax(1)!=compact.argmax(1)).sum()),
                      accuracy_full=float((original.argmax(1)==y.numpy()).mean()),
                      accuracy_compact=float((compact.argmax(1)==y.numpy()).mean()),
                      min_reconstructed_mass=minimum,mass_conservation_error=merr,
                      direct_seconds=t0,reconstructed_seconds=t1))
        print(models[-1],flush=True)
    result=dict(geometry=checks,held_examples=2200,states_per_seed=2200*2*6*8,
                current_floats=8,packed_floats=5,models=models,protocol_sha256=sha(HERE/'PROTOCOL.md'))
    (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(checks)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--runner',type=Path,required=True);p.add_argument('--checkpoints',type=Path,required=True)
    p.add_argument('--speech',type=Path,required=True)
    main(p.parse_args())
