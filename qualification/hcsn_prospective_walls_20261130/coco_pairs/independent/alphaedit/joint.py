"""Post-sequential joint write feasibility and independent official-equation check."""
import json
from pathlib import Path
from time import perf_counter
import numpy as np
import torch
from study import HERE, SEEDS, POSITIONS, basis, digest, load_inputs, target_metrics, verify


def compare_paper_formula(x, space):
    projection=space@space.T
    hist=np.zeros((32,32))
    worst=0.
    for column in x:
        z=space.T@column
        reduced=space@np.linalg.solve(np.eye(len(z))+space.T@hist@space+np.outer(z,z),z)
        # Native author's left-projected solve, singleton residual factored out.
        lhs=np.eye(32)+projection@(hist+np.outer(column,column))
        official=np.linalg.solve(lhs,projection@column)
        worst=max(worst,float(np.max(np.abs(official-reduced))))
        hist+=np.outer(column,column)
    return worst


@torch.inference_mode()
def main():
    for seed in SEEDS:
        c=load_inputs(seed,False)
        layer=c['model'].img.readout
        x=c['keys'][2048+POSITIONS]
        target=torch.linalg.vector_norm(c['base_raw'][POSITIONS],dim=1,keepdim=True)*c['text'][c['targets']]
        residual=(target-c['base_raw'][POSITIONS]).double().numpy()
        out={}; weights={}
        for k in (0,8,24,32):
            w0=c['state']['img.readout.weight']
            U,_=basis(c['train'][c['piv'][:k]]/c['scale'],32)
            start=perf_counter()
            projected=x.double().numpy()@U
            singular=np.linalg.svd(projected,compute_uv=False)
            if U.shape[1]:
                # X W^T = residual, with W = B U^T.
                update=(np.linalg.pinv(projected,rcond=1e-10)@residual).T@U.T
                rank=int((singular>singular[0]*1e-10).sum())
            else:
                update=np.zeros((32,32));rank=0
            layer.weight.copy_(w0.double()+torch.from_numpy(update))
            raw=layer(x)
            elapsed=perf_counter()-start
            row=verify(c,k,target,raw)
            eqerr=compare_paper_formula(x.double().numpy()/c['scale'],U)
            assert eqerr<3e-13
            row.update(joint=target_metrics(raw,target),projected_rank=rank,projected_singular=singular.tolist(),
                      solve_apply_s=elapsed,official_paper_vs_compact_vector_max_abs=eqerr)
            out[str(k)]=row;weights[str(k)]=layer.weight.numpy().copy()
        fname=HERE/f'joint-{seed}-heads.npz';np.savez_compressed(fname,**weights)
        (HERE/f'joint-{seed}.json').write_text(json.dumps({'seed':seed,'rows':out,'heads_sha256':digest(fname)},indent=2,allow_nan=False)+'\n')
        print(seed,'verified',flush=True)
if __name__=='__main__':
    torch.set_num_threads(1)
    main()
