"""Cutting-plane projection onto the closed-gallery ranking cone with a positive raw-score margin."""
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import minimize
import torch

HERE=Path(__file__).resolve().parent
SEEDS=(17,41,73)
POSITIONS=31*np.arange(8)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def solve(train, key, old, text, targets):
    """All arrays already exclude the image keys of unedited development examples."""
    H=train.T@train/len(train)
    F=np.linalg.cholesky(H)
    whitened=solve_triangular(F,key.T,lower=True).T
    G=whitened@whitened.T
    L=np.linalg.cholesky(G)
    target=text[targets]
    norm=np.linalg.norm(old,axis=1)
    exact=norm[:,None]*target
    dif=target[:,None,:]-text[None,:,:]
    exactgap=np.einsum("ik,ijk->ij",exact,dif)
    exactgap[np.arange(len(targets)),targets]=np.inf
    margins=.05*exactgap.min(axis=1)
    if np.any(margins<=0):
        raise ValueError("target has a duplicate/undistinguishable competing caption")
    need=margins[:,None]-np.einsum("ik,ijk->ij",old,dif)
    # z is the whitened residual; the objective is its ordinary squared norm.
    z=np.zeros_like(old)
    active=set()
    iterations=[]
    for iteration in range(80):
        residual=L@z
        violation=need-np.einsum("ik,ijk->ij",residual,dif)
        violation[np.arange(len(targets)),targets]=-np.inf
        v=float(violation.max())
        if v<1e-9*max(1.,float(norm.max())):
            break
        for i in range(len(targets)):
            for j in np.argsort(violation[i])[-3:]:
                if violation[i,j]>1e-10:
                    active.add((i,int(j)))
        c=np.array(sorted(active))
        coef=(L[c[:,0],:,None]*dif[c[:,0],c[:,1],None,:]).reshape(len(c),-1)
        h=need[c[:,0],c[:,1]]
        scale=np.linalg.norm(coef,axis=1)
        A=coef/scale[:,None]
        h=h/scale
        # SLSQP's convex minimizer also yields nonnegative dual multipliers for these rows.
        res=minimize(lambda u:(.5*(u@u),u),z.ravel(),jac=True,method='SLSQP',
            constraints=dict(type='ineq',fun=lambda u:A@u-h,jac=lambda u:A),
            options=dict(ftol=2e-13,maxiter=400))
        z=res.x.reshape(old.shape)
        iterations.append(dict(active=len(active),max_violation_before=v,success=bool(res.success),
                               message=str(res.message),optimality_iterations=int(res.nit)))
        if not np.isfinite(z).all(): raise ArithmeticError("nonfinite solution")
    else:raise ArithmeticError("cutting-plane solve did not converge")
    dual=np.maximum(0.,res.multipliers)
    primal=.5*np.sum(z*z)
    dualbound=dual@h-.5*np.linalg.norm(dual@A)**2
    K=solve_triangular(F.T,whitened.T@np.linalg.solve(G,np.eye(len(key))),lower=False)
    residual=L@z
    return ((K@residual).T,(K@(exact-old)).T,dict(raw_margins=margins.tolist(),
        exact_target_best_competitor_gap=(margins/.05).tolist(),iterations=iterations,
        max_full_gallery_constraint_violation=v,half_training_drift_primal=float(primal),
        certified_dual_lower_bound=float(dualbound),absolute_primal_dual_gap=float(primal-dualbound),
        max_dual_stationarity_residual=float(np.max(abs(z.ravel()-dual@A))),
        raw_ranking_solution_targets=(old+residual).tolist()))


@torch.inference_mode()
def fit(root):
    sys.path.insert(0,str(root))
    from model import Pair
    torch.set_num_threads(1)
    source=json.loads((root/'source.json').read_text())
    prepared=root/'working/train_dev.npz'
    arrays=np.load(prepared)
    text_data=arrays['captions']; owners=arrays['owners']
    mask=owners>=2048
    # IDs are used only to identify the eight written targets. Other caption associations
    # are not passed into the optimization, and no other development images are encoded.
    targets=np.array([np.flatnonzero(owners[mask]==2048+i)[0] for i in POSITIONS])
    train_images=torch.from_numpy(arrays['images'][:2048].copy())
    selected=torch.from_numpy(arrays['images'][2048+POSITIONS].copy())
    gallery=torch.as_tensor(text_data[mask].astype(np.int64))
    out={}; head={}
    for seed in SEEDS:
        checkpoint=root/f'working/price-{seed}/selected.pt'
        seal=json.loads(checkpoint.with_name('seal.json').read_text())
        assert digest(checkpoint)==seal['selected_sha256'] and digest(prepared)==seal['binding']['prepared_train_dev']
        assert digest(root/'source.json')==seal['binding']['source_sha256']
        for p,h in seal['binding']['code'].items():assert digest(root/p)==h
        model=Pair('price',source['vocab'],json.loads((root/'quotes.json').read_text())).eval()
        model.load_state_dict(torch.load(checkpoint,weights_only=True))
        layer=model.img.readout
        bank=[]
        h=layer.register_forward_pre_hook(lambda _,args:bank.append(args[0].clone()))
        for part in train_images.split(64):model.img(part)
        model.img(selected);h.remove()
        keys=torch.cat(bank)
        x=keys[-8:]
        old=layer(x).double().numpy()
        texts=torch.cat([model.txt(t) for t in gallery.split(64)]).double().numpy()
        w=layer.weight.double().numpy()
        clock=perf_counter()
        rank,equal,info=solve(keys[:2048].double().numpy(),x.double().numpy(),old,texts,targets)
        info['solve_seconds']=perf_counter()-clock
        for k,step in [('rank',rank),('equal',equal)]:
            head[f's{seed}_{k}']=(w+step).astype('f4')
        info.update(checkpoint_sha256=digest(checkpoint),
                    delta_fro=dict(rank=float(np.linalg.norm(rank)),equal=float(np.linalg.norm(equal))))
        out[seed]=info
        print(seed,info['solve_seconds'],info['absolute_primal_dual_gap'],flush=True)
    np.savez_compressed(HERE/'heads.npz',**head)
    record=dict(protocol_sha256=digest(HERE/'PROTOCOL.md'),code_sha256=digest(Path(__file__)),
                heads_sha256=digest(HERE/'heads.npz'),train_dev_sha256=digest(prepared),
                gallery_size=len(gallery),target_caption_ids=arrays['caption_ids'][mask][targets].tolist(),
                target_image_ids=arrays['image_ids'][2048+POSITIONS].tolist(),seeds=out)
    (HERE/'fit_seal.json').write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':fit(Path(sys.argv[1]).resolve())
